# Schema dữ liệu gốc từ thiết bị cho bảng xem chi tiết trên trang Lịch sử.
from datetime import datetime

from pydantic import BaseModel


# Một bản ghi tư thế 5 giây đúng như lưu trong DB.
class ReadingRow(BaseModel):
    ts: datetime
    device: str
    status: str
    neck_angle_deg: float | None
    nose_rel: float | None
    shoulder_tilt_deg: float | None
    distance_cm: float | None
    brightness: float | None
    confidence: float | None
    led: str


# Một trang bản ghi tư thế kèm tổng số và số đếm theo trạng thái.
class ReadingPage(BaseModel):
    total: int
    by_status: dict[str, int]
    items: list[ReadingRow]


# Một cảnh báo đúng như lưu trong DB.
class AlertRow(BaseModel):
    started_at: datetime
    ended_at: datetime | None
    duration_s: int | None
    type: str
    device: str
    acknowledged: bool
    sos_sent: bool
