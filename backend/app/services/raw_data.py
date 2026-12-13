# Đọc dữ liệu gốc của một ngày từ posture_readings và alerts để xem trên web, có phân trang và xuất CSV.
import csv
import io
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings as app_settings
from app.schemas.raw_data import AlertRow, ReadingPage, ReadingRow

READING_COLUMNS = ("ts", "device", "status", "neck_angle_deg", "nose_rel", "shoulder_tilt_deg",
                   "distance_cm", "brightness", "confidence", "led")
_READINGS_SQL = """
    SELECT r.ts, d.name, r.status, r.neck_angle_deg, r.nose_rel, r.shoulder_tilt_deg,
           r.distance_cm, r.brightness, r.confidence, r.led
    FROM posture_readings r JOIN devices d ON d.id = r.device_id
    WHERE r.user_id = :uid AND r.ts >= :start AND r.ts < :end {status}
    ORDER BY r.ts
"""


# Khoảng thời gian của một ngày theo múi giờ hiển thị.
def _bounds(d: date) -> tuple[datetime, datetime]:
    start = datetime.combine(d, time.min, ZoneInfo(app_settings.APP_TIMEZONE))
    return start, start + timedelta(days=1)


# Một trang bản ghi tư thế của ngày, lọc theo trạng thái nếu có.
async def readings(db: AsyncSession, user_id: int, d: date, status: str | None,
                   offset: int, limit: int) -> ReadingPage:
    start, end = _bounds(d)
    params = {"uid": user_id, "start": start, "end": end, "status": status, "offset": offset, "limit": limit}
    counts = (await db.execute(text("""
        SELECT status, count(*) FROM posture_readings
        WHERE user_id = :uid AND ts >= :start AND ts < :end GROUP BY status
    """), params)).all()
    by_status = {s: int(n) for s, n in counts}
    where = "AND r.status = :status" if status else ""
    rows = (await db.execute(text(_READINGS_SQL.format(status=where) + " OFFSET :offset LIMIT :limit"), params)).all()
    return ReadingPage(
        total=by_status.get(status, 0) if status else sum(by_status.values()), by_status=by_status,
        items=[ReadingRow(**dict(zip(READING_COLUMNS, r, strict=True))) for r in rows],
    )


# Toàn bộ bản ghi tư thế của ngày dạng CSV, giờ theo múi giờ hiển thị, có BOM để Excel đọc đúng tiếng Việt.
async def readings_csv(db: AsyncSession, user_id: int, d: date) -> str:
    start, end = _bounds(d)
    rows = (await db.execute(text(_READINGS_SQL.format(status="")),
                             {"uid": user_id, "start": start, "end": end})).all()
    zone = ZoneInfo(app_settings.APP_TIMEZONE)
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf)
    w.writerow(READING_COLUMNS)
    w.writerows((r[0].astimezone(zone).strftime("%Y-%m-%d %H:%M:%S"), *r[1:]) for r in rows)
    return buf.getvalue()


# Các cảnh báo bắt đầu trong ngày, đủ mọi cột.
async def alerts(db: AsyncSession, user_id: int, d: date) -> list[AlertRow]:
    start, end = _bounds(d)
    rows = (await db.execute(text("""
        SELECT a.started_at, a.ended_at, a.duration_s, a.type, d.name, a.acknowledged, a.sos_sent
        FROM alerts a JOIN devices d ON d.id = a.device_id
        WHERE a.user_id = :uid AND a.started_at >= :start AND a.started_at < :end
        ORDER BY a.started_at
    """), {"uid": user_id, "start": start, "end": end})).all()
    return [AlertRow(started_at=s, ended_at=e, duration_s=du, type=t, device=dev, acknowledged=ack, sos_sent=sos)
            for s, e, du, t, dev, ack, sos in rows]
