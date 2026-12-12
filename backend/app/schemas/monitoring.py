# Schema cho thiết bị, cài đặt ngưỡng, servo, dashboard và cảnh báo.
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

UiStatus = Literal["good", "bad", "away"]


# Các trường người dùng chỉnh được trên trang Cài đặt.
class MonitorSettingsBase(BaseModel):
    neck_max_deg: float = Field(ge=5, le=90)
    neck_delta_deg: float = Field(ge=3, le=45)
    nose_rel_max: float = Field(ge=-1, le=0.5)
    nose_delta: float = Field(ge=0.02, le=1)
    bad_hold_s: float = Field(ge=3, le=120)
    too_close_cm: float = Field(ge=20, le=150)
    sit_max_min: float = Field(ge=1, le=240)
    buzzer_after_s: float = Field(ge=3, le=300)
    slump_sos_s: float = Field(ge=10, le=300)
    dark_brightness: float = Field(ge=0, le=255)
    buzzer_enabled: bool
    demo_mode: bool
    sos_email: EmailStr | None = None
    sos_telegram_chat_id: str | None = Field(default=None, max_length=64, pattern=r"^-?\d{3,20}$")
    sos_ntfy_topic: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{6,64}$")


# Dữ liệu cập nhật cài đặt.
class MonitorSettingsUpdate(MonitorSettingsBase):
    pass


# Cài đặt trả về cho trang web.
class MonitorSettingsRead(MonitorSettingsBase):
    baseline_neck_deg: float | None
    baseline_nose_rel: float | None
    calibrated_at: datetime | None
    calibration_pending: bool = False
    telegram_enabled: bool = False
    email_enabled: bool = False
    ntfy_server: str = ""
    mqtt_enabled: bool = False
    mqtt_connected: bool = False
    mqtt_broker: str = ""
    mqtt_topic: str = ""


# Bật tắt chế độ demo.
class DemoToggle(BaseModel):
    demo_mode: bool


# Cài đặt trả về edge worker sau mỗi lần gửi trạng thái.
class EdgeConfig(BaseModel):
    owned: bool
    neck_max_deg: float = 30
    neck_delta_deg: float = 15
    nose_rel_max: float = -0.18
    nose_delta: float = 0.175
    bad_hold_s: float = 10
    too_close_cm: float = 50
    sit_max_min: float = 45
    buzzer_after_s: float = 15
    slump_sos_s: float = 30
    dark_brightness: float = 40
    buzzer_enabled: bool = True
    demo_mode: bool = False
    baseline_neck_deg: float | None = None
    baseline_nose_rel: float | None = None
    calibrate_id: int = 0
    buzzer_test_id: int = 0


ServoDirection = Literal["up", "down", "left", "right"]


# Lệnh xoay servo theo bước hoặc theo góc tuyệt đối.
class ServoMove(BaseModel):
    direction: ServoDirection | None = None
    pan_deg: int | None = Field(default=None, strict=True, ge=30, le=150)
    tilt_deg: int | None = Field(default=None, strict=True, ge=0, le=50)

    # Bắt buộc chọn đúng một kiểu lệnh.
    @model_validator(mode="after")
    def one_kind(self) -> "ServoMove":
        angles = self.pan_deg is not None or self.tilt_deg is not None
        if (self.direction is None) == (not angles):
            raise ValueError("Gửi direction, hoặc pan_deg / tilt_deg.")
        return self

    # Đổi lệnh thành form gửi tới POST /servo của firmware.
    def form(self) -> dict[str, str]:
        if self.direction is not None:
            return {"direction": self.direction}
        out = {}
        if self.pan_deg is not None:
            out["pan"] = str(self.pan_deg)
        if self.tilt_deg is not None:
            out["tilt"] = str(self.tilt_deg)
        return out


# Góc hiện tại của hai servo.
class ServoAngles(BaseModel):
    pan_deg: int = Field(strict=True, ge=30, le=150)
    tilt_deg: int = Field(strict=True, ge=0, le=50)


# Thông tin thiết bị trả về trang web.
class DeviceRead(BaseModel):
    id: str
    name: str
    owner_username: str
    status: Literal["online", "offline"]
    firmware: str = ""
    ip: str | None = None
    rssi_dbm: int | None = None
    last_seen: str
    camera: dict = Field(default_factory=lambda: {"resolution": "", "fps": 0})
    servo: dict = Field(default_factory=lambda: {"pan_deg": 90, "tilt_deg": 90})
    led: Literal["green", "red", "yellow", "off"] = "off"
    buzzer_enabled: bool = True
    sensors: dict = Field(default_factory=lambda: {"ultrasonic": False, "camera": True, "led": False, "buzzer": False})
    claimable: bool = False
    owned_by_me: bool = False


# Tổng hợp tư thế của một ngày.
class DailySummary(BaseModel):
    date: str
    score: int
    good_minutes: float
    bad_minutes: float
    away_minutes: float
    alerts: int
    avg_neck_angle_deg: float


# Một đoạn trạng thái trên dòng thời gian.
class StatusSegment(BaseModel):
    start: str
    end: str
    status: UiStatus


# Giá trị trung bình theo giờ.
class HourValue(BaseModel):
    hour: int
    value: float | None


# Cảnh báo trả về trang web.
class PostureAlertRead(BaseModel):
    id: str
    ts: str
    type: str
    message: str
    duration_seconds: int
    device_id: str
    acknowledged: bool
    sos_sent: bool = False


# Số liệu một giờ trong ngày: phút đúng/sai, góc cổ trung bình, số cảnh báo.
class HourStat(BaseModel):
    hour: int
    good_minutes: float
    bad_minutes: float
    neck_deg: float | None
    alerts: int


# Phiên ngồi liên tục trong ngày (ngắt khi vắng quá 2 phút).
class DaySessions(BaseModel):
    count: int
    longest_min: float | None
    breaks: int
    sitting_min: float
    over_limit: int
    limit_min: float


# Chi tiết một ngày trên trang Lịch sử.
class DayDetail(BaseModel):
    date: str
    hourly: list[HourStat]
    sessions: DaySessions
    alerts: list[PostureAlertRead]


# Dữ liệu trang Dashboard.
class DashboardData(BaseModel):
    today: DailySummary
    week: list[DailySummary]
    timeline: list[StatusSegment]
    hourly_neck_angle: list[HourValue]
    device: DeviceRead | None
    recent_alerts: list[PostureAlertRead]


# Phản hồi chỉ có một thông báo.
class MessageOut(BaseModel):
    message: str


# Số cảnh báo của một ngày, dùng cho lịch cảnh báo.
class AlertDay(BaseModel):
    date: str
    count: int
    unread: int
