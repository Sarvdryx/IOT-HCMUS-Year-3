"""API shapes for monitoring. Read models mirror frontend/src/types/iot.ts so pages need no mapping."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

UiStatus = Literal["good", "bad", "away"]


class MonitorSettingsBase(BaseModel):
    """What the user can change on the Settings page (report Bảng 2.1 chức năng 21-23)."""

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


class MonitorSettingsUpdate(MonitorSettingsBase):
    pass


class MonitorSettingsRead(MonitorSettingsBase):
    baseline_neck_deg: float | None
    baseline_nose_rel: float | None
    calibrated_at: datetime | None
    calibration_pending: bool = False
    telegram_enabled: bool = False      # server has TELEGRAM_BOT_TOKEN
    email_enabled: bool = False         # server has SMTP configured


class DemoToggle(BaseModel):
    demo_mode: bool


class EdgeConfig(BaseModel):
    """Returned to the edge worker on every POST /edge/state."""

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
    calibrate_id: int = 0               # > last handled id -> worker starts a 5 s calibration
    buzzer_test_id: int = 0             # > last handled id -> worker beeps the board's buzzer for 2 s


# ------------------------------------------------------------------ read models (types/iot.ts)
ServoDirection = Literal["up", "down", "left", "right"]


class ServoMove(BaseModel):
    """One step (direction, arrow buttons) or absolute angles (sliders); not both."""

    direction: ServoDirection | None = None
    pan_deg: int | None = Field(default=None, strict=True, ge=30, le=150)
    tilt_deg: int | None = Field(default=None, strict=True, ge=0, le=50)

    @model_validator(mode="after")
    def one_kind(self) -> "ServoMove":
        angles = self.pan_deg is not None or self.tilt_deg is not None
        if (self.direction is None) == (not angles):
            raise ValueError("Gửi direction, hoặc pan_deg / tilt_deg.")
        return self

    def form(self) -> dict[str, str]:
        """Form fields of the firmware's POST /servo (WifiControl.cpp)."""
        if self.direction is not None:
            return {"direction": self.direction}
        out = {}
        if self.pan_deg is not None:
            out["pan"] = str(self.pan_deg)
        if self.tilt_deg is not None:
            out["tilt"] = str(self.tilt_deg)
        return out


class ServoAngles(BaseModel):
    pan_deg: int = Field(strict=True, ge=30, le=150)
    tilt_deg: int = Field(strict=True, ge=0, le=50)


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
    claimable: bool = False             # not owned by anyone: the user can claim it
    owned_by_me: bool = False


class DailySummary(BaseModel):
    date: str
    score: int
    good_minutes: float
    bad_minutes: float
    away_minutes: float
    alerts: int
    avg_neck_angle_deg: float


class StatusSegment(BaseModel):
    start: str
    end: str
    status: UiStatus


class HourValue(BaseModel):
    hour: int
    value: float | None


class PostureAlertRead(BaseModel):
    id: str
    ts: str
    type: str
    message: str
    duration_seconds: int
    device_id: str
    acknowledged: bool
    sos_sent: bool = False


class DashboardData(BaseModel):
    today: DailySummary
    week: list[DailySummary]
    timeline: list[StatusSegment]
    hourly_neck_angle: list[HourValue]
    device: DeviceRead | None
    recent_alerts: list[PostureAlertRead]


class MessageOut(BaseModel):
    message: str
