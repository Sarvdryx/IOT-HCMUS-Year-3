# Phiên tập trung Pomodoro: ghi phiên, đọc phiên kèm điểm tư thế, thống kê cho Lịch sử và Phân tích.
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings as app_settings
from app.core.monitoring_config import POMODORO
from app.models.monitoring import FocusSession
from app.schemas.analytics import FatigueBucket, FocusStats
from app.schemas.monitoring import DayFocus, FocusSessionCreate, FocusSessionRead
from app.services.live_state import live_store
from app.services.monitoring import SAVE_EVERY_S

TO_MIN = SAVE_EVERY_S / 60
FATIGUE_STEP_MIN = int(POMODORO["fatigue_step_min"])
FATIGUE_BUCKETS = int(POMODORO["fatigue_buckets"])

_SESSIONS_SQL = """
    SELECT f.started_at, f.ended_at, f.planned_min, f.actual_min, f.completed,
           count(r.id) FILTER (WHERE r.status = 'good'),
           count(r.id) FILTER (WHERE r.status IN ('bad', 'slumped'))
    FROM focus_sessions f
    LEFT JOIN posture_readings r ON r.user_id = f.user_id AND r.ts >= f.started_at AND r.ts < f.ended_at
    WHERE f.user_id = :uid AND f.started_at >= :start AND f.started_at < :end
    GROUP BY f.id
    ORDER BY f.started_at
"""


# Điểm tư thế từ số bản ghi đúng và sai, giống công thức điểm ngày.
def _score(good: int, bad: int) -> int | None:
    return round(100 * good / (good + bad)) if good + bad else None


# Nhãn các nhóm phút trong phiên, ví dụ 0 đến 10 phút và trên 30 phút.
def fatigue_labels() -> list[str]:
    s = FATIGUE_STEP_MIN
    return [f"{i * s}–{(i + 1) * s} phút" for i in range(FATIGUE_BUCKETS - 1)] + [f"Trên {(FATIGUE_BUCKETS - 1) * s} phút"]


# Ghi một phiên tập trung, gắn với thiết bị đang theo dõi người dùng nếu có.
async def record(db: AsyncSession, user_id: int, data: FocusSessionCreate) -> FocusSessionRead:
    rt = live_store.for_user(user_id)
    device_id = rt.device_id if rt is not None and rt.owner_id == user_id else None
    completed = data.actual_min >= data.planned_min * float(POMODORO["complete_ratio"])
    db.add(FocusSession(user_id=user_id, device_id=device_id, started_at=data.started_at, ended_at=data.ended_at,
                        planned_min=data.planned_min, actual_min=round(data.actual_min, 1), completed=completed))
    await db.commit()
    rows = await _rows(db, user_id, data.started_at, data.started_at + timedelta(microseconds=1))
    return rows[-1]


# Đọc các phiên bắt đầu trong khoảng thời gian, kèm điểm tư thế trong phiên.
async def _rows(db: AsyncSession, user_id: int, start: datetime, end: datetime) -> list[FocusSessionRead]:
    rows = (await db.execute(text(_SESSIONS_SQL), {"uid": user_id, "start": start, "end": end})).all()
    return [FocusSessionRead(started_at=s, ended_at=e, planned_min=p, actual_min=a, completed=c, score=_score(g, b),
                             good_minutes=round(g * TO_MIN, 1), bad_minutes=round(b * TO_MIN, 1))
            for s, e, p, a, c, g, b in rows]


# Các phiên tập trung trong một ngày theo múi giờ hiển thị.
async def day(db: AsyncSession, user_id: int, d: date) -> DayFocus:
    zone = ZoneInfo(app_settings.APP_TIMEZONE)
    start = datetime.combine(d, time.min, zone)
    sessions = await _rows(db, user_id, start, start + timedelta(days=1))
    good = sum(s.good_minutes for s in sessions)
    bad = sum(s.bad_minutes for s in sessions)
    return DayFocus(count=len(sessions), completed=sum(s.completed for s in sessions),
                    focus_min=round(sum(s.actual_min for s in sessions), 1),
                    score=round(100 * good / (good + bad)) if good + bad else None, sessions=sessions)


# Thống kê phiên tập trung từ thời điểm start, so điểm trong phiên với phần còn lại.
async def stats(db: AsyncSession, user_id: int, start: datetime) -> FocusStats:
    sessions = await _rows(db, user_id, start, datetime.now(start.tzinfo) + timedelta(days=1))
    total = (await db.execute(text("""
        SELECT count(*) FILTER (WHERE status = 'good'), count(*) FILTER (WHERE status IN ('bad', 'slumped'))
        FROM posture_readings WHERE user_id = :uid AND ts >= :start
    """), {"uid": user_id, "start": start})).one()
    if not sessions:
        return FocusStats(count=0, completed=0, per_day=None, avg_min=None, focus_score=None,
                          other_score=_score(int(total[0]), int(total[1])))
    zone = ZoneInfo(app_settings.APP_TIMEZONE)
    days = {s.started_at.astimezone(zone).date() for s in sessions}
    fg = round(sum(s.good_minutes for s in sessions) / TO_MIN)
    fb = round(sum(s.bad_minutes for s in sessions) / TO_MIN)
    return FocusStats(
        count=len(sessions), completed=sum(s.completed for s in sessions),
        per_day=round(len(sessions) / len(days), 1),
        avg_min=round(sum(s.actual_min for s in sessions) / len(sessions), 1),
        focus_score=_score(fg, fb), other_score=_score(max(0, int(total[0]) - fg), max(0, int(total[1]) - fb)),
    )


# Tỷ lệ ngồi sai theo phút thứ bao nhiêu của phiên tập trung.
async def fatigue(db: AsyncSession, user_id: int, start: datetime) -> list[FatigueBucket]:
    rows = (await db.execute(text("""
        SELECT least(floor(extract(epoch FROM r.ts - f.started_at) / :bucket), :last)::int,
               count(*) FILTER (WHERE r.status IN ('bad', 'slumped')),
               count(*) FILTER (WHERE r.status = 'good')
        FROM focus_sessions f
        JOIN posture_readings r ON r.user_id = f.user_id AND r.ts >= f.started_at AND r.ts < f.ended_at
        WHERE f.user_id = :uid AND f.started_at >= :start
        GROUP BY 1
    """), {"uid": user_id, "start": start, "bucket": FATIGUE_STEP_MIN * 60, "last": FATIGUE_BUCKETS - 1})).all()
    by_bucket = {b: (bad, good) for b, bad, good in rows}
    out = []
    for i, label in enumerate(fatigue_labels()):
        bad, good = by_bucket.get(i, (0, 0))
        out.append(FatigueBucket(label=label, bad_ratio=round(bad / (bad + good), 3) if bad + good else None,
                                 minutes=round((bad + good) * TO_MIN, 1)))
    return out
