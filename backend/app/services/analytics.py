"""Analytics over the stored history (posture_readings every 5 s, alerts).

Everything is computed for one user and one period (the last N local days) and, where a
comparison helps, for the N days before it. Heavy lifting stays in PostgreSQL; Python only
shapes the result and writes the rule-based insights.
"""

from datetime import date, datetime, time, timedelta
from statistics import median
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings as app_settings
from app.schemas.analytics import (
    AlertTypeStat,
    AnalyticsData,
    FatigueBucket,
    FixTime,
    FixTimePoint,
    HeatCell,
    Insight,
    Sessions,
)
from app.services import monitoring

READING_S = monitoring.SAVE_EVERY_S     # one stored row = 5 s of sitting
SESSION_GAP_S = 120                     # away longer than this -> new session (= AlertEngine.away_reset_s)
MIN_SESSION_S = 60                      # shorter "sessions" are noise (walked past the camera)
FATIGUE_STEP_MIN = 15
FATIGUE_LABELS = ["0–15 phút", "15–30 phút", "30–45 phút", "Trên 45 phút"]
FIX_TYPES = ("bad_posture", "too_close")   # what the user fixes by sitting properly again
MIN_CELL_MIN = 30                       # an hour needs this much sitting before an insight uses it

ALERT_NAME = {
    "bad_posture": "ngồi sai tư thế",
    "too_close": "ngồi quá gần",
    "long_sitting": "ngồi quá lâu",
    "poor_environment": "môi trường kém",
    "slumped": "nghi gục xuống bàn",
    "drowsy": "buồn ngủ",
    "device_offline": "mất kết nối",
}

# Seated rows of the period, split into sessions, with the time since the session started.
_SESSIONS_CTE = """
    WITH p AS (
      SELECT ts, status,
             CASE WHEN lag(ts) OVER (ORDER BY ts) IS NULL
                       OR ts - lag(ts) OVER (ORDER BY ts) > make_interval(secs => :gap)
                  THEN 1 ELSE 0 END AS new_s
      FROM posture_readings
      WHERE user_id = :uid AND ts >= :start AND led <> 'off'
    ), s AS (
      SELECT ts, status, sum(new_s) OVER (ORDER BY ts) AS sid FROM p
    ), t AS (
      SELECT sid, ts, status, extract(epoch FROM ts - min(ts) OVER (PARTITION BY sid)) AS into_s FROM s
    )
"""


def _fmt_s(s: float) -> str:
    s = round(s)
    return f"{s} giây" if s < 60 else f"{s // 60} phút {s % 60} giây" if s % 60 else f"{s // 60} phút"


def _avg(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 1) if xs else None


async def _alerts_by_type(db: AsyncSession, uid: int, start: datetime, prev_start: datetime) -> list[AlertTypeStat]:
    rows = (await db.execute(text("""
        SELECT type,
               count(*) FILTER (WHERE started_at >= :start),
               count(*) FILTER (WHERE started_at < :start),
               coalesce(sum(duration_s) FILTER (WHERE started_at >= :start), 0),
               avg(duration_s) FILTER (WHERE started_at >= :start),
               max(duration_s) FILTER (WHERE started_at >= :start),
               avg(acknowledged::int) FILTER (WHERE started_at >= :start)
        FROM alerts
        WHERE user_id = :uid AND started_at >= :prev_start
        GROUP BY type
    """), {"uid": uid, "start": start, "prev_start": prev_start})).all()
    out = [AlertTypeStat(type=t, count=n, prev_count=pn, total_s=int(tot),
                         avg_s=round(float(a), 1) if a is not None else None,
                         max_s=int(mx) if mx is not None else None,
                         ack_rate=round(float(ack), 3) if ack is not None else None)
           for t, n, pn, tot, a, mx, ack in rows]
    return sorted(out, key=lambda r: (-r.count, -r.prev_count, r.type))


async def _fix_time(db: AsyncSession, uid: int, start: datetime, prev_start: datetime,
                    days: list[date], tz: str) -> FixTime:
    rows = (await db.execute(text("""
        SELECT (started_at AT TIME ZONE :tz)::date, duration_s, started_at >= :start
        FROM alerts
        WHERE user_id = :uid AND started_at >= :prev_start AND duration_s IS NOT NULL
          AND type = ANY(:types)
    """), {"uid": uid, "start": start, "prev_start": prev_start, "tz": tz, "types": list(FIX_TYPES)})).all()
    cur = [float(d) for _, d, is_cur in rows if is_cur]
    prev = [float(d) for _, d, is_cur in rows if not is_cur]
    per_day: dict[date, list[float]] = {}
    for day, d, is_cur in rows:
        if is_cur:
            per_day.setdefault(day, []).append(float(d))
    return FixTime(
        avg_s=_avg(cur), median_s=round(median(cur), 1) if cur else None, prev_avg_s=_avg(prev),
        samples=len(cur),
        by_day=[FixTimePoint(date=d.isoformat(), avg_s=_avg(per_day.get(d, []))) for d in days],
    )


async def _heatmap(db: AsyncSession, uid: int, start: datetime, tz: str) -> list[HeatCell]:
    rows = (await db.execute(text("""
        SELECT extract(isodow FROM ts AT TIME ZONE :tz)::int - 1,
               extract(hour FROM ts AT TIME ZONE :tz)::int,
               count(*) FILTER (WHERE status IN ('bad', 'slumped')),
               count(*) FILTER (WHERE status = 'good')
        FROM posture_readings
        WHERE user_id = :uid AND ts >= :start
        GROUP BY 1, 2
    """), {"uid": uid, "start": start, "tz": tz})).all()
    return [HeatCell(weekday=wd, hour=h, bad_ratio=round(bad / (bad + good), 3),
                     minutes=round((bad + good) * READING_S / 60, 1))
            for wd, h, bad, good in rows if bad + good > 0]


async def _sessions(db: AsyncSession, uid: int, start: datetime, tz: str, limit_min: float) -> Sessions:
    rows = (await db.execute(text(_SESSIONS_CTE + """
        SELECT (min(ts) AT TIME ZONE :tz)::date, extract(epoch FROM max(ts) - min(ts)) + :step
        FROM t GROUP BY sid
    """), {"uid": uid, "start": start, "tz": tz, "gap": SESSION_GAP_S, "step": READING_S})).all()
    sessions = [(day, float(sec)) for day, sec in rows if float(sec) >= MIN_SESSION_S]
    if not sessions:
        return Sessions(count=0, per_day=None, avg_min=None, longest_min=None, over_limit=0,
                        limit_min=limit_min, breaks_per_day=None)
    per_day: dict[date, int] = {}
    for day, _ in sessions:
        per_day[day] = per_day.get(day, 0) + 1
    minutes = [sec / 60 for _, sec in sessions]
    return Sessions(
        count=len(sessions),
        per_day=round(len(sessions) / len(per_day), 1),
        avg_min=round(sum(minutes) / len(minutes), 1),
        longest_min=round(max(minutes), 1),
        over_limit=sum(m > limit_min for m in minutes),
        limit_min=limit_min,
        breaks_per_day=round(sum(n - 1 for n in per_day.values()) / len(per_day), 1),
    )


async def _fatigue(db: AsyncSession, uid: int, start: datetime) -> list[FatigueBucket]:
    rows = (await db.execute(text(_SESSIONS_CTE + """
        SELECT least(floor(into_s / :bucket), :last)::int,
               count(*) FILTER (WHERE status IN ('bad', 'slumped')),
               count(*) FILTER (WHERE status = 'good')
        FROM t GROUP BY 1
    """), {"uid": uid, "start": start, "gap": SESSION_GAP_S, "bucket": FATIGUE_STEP_MIN * 60,
           "last": len(FATIGUE_LABELS) - 1})).all()
    by_bucket = {b: (bad, good) for b, bad, good in rows}
    out = []
    for i, label in enumerate(FATIGUE_LABELS):
        bad, good = by_bucket.get(i, (0, 0))
        out.append(FatigueBucket(label=label, bad_ratio=round(bad / (bad + good), 3) if bad + good else None,
                                 minutes=round((bad + good) * READING_S / 60, 1)))
    return out


def _insights(scores: tuple[float | None, float | None], alerts: list[AlertTypeStat], fix: FixTime,
              heat: list[HeatCell], sess: Sessions, fatigue: list[FatigueBucket]) -> list[Insight]:
    out: list[Insight] = []
    cur, prev = scores
    if cur is None:
        return [Insight(tone="neutral", text="Chưa có dữ liệu tư thế trong kỳ này. Gắn thiết bị vào tài khoản "
                                             "và ngồi trước camera để hệ thống bắt đầu thống kê.")]
    if prev is None:
        out.append(Insight(tone="neutral", text=f"Điểm tư thế trung bình: {cur:.0f}/100. "
                                                "Kỳ trước chưa có dữ liệu để so sánh."))
    elif cur - prev >= 3:
        out.append(Insight(tone="good", text=f"Điểm tư thế trung bình tăng {cur - prev:.0f} điểm "
                                             f"(từ {prev:.0f} lên {cur:.0f}) so với kỳ trước."))
    elif prev - cur >= 3:
        out.append(Insight(tone="bad", text=f"Điểm tư thế trung bình giảm {prev - cur:.0f} điểm "
                                            f"(từ {prev:.0f} xuống {cur:.0f}) so với kỳ trước."))
    else:
        out.append(Insight(tone="neutral", text=f"Điểm tư thế trung bình giữ ổn định quanh {cur:.0f}/100."))

    total = sum(a.count for a in alerts)
    if total:
        top = alerts[0]
        out.append(Insight(tone="neutral", text=f"Cảnh báo gặp nhiều nhất: {ALERT_NAME.get(top.type, top.type)} "
                                                f"({top.count} lần, {round(100 * top.count / total)}% tổng số)."))

    if fix.avg_s is not None:
        if fix.prev_avg_s is not None and abs(fix.avg_s - fix.prev_avg_s) >= 2:
            faster = fix.avg_s < fix.prev_avg_s
            out.append(Insight(tone="good" if faster else "bad",
                               text=f"Sau khi đèn đỏ, bạn ngồi lại đúng tư thế sau trung bình {_fmt_s(fix.avg_s)}, "
                                    f"{'nhanh' if faster else 'chậm'} hơn {_fmt_s(abs(fix.avg_s - fix.prev_avg_s))} "
                                    "so với kỳ trước."))
        else:
            out.append(Insight(tone="neutral", text=f"Sau khi đèn đỏ, bạn ngồi lại đúng tư thế sau trung bình "
                                                    f"{_fmt_s(fix.avg_s)}."))

    hours: dict[int, list[float]] = {}           # hour -> [bad minutes, minutes]
    for c in heat:
        acc = hours.setdefault(c.hour, [0.0, 0.0])
        acc[0] += c.bad_ratio * c.minutes
        acc[1] += c.minutes
    ranked = sorted(((b / m, h) for h, (b, m) in hours.items() if m >= MIN_CELL_MIN), reverse=True)
    if len(ranked) >= 2 and ranked[0][0] > 0:
        ratio, h = ranked[0]
        out.append(Insight(tone="bad", text=f"Khung giờ ngồi sai nhiều nhất: {h:02d}:00–{h + 1:02d}:00 "
                                            f"({round(100 * ratio)}% thời gian ngồi)."))

    first, last = fatigue[0], fatigue[-1]
    if (first.bad_ratio is not None and last.bad_ratio is not None and first.minutes >= MIN_CELL_MIN
            and last.minutes >= MIN_CELL_MIN and last.bad_ratio >= first.bad_ratio * 1.3
            and last.bad_ratio - first.bad_ratio >= 0.05):
        out.append(Insight(tone="bad", text=f"Ngồi liên tục trên 45 phút, tỉ lệ ngồi sai tăng từ "
                                            f"{round(100 * first.bad_ratio)}% lên {round(100 * last.bad_ratio)}%. "
                                            "Nên đứng dậy nghỉ trước mốc này."))

    if sess.count and sess.over_limit / sess.count >= 0.3:
        out.append(Insight(tone="bad", text=f"{sess.over_limit}/{sess.count} phiên ngồi kéo dài quá "
                                            f"{sess.limit_min:.0f} phút."))
    elif sess.count:
        out.append(Insight(tone="good", text=f"Phần lớn phiên ngồi dưới {sess.limit_min:.0f} phút "
                                             f"(chỉ {sess.over_limit}/{sess.count} phiên vượt)."))
    return out


async def analytics(db: AsyncSession, user_id: int, days: int) -> AnalyticsData:
    tz = app_settings.APP_TIMEZONE
    zone = ZoneInfo(tz)
    today = datetime.now(zone).date()
    first_day = today - timedelta(days=days - 1)
    start = datetime.combine(first_day, time.min, zone)
    prev_start = start - timedelta(days=days)
    period = [first_day + timedelta(days=i) for i in range(days)]

    ms = await monitoring.get_settings(db, user_id)
    limit_min = float(ms.sit_max_min)
    daily = await monitoring._daily(db, user_id, days * 2)

    def avg_score(rows) -> float | None:
        scored = [d.score for d in rows if d.good_minutes + d.bad_minutes > 0]
        return sum(scored) / len(scored) if scored else None

    alerts = await _alerts_by_type(db, user_id, start, prev_start)
    fix = await _fix_time(db, user_id, start, prev_start, period, tz)
    heat = await _heatmap(db, user_id, start, tz)
    sess = await _sessions(db, user_id, start, tz, limit_min)
    fatigue = await _fatigue(db, user_id, start)
    await db.commit()                    # get_settings may have created the default row
    return AnalyticsData(
        days=days, start=first_day.isoformat(), alerts_by_type=alerts, fix_time=fix, heatmap=heat,
        sessions=sess, fatigue=fatigue,
        insights=_insights((avg_score(daily[days:]), avg_score(daily[:days])), alerts, fix, heat, sess, fatigue),
    )
