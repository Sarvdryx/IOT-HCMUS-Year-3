"""Slumped with the face hidden, and nodding off - Smart Posture Monitor, Nhom 06.

Pure logic, no I/O (unit-tested in tests/test_drowsiness.py). Used by AlertEngine.

HiddenSlump (level 1)
    With the head on the desk MediaPipe loses the nose / shoulders, so the frame is NO_PERSON or
    UNKNOWN instead of SLUMPED. Like camera fall detectors, no single cue decides; all of these must
    hold:
      1. the head went DOWN just before the camera lost it (standing up moves it up / out),
      2. the HC-SR04 still sees someone and the distance did not grow (when the sensor is there),
      3. the user lies STILL (few changed pixels where they were sitting),
    and the engine then applies the usual durations (10 s -> red, 30 s -> SOS).
    The episode ends when the camera sees the user upright again, the sensor says they left,
    or they keep moving for a few seconds (picking something up from the floor).

    Too close to the camera (close_up)
    Leaning into the camera also loses the frame (only the face fills it), and the nose often
    seems to sink on the way in. The HC-SR04 tells the two apart: a head on the desk drops below
    the sensor, which then still sees the back at about the seated distance, while a face leaning
    in comes much closer. So when the camera loses the user and the sensor reads closer than
    close_lost_cm, or approach_cm closer than the seated level, it is "too close", not a slump.
    Without the sensor nothing changes.

NodCounter (level 2)
    Nodding off: the nose dips well below the user's recent level and comes back up within a
    few seconds, several times a minute. A long dip is bad posture, not a nod.
"""

from __future__ import annotations

from collections import deque
from statistics import median
from typing import TYPE_CHECKING

from .features import FrameResult, PostureStatus

if TYPE_CHECKING:
    from .alert_engine import Thresholds

TRACKED = (PostureStatus.GOOD, PostureStatus.BAD, PostureStatus.SLUMPED)
UPRIGHT = (PostureStatus.GOOD, PostureStatus.BAD)
LOST = (PostureStatus.NO_PERSON, PostureStatus.UNKNOWN)


class HiddenSlump:
    def __init__(self, th: Thresholds) -> None:
        self.th = th
        self.track: deque[tuple[float, float]] = deque()   # (t, nose_rel) of tracked frames
        self.since: float | None = None                    # episode start
        self.ref_dist: float | None = None
        self.moving_since: float | None = None
        self.seated: deque[tuple[float, float]] = deque()  # (t, cm) while the camera sees them upright
        self.last_tracked: float | None = None
        self.close_up = False               # camera lost the user because they are too close to it

    @property
    def active(self) -> bool:
        return self.since is not None

    def _cancel(self) -> None:
        self.since = self.ref_dist = self.moving_since = None
        self.track.clear()                  # a new episode needs a new "head went down"

    def head_went_down(self, now: float) -> bool:
        th = self.th
        recent = [v for t, v in self.track if now - t <= th.head_down_lookback_s]
        if not recent:
            return False
        return recent[-1] >= th.head_down_nose_rel or recent[-1] - min(recent) >= th.head_drop

    def seated_level(self) -> float | None:
        return median(d for _, d in self.seated) if self.seated else None

    def _leaning_in(self, now: float, distance_cm: float | None) -> bool:
        th = self.th
        if distance_cm is None:
            return False
        # only right after the camera lost a user it was tracking (or while we already know
        # someone is there), so the sensor echoing off the desk cannot invent a close-up
        recent = self.last_tracked is not None and now - self.last_tracked <= th.head_down_lookback_s
        if not (self.close_up or self.active or recent):
            return False
        if distance_cm < th.close_lost_cm:
            return True
        seated = self.seated_level()
        return seated is not None and seated - distance_cm >= th.approach_cm

    def update(self, now: float, frame: FrameResult, distance_cm: float | None) -> bool:
        th = self.th
        has_dist = distance_cm is not None and distance_cm > 0

        if frame.status in TRACKED and frame.nose_rel is not None:
            self.last_tracked = now
            if frame.status in UPRIGHT:
                if self.active:
                    self._cancel()          # the camera sees them sitting up again
                if has_dist:
                    self.seated.append((now, distance_cm))
            while self.seated and now - self.seated[0][0] > th.seated_window_s:
                self.seated.popleft()
            self.track.append((now, frame.nose_rel))
            while self.track and now - self.track[0][0] > th.head_down_lookback_s:
                self.track.popleft()
            # SLUMPED frames are handled by the camera rule, unless the "low nose" is really the
            # face close to the lens (the engine then ignores the SLUMPED status)
            self.close_up = (frame.status == PostureStatus.SLUMPED
                             and self._leaning_in(now, distance_cm if has_dist else None))
            return False
        if frame.status not in LOST:
            return self.active

        if self._leaning_in(now, distance_cm if has_dist else None):
            if self.active:
                self._cancel()              # it was the face coming at the camera, not the desk
            self.track.clear()              # a slump afterwards needs the camera to see the head go down again
            self.close_up = True
            return False
        self.close_up = False

        if not self.active:
            if not self.head_went_down(now):
                return False
            if has_dist and distance_cm >= th.no_person_cm:
                return False
            self.since, self.ref_dist, self.moving_since = now, distance_cm if has_dist else None, None
            return True

        # sensor: nobody there any more, or the user moved away from the desk
        if has_dist and (distance_cm >= th.no_person_cm
                         or (self.ref_dist is not None and distance_cm - self.ref_dist > th.leave_cm)):
            self._cancel()
            return False
        # camera: someone lying on the desk barely moves; rummaging / walking away does
        if frame.motion is not None and frame.motion > th.still_motion:
            if self.moving_since is None:
                self.moving_since = now
            elif now - self.moving_since >= th.move_cancel_s:
                self._cancel()
                return False
        else:
            self.moving_since = None
        return True


class NodCounter:
    def __init__(self, th: Thresholds) -> None:
        self.th = th
        self.hist: deque[tuple[float, float]] = deque()    # (t, nose_rel) for the user's usual level
        self.nods: deque[float] = deque()                  # times of finished nods
        self.dip_start: float | None = None
        self.held = False                                  # dipped too long: wait until back up

    def count(self, now: float) -> int:
        while self.nods and now - self.nods[0] > self.th.nod_window_s:
            self.nods.popleft()
        return len(self.nods)

    def update(self, now: float, frame: FrameResult) -> int:
        th = self.th
        if frame.status not in UPRIGHT or frame.nose_rel is None:
            if self.dip_start is not None and now - self.dip_start > th.nod_max_s:
                self.dip_start, self.held = None, True
            return self.count(now)

        self.hist.append((now, frame.nose_rel))
        while self.hist and now - self.hist[0][0] > th.nod_baseline_s:
            self.hist.popleft()
        if len(self.hist) < 6:              # not enough history for the usual level yet
            return self.count(now)
        rise = frame.nose_rel - median(v for _, v in self.hist)

        if rise <= th.nod_amp / 2:          # head back up
            if self.dip_start is not None and now - self.dip_start <= th.nod_max_s:
                self.nods.append(now)
            self.dip_start, self.held = None, False
        elif self.dip_start is None and not self.held and rise >= th.nod_amp:
            self.dip_start = now
        elif self.dip_start is not None and now - self.dip_start > th.nod_max_s:
            self.dip_start, self.held = None, True     # leaning forward, not a nod
        return self.count(now)
