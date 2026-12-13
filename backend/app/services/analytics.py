# Tính số liệu trang Phân tích từ posture_readings, alerts và focus_sessions.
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
    FocusStats,
    HeatCell,
    Insight,
)
from app.schemas.monitoring import DayDetail, HourStat
from app.services import focus, monitoring

READING_S = monitoring.SAVE_EVERY_S
FIX_TYPES = ("bad_posture", "too_close")
MIN_CELL_MIN = 30
MIN_BUCKET_MIN = 15

ALERT_NAME = {
    "bad_posture": "ngồi sai tư thế",
    "too_close": "ngồi quá gần",
    "poor_environment": "môi trường kém",
    "slumped": "nghi gục xuống bàn",
    "drowsy": "buồn ngủ",
    "device_offline": "mất kết nối",
}

# Ngày hôm nay theo múi giờ hiển thị.
def today() -> date:
    return datetime.now(ZoneInfo(app_settings.APP_TIMEZONE)).date()


# Định dạng số giây thành chuỗi phút giây.
def _fmt_s(s: float) -> str:
    s = round(s)
    return f"{s} giây" if s < 60 else f"{s // 60} phút {s % 60} giây" if s % 60 else f"{s // 60} phút"


# Trung bình, trả None nếu danh sách rỗng.
def _avg(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 1) if xs else None


# Đếm cảnh báo theo loại, so với kỳ trước.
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


# Thời gian trung bình người dùng sửa lại tư thế sau đèn đỏ.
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


# Tỷ lệ ngồi sai theo thứ và giờ.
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


# Rút ra vài nhận xét từ số liệu.
def _insights(scores: tuple[float | None, float | None], alerts: list[AlertTypeStat], fix: FixTime,
              heat: list[HeatCell], sess: FocusStats, fatigue: list[FatigueBucket]) -> list[Insight]:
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

    hours: dict[int, list[float]] = {}
    for c in heat:
        acc = hours.setdefault(c.hour, [0.0, 0.0])
        acc[0] += c.bad_ratio * c.minutes
        acc[1] += c.minutes
    ranked = sorted(((b / m, h) for h, (b, m) in hours.items() if m >= MIN_CELL_MIN), reverse=True)
    if len(ranked) >= 2 and ranked[0][0] > 0:
        ratio, h = ranked[0]
        out.append(Insight(tone="bad", text=f"Khung giờ ngồi sai nhiều nhất: {h:02d}:00–{h + 1:02d}:00 "
                                            f"({round(100 * ratio)}% thời gian ngồi)."))

    if not sess.count:
        out.append(Insight(tone="neutral", text="Chưa có phiên Pomodoro nào trong kỳ. Bật Pomodoro ở trang "
                                                "Giám sát để theo dõi tư thế theo từng phiên ngồi."))
        return out
    rate = sess.completed / sess.count
    out.append(Insight(tone="good" if rate >= 0.7 else "bad" if rate < 0.5 else "neutral",
                       text=f"Hoàn thành {sess.completed}/{sess.count} phiên tập trung ({round(100 * rate)}%), "
                            f"trung bình {sess.avg_min:.0f} phút mỗi phiên."))
    if sess.focus_score is not None and sess.other_score is not None and abs(sess.focus_score - sess.other_score) >= 5:
        better = sess.focus_score > sess.other_score
        out.append(Insight(tone="good" if better else "bad",
                           text=f"Điểm tư thế khi bật Pomodoro là {sess.focus_score}/100, "
                                f"{'cao' if better else 'thấp'} hơn lúc không bật ({sess.other_score}/100)."))

    filled = [b for b in fatigue if b.bad_ratio is not None and b.minutes >= MIN_BUCKET_MIN]
    if len(filled) >= 2:
        first, last = filled[0], filled[-1]
        if last.bad_ratio >= first.bad_ratio * 1.3 and last.bad_ratio - first.bad_ratio >= 0.05:
            out.append(Insight(tone="bad", text=f"Càng về cuối phiên tập trung bạn càng ngồi sai: từ "
                                                f"{round(100 * first.bad_ratio)}% ({first.label}) lên "
                                                f"{round(100 * last.bad_ratio)}% ({last.label}). "
                                                "Nên chọn phiên ngắn hơn."))
    return out


# Tính toàn bộ dữ liệu trang Phân tích cho một khoảng ngày.
async def analytics(db: AsyncSession, user_id: int, days: int) -> AnalyticsData:
    tz = app_settings.APP_TIMEZONE
    zone = ZoneInfo(tz)
    today = datetime.now(zone).date()
    first_day = today - timedelta(days=days - 1)
    start = datetime.combine(first_day, time.min, zone)
    prev_start = start - timedelta(days=days)
    period = [first_day + timedelta(days=i) for i in range(days)]

    daily = await monitoring._daily(db, user_id, days * 2)

    # Điểm tư thế trung bình của danh sách ngày.
    def avg_score(rows) -> float | None:
        scored = [d.score for d in rows if d.good_minutes + d.bad_minutes > 0]
        return sum(scored) / len(scored) if scored else None

    alerts = await _alerts_by_type(db, user_id, start, prev_start)
    fix = await _fix_time(db, user_id, start, prev_start, period, tz)
    heat = await _heatmap(db, user_id, start, tz)
    sess = await focus.stats(db, user_id, start)
    fatigue = await focus.fatigue(db, user_id, start)
    await db.commit()
    return AnalyticsData(
        days=days, start=first_day.isoformat(), alerts_by_type=alerts, fix_time=fix, heatmap=heat,
        focus=sess, fatigue=fatigue,
        insights=_insights((avg_score(daily[days:]), avg_score(daily[:days])), alerts, fix, heat, sess, fatigue),
    )


# Chi tiết một ngày cho trang Lịch sử: số liệu theo giờ, phiên tập trung, cảnh báo.
async def day_detail(db: AsyncSession, user_id: int, day: date) -> DayDetail:
    tz = app_settings.APP_TIMEZONE
    zone = ZoneInfo(tz)
    start = datetime.combine(day, time.min, zone)
    end = start + timedelta(days=1)
    to_min = READING_S / 60

    rows = (await db.execute(text("""
        SELECT extract(hour FROM ts AT TIME ZONE :tz)::int,
               count(*) FILTER (WHERE status = 'good'),
               count(*) FILTER (WHERE status IN ('bad', 'slumped')),
               avg(neck_angle_deg) FILTER (WHERE status IN ('good', 'bad', 'slumped'))
        FROM posture_readings
        WHERE user_id = :uid AND ts >= :start AND ts < :end
        GROUP BY 1
    """), {"uid": user_id, "tz": tz, "start": start, "end": end})).all()
    alerts = await monitoring.alerts_between(db, user_id, start, end)
    per_hour: dict[int, int] = {}
    for a in alerts:
        h = datetime.fromisoformat(a.ts).astimezone(zone).hour
        per_hour[h] = per_hour.get(h, 0) + 1
    stats = {h: (good, bad, neck) for h, good, bad, neck in rows}
    hourly = [
        HourStat(hour=h, good_minutes=round(stats.get(h, (0, 0, None))[0] * to_min, 1),
                 bad_minutes=round(stats.get(h, (0, 0, None))[1] * to_min, 1),
                 neck_deg=round(float(stats[h][2]), 1) if h in stats and stats[h][2] is not None else None,
                 alerts=per_hour.get(h, 0))
        for h in sorted(set(stats) | set(per_hour))
    ]

    day_focus = await focus.day(db, user_id, day)
    await db.commit()
    return DayDetail(date=day.isoformat(), hourly=hourly, focus=day_focus, alerts=alerts)
