# Schema cho thiết bị, cài đặt ngưỡng, servo, dashboard và cảnh báo.
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, ValidationInfo, field_validator, model_validator

from app.core.monitoring_config import POMODORO, USER_DEFAULTS, USER_LIMITS

UiStatus = Literal["good", "bad", "away"]


# Các trường người dùng chỉnh được trên trang Cài đặt.
class MonitorSettingsBase(BaseModel):
    neck_max_deg: float
    neck_delta_deg: float
    nose_rel_max: float
    nose_delta: float
    bad_hold_s: float
    too_close_cm: float
    buzzer_after_s: float
    slump_sos_s: float
    dark_brightness: float
    buzzer_enabled: bool
    demo_mode: bool
    sos_email: EmailStr | None = None
    sos_telegram_chat_id: str | None = Field(default=None, max_length=64, pattern=r"^-?\d{3,20}$")
    sos_ntfy_topic: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{6,64}$")


# Dữ liệu cập nhật cài đặt, giới hạn lấy từ config/monitoring.toml.
class MonitorSettingsUpdate(MonitorSettingsBase):
    # Từ chối giá trị nằm ngoài khoảng cho phép của từng ngưỡng.
    @field_validator(*USER_LIMITS)
    @classmethod
    def _in_range(cls, v: float, info: ValidationInfo) -> float:
        lim = USER_LIMITS[info.field_name]
        if not lim["min"] <= v <= lim["max"]:
            raise ValueError(f"phải nằm trong khoảng {lim['min']:g} đến {lim['max']:g}")
        return v


# Mặc định và giới hạn của một ngưỡng.
class SettingLimit(BaseModel):
    default: float
    min: float
    max: float
    step: float


# Quy tắc Pomodoro lấy từ config/monitoring.toml.
class PomodoroRules(BaseModel):
    focus_default: float
    focus_min: float
    focus_max: float
    focus_step: float
    break_default: float
    break_min: float
    break_max: float
    break_step: float
    presets: list[tuple[float, float]]
    complete_ratio: float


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
    limits: dict[str, SettingLimit] = Field(default_factory=dict)
    display: dict[str, float] = Field(default_factory=dict)
    pomodoro: PomodoroRules = Field(default_factory=lambda: PomodoroRules(**POMODORO))


# Bật tắt chế độ demo.
class DemoToggle(BaseModel):
    demo_mode: bool


# Cài đặt trả về edge worker sau mỗi lần gửi trạng thái.
class EdgeConfig(BaseModel):
    owned: bool
    neck_max_deg: float = USER_DEFAULTS["neck_max_deg"]
    neck_delta_deg: float = USER_DEFAULTS["neck_delta_deg"]
    nose_rel_max: float = USER_DEFAULTS["nose_rel_max"]
    nose_delta: float = USER_DEFAULTS["nose_delta"]
    bad_hold_s: float = USER_DEFAULTS["bad_hold_s"]
    too_close_cm: float = USER_DEFAULTS["too_close_cm"]
    buzzer_after_s: float = USER_DEFAULTS["buzzer_after_s"]
    slump_sos_s: float = USER_DEFAULTS["slump_sos_s"]
    dark_brightness: float = USER_DEFAULTS["dark_brightness"]
    buzzer_enabled: bool = USER_DEFAULTS["buzzer_enabled"]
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


# Phiên tập trung trang web gửi lên khi phiên kết thúc hoặc bị đặt lại.
class FocusSessionCreate(BaseModel):
    started_at: datetime
    ended_at: datetime
    planned_min: float
    actual_min: float = Field(ge=0)

    # Kiểm tra thời lượng theo quy tắc Pomodoro và thứ tự hai mốc thời gian.
    @model_validator(mode="after")
    def _check(self) -> "FocusSessionCreate":
        if not POMODORO["focus_min"] <= self.planned_min <= POMODORO["focus_max"]:
            raise ValueError(f"Thời lượng tập trung phải từ {POMODORO['focus_min']} đến {POMODORO['focus_max']} phút")
        if self.ended_at < self.started_at:
            raise ValueError("Thời điểm kết thúc phải sau thời điểm bắt đầu")
        self.actual_min = min(self.actual_min, self.planned_min)
        return self


# Một phiên tập trung kèm điểm tư thế trong phiên.
class FocusSessionRead(BaseModel):
    started_at: datetime
    ended_at: datetime
    planned_min: float
    actual_min: float
    completed: bool
    score: int | None
    good_minutes: float
    bad_minutes: float


# Tổng hợp phiên tập trung trong một ngày.
class DayFocus(BaseModel):
    count: int
    completed: int
    focus_min: float
    score: int | None
    sessions: list[FocusSessionRead]


# Chi tiết một ngày trên trang Lịch sử.
class DayDetail(BaseModel):
    date: str
    hourly: list[HourStat]
    focus: DayFocus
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
