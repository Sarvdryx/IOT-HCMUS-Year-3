"""Alert decision engine (draft) - Smart Posture Monitor, Nhom 06.

Pure logic, no I/O: easy to unit-test and to fast-forward in demo mode.
One AlertEngine per device. Input every frame: FrameResult + distance.
Output: what the LEDs / buzzer should show and which alerts just started.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .edge_inference import FrameResult, PostureStatus


@dataclass
class Thresholds:                      # defaults; each user can override them
    neck_max_deg: float = 30.0
    bad_hold_s: float = 10.0           # bad posture / too close must last this long
    too_close_cm: float = 50.0
    sit_max_min: float = 45.0
    away_reset_s: float = 120.0        # away from the seat this long -> new session
    buzzer_after_s: float = 15.0       # red LED ignored this long -> beep
    slump_sos_s: float = 30.0          # slumped this long -> SOS
    dark_brightness: float = 40.0      # mean gray level, 0..255
    min_confidence: float = 0.5
    poor_env_hold_s: float = 10.0
    no_person_cm: float = 150.0


@dataclass
class Decision:
    led: str                           # off | green | yellow | red
    buzzer: str                        # off | beep | continuous
    new_alerts: list[str] = field(default_factory=list)
    sos: bool = False
    sitting_s: float = 0.0


class _Timer:
    """Remembers since when a condition has been continuously true."""

    def __init__(self) -> None:
        self.since: float | None = None

    def update(self, active: bool, now: float) -> float:
        if not active:
            self.since = None
            return 0.0
        if self.since is None:
            self.since = now
        return now - self.since


class AlertEngine:
    def __init__(self, th: Thresholds, speed: float = 1.0,
                 buzzer_enabled: bool = True) -> None:
        self.th = th
        self.speed = speed               # demo mode: 90 -> 45 min becomes 30 s
        self.buzzer_enabled = buzzer_enabled
        self.bad, self.close, self.poor = _Timer(), _Timer(), _Timer()
        self.slump, self.red = _Timer(), _Timer()
        self.sit_start: float | None = None
        self.last_present: float | None = None
        self.active: set[str] = set()
        self._sos_sent = False

    def update(self, now: float, frame: FrameResult,
               distance_cm: float | None) -> Decision:
        th = self.th
        has_dist = distance_cm is not None and distance_cm > 0
        present = (frame.status != PostureStatus.NO_PERSON
                   or (has_dist and distance_cm < th.no_person_cm))

        # Sitting time: short breaks keep the session, long ones reset it
        if present:
            away = (self.last_present is not None
                    and now - self.last_present > th.away_reset_s / self.speed)
            if self.sit_start is None or away:
                self.sit_start = now
            self.last_present = now
        sitting_s = now - self.sit_start if (present and self.sit_start) else 0.0

        bad_for = self.bad.update(present and frame.status == PostureStatus.BAD, now)
        close_for = self.close.update(
            present and has_dist and distance_cm < th.too_close_cm, now)
        dark = (frame.brightness < th.dark_brightness
                or frame.status == PostureStatus.UNKNOWN)
        poor_for = self.poor.update(present and dark, now)
        slump_for = self.slump.update(frame.status == PostureStatus.SLUMPED, now)

        conditions = {
            "bad_posture": bad_for >= th.bad_hold_s,
            "too_close": close_for >= th.bad_hold_s,
            "long_sitting": present and sitting_s >= th.sit_max_min * 60 / self.speed,
            "poor_environment": poor_for >= th.poor_env_hold_s,
            "slumped": slump_for >= th.bad_hold_s,   # stored as an SOS event
        }
        # Report an alert once, when it starts (rising edge)
        new_alerts = [k for k, on in conditions.items() if on and k not in self.active]
        self.active = {k for k, on in conditions.items() if on}

        red = any(conditions[k] for k in
                  ("bad_posture", "too_close", "long_sitting", "slumped"))
        red_for = self.red.update(red, now)

        sos = slump_for >= th.slump_sos_s and not self._sos_sent
        if sos:
            self._sos_sent = True
        if slump_for == 0:
            self._sos_sent = False

        if not present:
            led = "off"
        elif red:
            led = "red"
        elif conditions["poor_environment"]:
            led = "yellow"
        else:
            led = "green"

        buzzer = "off"
        if self.buzzer_enabled:
            if slump_for >= th.slump_sos_s:
                buzzer = "continuous"
            elif red_for >= th.buzzer_after_s:
                buzzer = "beep"
        return Decision(led, buzzer, new_alerts, sos, sitting_s)
