# Schema dữ liệu trang Phân tích.
from typing import Literal

from pydantic import BaseModel


# Thống kê một loại cảnh báo, so với kỳ trước.
class AlertTypeStat(BaseModel):
    type: str
    count: int
    prev_count: int
    total_s: int
    avg_s: float | None
    max_s: int | None
    ack_rate: float | None


# Thời gian sửa tư thế trung bình của một ngày.
class FixTimePoint(BaseModel):
    date: str
    avg_s: float | None


# Thời gian người dùng ngồi lại đúng sau khi đèn đỏ.
class FixTime(BaseModel):
    avg_s: float | None
    median_s: float | None
    prev_avg_s: float | None
    samples: int
    by_day: list[FixTimePoint]


# Một ô bản đồ nhiệt theo thứ và giờ.
class HeatCell(BaseModel):
    weekday: int
    hour: int
    bad_ratio: float
    minutes: float


# Thống kê các phiên ngồi liên tục.
class Sessions(BaseModel):
    count: int
    per_day: float | None
    avg_min: float | None
    longest_min: float | None
    over_limit: int
    limit_min: float
    breaks_per_day: float | None


# Tỷ lệ ngồi sai theo phút thứ bao nhiêu của phiên.
class FatigueBucket(BaseModel):
    label: str
    bad_ratio: float | None
    minutes: float


# Một nhận xét rút ra từ số liệu.
class Insight(BaseModel):
    tone: Literal["good", "bad", "neutral"]
    text: str


# Toàn bộ dữ liệu trả về cho trang Phân tích.
class AnalyticsData(BaseModel):
    days: int
    start: str
    alerts_by_type: list[AlertTypeStat]
    fix_time: FixTime
    heatmap: list[HeatCell]
    sessions: Sessions
    fatigue: list[FatigueBucket]
    insights: list[Insight]
