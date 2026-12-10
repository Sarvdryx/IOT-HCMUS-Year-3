"""Live posture state pushed by the edge worker (edge/scripts/live_posture.py --post ...)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AiStatus = Literal["good", "bad", "slumped", "no_person", "unknown"]
LedColor = Literal["green", "yellow", "red", "off"]
BuzzerMode = Literal["off", "beep", "continuous"]


class Point(BaseModel):
    x: float = Field(ge=-1, le=2)        # normalized image coordinates (may lie slightly outside)
    y: float = Field(ge=-1, le=2)
    v: float = Field(default=1.0, ge=0, le=1)   # visibility


class Calibration(BaseModel):
    id: int = Field(ge=0)                  # calibrate_id it answers (0 = started on the worker itself)
    ok: bool
    neck_deg: float | None = None
    nose_rel: float | None = None


class EdgeState(BaseModel):
    """One processed frame: what the AI saw and what the device should show."""

    status: AiStatus
    neck_angle_deg: float | None = None
    ear_in_frame: bool = False
    shoulder_tilt_deg: float | None = None
    nose_rel: float | None = None          # (nose_y - shoulders_y) / shoulder width; > 0: nose below shoulders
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
    fps: float = 0                          # frames the AI analysed per second
    camera_fps: float = 0                   # frames per second arriving from the camera (= relay video)
    source: str = Field(default="", max_length=200)
    relay_port: int | None = Field(default=None, ge=1, le=65535)  # worker re-serves the camera here
    truth_label: str = Field(default="", max_length=100)   # only when replaying a labelled video
    device_key: str = Field(default="edge-1", min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    close_up: bool = False                  # too close to the camera (HC-SR04), sent as status "bad"
    sos: bool = False                       # rising edge: slumped longer than slump_sos_s
    board_output: bool = False              # worker reached the board's /output lately (LED + buzzer work)
    calibration: Calibration | None = None  # set once when a calibration window finishes


class LiveState(BaseModel):
    device_id: str | None = None
    device_name: str | None = None
    owned_by_me: bool = False
    state: EdgeState | None
    received_at: datetime | None
    age_s: float | None
