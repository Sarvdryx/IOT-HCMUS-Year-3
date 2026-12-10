# Schema trạng thái trực tiếp edge worker gửi lên và trang Live đọc về.
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AiStatus = Literal["good", "bad", "slumped", "no_person", "unknown"]
LedColor = Literal["green", "yellow", "red", "off"]
BuzzerMode = Literal["off", "beep", "continuous"]


# Một điểm khung xương đã chuẩn hóa.
class Point(BaseModel):
    x: float = Field(ge=-1, le=2)
    y: float = Field(ge=-1, le=2)
    v: float = Field(default=1.0, ge=0, le=1)


# Kết quả một lần hiệu chỉnh.
class Calibration(BaseModel):
    id: int = Field(ge=0)
    ok: bool
    neck_deg: float | None = None
    nose_rel: float | None = None


# Kết quả AI của một khung hình và trạng thái LED, còi.
class EdgeState(BaseModel):
    status: AiStatus
    neck_angle_deg: float | None = None
    ear_in_frame: bool = False
    shoulder_tilt_deg: float | None = None
    nose_rel: float | None = None
    shoulder_width: float | None = None
    brightness: float = Field(ge=0, le=255)
    confidence: float = Field(ge=0, le=1)
    distance_cm: float | None = None
    led: LedColor
    buzzer: BuzzerMode = "off"
    active_alerts: list[str] = Field(default_factory=list, max_length=10)
    sitting_s: float = 0
    calibrated: bool = False
    neck_limit_deg: float | None = None
    nose_limit: float | None = None
    keypoints: dict[str, Point] = Field(default_factory=dict, max_length=20)
    inference_ms: float = 0
    fps: float = 0
    camera_fps: float = 0
    source: str = Field(default="", max_length=200)
    relay_port: int | None = Field(default=None, ge=1, le=65535)
    truth_label: str = Field(default="", max_length=100)
    device_key: str = Field(default="edge-1", min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    close_up: bool = False
    sos: bool = False
    board_output: bool = False
    calibration: Calibration | None = None


# Trạng thái trực tiếp trả về trang Live.
class LiveState(BaseModel):
    device_id: str | None = None
    device_name: str | None = None
    owned_by_me: bool = False
    state: EdgeState | None
    received_at: datetime | None
    age_s: float | None
