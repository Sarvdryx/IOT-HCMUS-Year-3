"""Alert decision engine - Smart Posture Monitor, Nhom 06.

Pure logic, no I/O: easy to unit-test and to fast-forward in demo mode.
One AlertEngine per device. Input every frame: FrameResult + distance (cm or None).
Output: what the LEDs / buzzer should show and which alerts just started.
Same rules as report/code/alert_engine.py (branch docs), thresholds = tab:nguong.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .drowsiness import HiddenSlump, NodCounter
from .features import FrameResult, PostureStatus


@dataclass
class Thresholds:                      # defaults; each user can override them
    bad_hold_s: float = 10.0           # bad posture / too close must last this long
    too_close_cm: float = 50.0
    sit_max_min: float = 45.0
    away_reset_s: float = 120.0        # away from the seat this long -> new session
    buzzer_after_s: float = 15.0       # red LED ignored this long -> beep
    slump_sos_s: float = 30.0          # slumped this long -> SOS
    dark_brightness: float = 40.0      # mean gray level, 0..255
    poor_env_hold_s: float = 10.0
    no_person_cm: float = 150.0
    gap_tolerance_s: float = 1.5       # short dropouts inside a condition don't restart its timer
    dark_presence_s: float = 120.0     # no HC-SR04: a dark frame within this time of the last
                                       # sighting still counts as "someone is there" (-> yellow)
    # slumped with the face hidden (head on the desk), see drowsiness.HiddenSlump
    head_down_nose_rel: float = 0.0    # last tracked nose at the shoulder line or lower ...
    head_drop: float = 0.3             # ... or dropped this much (shoulder widths) ...
    head_down_lookback_s: float = 6.0  # ... within this time before the camera lost the user
    still_motion: float = 0.03         # share of changed pixels around the user; below = lying still
    move_cancel_s: float = 3.0         # moving this long ends the episode (picking something up)
    leave_cm: float = 25.0             # HC-SR04 distance grows this much -> leaned back / left
    # too close to the camera: the frame is lost as well, see drowsiness.HiddenSlump
    close_lost_cm: float = 30.0        # camera lost the user and the HC-SR04 reads closer -> leaning in
    approach_cm: float = 20.0          # ... or the distance dropped this much below the seated level
    seated_window_s: float = 20.0      # seated level = median distance while the camera saw them upright
    # nodding off, see drowsiness.NodCounter
    nod_amp: float = 0.25              # nose dips this far (shoulder widths) below the usual level
    nod_max_s: float = 3.0             # ... and comes back within this time
    nod_window_s: float = 60.0
    nod_count: int = 3                 # nods within the window -> "drowsy" (yellow LED)
    nod_baseline_s: float = 20.0       # usual level = median nose position over this time


@dataclass
class Decision:
    led: str                           # off | green | yellow | red
    buzzer: str                        # off | beep | continuous
    new_alerts: list[str] = field(default_factory=list)
    active: list[str] = field(default_factory=list)
    sos: bool = False
    sitting_s: float = 0.0
    hidden_slump: bool = False         # slumped while the camera cannot see the face (status -> slumped)
    nods: int = 0                      # nods in the last nod_window_s
    close_up: bool = False             # too close to the camera (frame lost or "slumped" nose), not a slump


class _Timer:
    """Remembers since when a condition has been (almost) continuously true.

    Gaps shorter than `release_s` (a few frames where the model is unsure, or one
    stray "good" frame) do not restart the count; a longer gap does.
    """

    def __init__(self, release_s: float = 0.0) -> None:
        self.release_s = release_s
        self.since: float | None = None
        self.last_true: float | None = None

    def update(self, active: bool, now: float) -> float:
        if active:
            if self.since is None:
                self.since = now
            self.last_true = now
            return now - self.since
        if self.since is not None and now - self.last_true <= self.release_s:
            return self.last_true - self.since      # holding through a short gap
        self.since = self.last_true = None
        return 0.0


class AlertEngine:
    def __init__(self, th: Thresholds | None = None, speed: float = 1.0,
                 buzzer_enabled: bool = True) -> None:
        self.th = th or Thresholds()
        self.speed = speed               # demo mode: 90 -> 45 min becomes 30 s
        self.buzzer_enabled = buzzer_enabled
        g = self.th.gap_tolerance_s
        self.bad, self.close, self.poor = _Timer(g), _Timer(g), _Timer(g)
        self.slump, self.red = _Timer(g), _Timer(g)
        self.sit_start: float | None = None
        self.last_present: float | None = None
        self.last_seen: float | None = None      # last time the camera or the distance sensor saw someone
        self.active: set[str] = set()
        self._sos_sent = False
        self.hidden = HiddenSlump(self.th)
        self.nodding = NodCounter(self.th)

    def reset_sitting(self) -> None:
        self.sit_start = None

    def update(self, now: float, frame: FrameResult,
               distance_cm: float | None = None) -> Decision:
        th = self.th
        has_dist = distance_cm is not None and distance_cm > 0
        camera_sees = frame.status != PostureStatus.NO_PERSON
        dark_now = frame.brightness < th.dark_brightness
        # Report: HC-SR04 tells that someone is still there when the image is too dark for the AI.
        # Only then: in normal light the camera decides, so a sensor that echoes off the desk or
        # a wall cannot invent a person (red LED + buzzer with nobody in front of the board).
        seen = camera_sees or (dark_now and has_dist and distance_cm < th.no_person_cm)
        if seen:
            self.last_seen = now
        # Without the sensor (webcam tests) the person "disappears" in the dark; keep them present
        # for a while so the dark room gives the yellow LED instead of switching the LED off.
        still_there = (not has_dist and dark_now and self.last_seen is not None
                       and now - self.last_seen <= th.dark_presence_s)
        hidden = self.hidden.update(now, frame, distance_cm)
        close_up = self.hidden.close_up
        nods = self.nodding.update(now, frame)
        present = seen or still_there or hidden or close_up

        # Sitting time: short breaks keep the session, long ones reset it
        if present:
            away = (self.last_present is not None
                    and now - self.last_present > th.away_reset_s / self.speed)
            if self.sit_start is None or away:
                self.sit_start = now
            self.last_present = now
        sitting_s = (now - self.sit_start) * self.speed if (present and self.sit_start is not None) else 0.0

        bad_for = self.bad.update(present and frame.status == PostureStatus.BAD, now)
        # "Too close" is about the user: only while the camera sees someone, or right after it lost
        # them because their face came up to the lens (HiddenSlump.close_up)
        close_for = self.close.update(close_up or (camera_sees and not hidden and has_dist
                                                   and distance_cm < th.too_close_cm), now)
        dark = frame.brightness < th.dark_brightness or frame.status == PostureStatus.UNKNOWN
        poor_for = self.poor.update(present and dark and not hidden and not close_up, now)
        slumped_frame = frame.status == PostureStatus.SLUMPED and not close_up
        slump_for = self.slump.update(slumped_frame or hidden, now)

        conditions = {
            "bad_posture": bad_for >= th.bad_hold_s,
            "too_close": close_for >= th.bad_hold_s,
            "long_sitting": present and sitting_s >= th.sit_max_min * 60,
            "poor_environment": poor_for >= th.poor_env_hold_s,
            "slumped": slump_for >= th.bad_hold_s,
            "drowsy": present and nods >= th.nod_count,
        }
        # Report an alert once, when it starts (rising edge)
        new_alerts = [k for k, on in conditions.items() if on and k not in self.active]
        self.active = {k for k, on in conditions.items() if on}

        red = any(conditions[k] for k in ("bad_posture", "too_close", "long_sitting", "slumped"))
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
        elif conditions["poor_environment"] or conditions["drowsy"]:
            led = "yellow"
        else:
            led = "green"

        buzzer = "off"
        if self.buzzer_enabled:
            if conditions["slumped"] and slump_for >= th.slump_sos_s:
                buzzer = "continuous"
            elif red and red_for >= th.buzzer_after_s:
                buzzer = "beep"
        return Decision(led, buzzer, new_alerts, sorted(self.active), sos, sitting_s,
                        hidden_slump=hidden and frame.status != PostureStatus.SLUMPED, nods=nods,
                        close_up=close_up)
