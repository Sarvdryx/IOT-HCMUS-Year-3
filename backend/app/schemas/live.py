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
    fps: float = 0
    source: str = Field(default="", max_length=200)
    truth_label: str = Field(default="", max_length=100)   # only when replaying a labelled video


class LiveState(BaseModel):
    state: EdgeState | None
    received_at: datetime | None
    age_s: float | None
