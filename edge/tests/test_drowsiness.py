"""Slumped with the face hidden (level 1) and nodding off (level 2). No camera, no MediaPipe.

    cd edge
    python -m pytest tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine  # noqa: E402
from posture.features import FrameResult, PoseEstimator, PostureStatus  # noqa: E402

FPS = 2.0


def fr(status: str, nose_rel: float | None = -0.5, motion: float | None = 0.0) -> FrameResult:
    seen = status not in ("no_person", "unknown")
    return FrameResult(PostureStatus(status), 10.0 if seen else None, 0.0, nose_rel if seen else None,
                       0.3 if seen else None, 120.0, 0.9 if seen else 0.0, "L",
                       ear_in_frame=seen, motion=motion)


class Sim:
    """Feeds frames at 2 fps and remembers what the engine decided."""

    def __init__(self, engine: AlertEngine | None = None) -> None:
        self.e = engine or AlertEngine()
        self.t = 0.0
        self.alerts: list[str] = []
        self.sos = 0
        self.d = None

    def feed(self, seconds: float, status: str, nose_rel: float | None = -0.5,
             distance: float | None = None, motion: float | None = 0.0):
        for _ in range(int(seconds * FPS)):
            self.t += 1 / FPS
            self.d = self.e.update(self.t, fr(status, nose_rel, motion), distance)
            self.alerts += self.d.new_alerts
            self.sos += self.d.sos
        return self.d

    def head_goes_down(self, distance: float | None = None) -> None:
        for v in (-0.35, -0.1, 0.15):        # 1.5 s: the nose sinks towards the desk
            self.feed(0.5, "bad", v, distance)


# ---------------------------------------------------------------- level 1: face hidden on the desk
def test_head_on_desk_with_sensor_gives_red_then_sos():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    d = s.feed(12, "no_person", distance=45)            # face hidden, sensor sees the back
    assert d.led == "red" and "slumped" in s.alerts and d.hidden_slump
    d = s.feed(20, "no_person", distance=46)
    assert s.sos == 1 and d.buzzer == "continuous"
    assert "poor_environment" not in s.alerts and "too_close" not in s.alerts


def test_head_on_desk_without_sensor_still_detected():
    s = Sim()
    s.feed(5, "good")
    s.head_goes_down()
    d = s.feed(12, "unknown")                           # MediaPipe unsure, no HC-SR04
    assert d.led == "red" and "slumped" in s.alerts


def test_leaving_the_seat_is_not_a_slump_even_if_the_sensor_sees_the_chair():
    s = Sim()
    s.feed(5, "good", distance=60)
    d = s.feed(40, "no_person", distance=70)            # head never went down; echo off the chair
    assert d.led == "off" and "slumped" not in s.alerts and s.sos == 0


def test_head_down_then_sensor_says_gone():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    d = s.feed(40, "no_person", distance=220)           # bent over, then walked away
    assert "slumped" not in s.alerts and d.led == "off"


def test_leaning_back_far_cancels():
    s = Sim()
    s.feed(5, "good", distance=50)
    s.head_goes_down(distance=50)
    s.feed(3, "no_person", distance=52)
    d = s.feed(20, "no_person", distance=90)            # 40 cm further away: not on the desk
    assert "slumped" not in s.alerts and not d.hidden_slump


def test_picking_something_up_keeps_moving_and_is_not_a_slump():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    s.feed(8, "no_person", distance=50, motion=0.2)    # rummaging in a bag under the desk
    s.feed(5, "no_person", distance=50, motion=0.0)    # the episode already ended: stays ended
    d = s.feed(3, "good", distance=60)
    assert "slumped" not in s.alerts and d.led == "green"


def test_stirring_briefly_does_not_end_the_episode():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    s.feed(6, "no_person", distance=45)
    s.feed(1.5, "no_person", distance=45, motion=0.2)  # shifts the arm once
    d = s.feed(6, "no_person", distance=45)
    assert d.led == "red" and "slumped" in s.alerts


def test_sitting_up_again_ends_it():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    s.feed(12, "no_person", distance=45)
    d = s.feed(3, "good", distance=60)
    assert d.led == "green" and not d.hidden_slump and "slumped" not in d.active


def test_short_dropout_while_upright_is_nothing():
    s = Sim()
    s.feed(5, "good", distance=60)
    d = s.feed(15, "unknown", distance=60)              # camera unsure, head never went down
    assert not d.hidden_slump and "slumped" not in s.alerts


# ---------------------------------------------------------------- too close to the camera
def lean_in(s: Sim) -> None:
    for v, dist in ((-0.35, 50), (-0.1, 38), (0.15, 30)):   # nose seems to sink, face comes closer
        s.feed(0.5, "bad", v, dist)


def test_face_at_the_camera_is_too_close_not_a_slump():
    s = Sim()
    s.feed(10, "good", distance=60)
    lean_in(s)
    d = s.feed(12, "no_person", distance=22)            # only the face fills the frame
    assert d.close_up and not d.hidden_slump
    assert "slumped" not in s.alerts and "too_close" in s.alerts and d.led == "red"
    d = s.feed(25, "no_person", distance=22)
    assert s.sos == 0 and d.buzzer != "continuous"
    d = s.feed(3, "good", distance=60)                  # sat back
    assert not d.close_up and d.led == "green"


def test_big_approach_counts_even_above_the_absolute_limit():
    s = Sim()
    s.feed(10, "good", distance=80)
    s.head_goes_down(distance=70)
    d = s.feed(12, "unknown", distance=55)              # 25 cm closer than when seated
    assert d.close_up and "slumped" not in s.alerts and "too_close" in s.alerts


def test_low_nose_close_to_the_lens_is_not_slumped():
    s = Sim()
    s.feed(10, "good", distance=60)
    d = s.feed(12, "slumped", 0.5, distance=25)         # camera still tracks, nose "below" shoulders
    assert d.close_up and "slumped" not in s.alerts and "too_close" in s.alerts


def test_slump_still_detected_when_the_sensor_sees_the_back():
    s = Sim()
    s.feed(10, "good", distance=60)
    s.head_goes_down(distance=58)
    d = s.feed(12, "no_person", distance=48)            # 12 cm closer: bending over, not leaning in
    assert d.hidden_slump and not d.close_up and "slumped" in s.alerts


def test_leaning_in_then_face_on_the_desk_needs_the_head_to_go_down_again():
    s = Sim()
    s.feed(10, "good", distance=60)
    lean_in(s)
    s.feed(5, "no_person", distance=22)
    d = s.feed(12, "no_person", distance=55)            # sensor back to normal, camera still blind
    assert not d.hidden_slump and "slumped" not in s.alerts


def test_close_echo_without_a_tracked_user_is_nothing():
    s = Sim()
    d = s.feed(20, "no_person", distance=20)            # nobody was ever seen
    assert not d.close_up and d.led == "off" and s.alerts == []


# ---------------------------------------------------------------- level 2: nodding off
def nod(s: Sim, depth: float = 0.35, seconds: float = 1.0) -> None:
    s.feed(seconds, "bad" if depth > 0.3 else "good", -0.5 + depth)


def test_three_nods_in_a_minute_give_yellow():
    s = Sim()
    s.feed(10, "good")
    for _ in range(3):
        nod(s)
        d = s.feed(12, "good")
    assert "drowsy" in s.alerts and d.led == "yellow" and d.nods == 3


def test_two_glances_down_are_not_drowsy():
    s = Sim()
    s.feed(10, "good")
    for _ in range(2):
        nod(s)
        d = s.feed(20, "good")
    assert "drowsy" not in s.alerts and d.led == "green"


def test_long_lean_is_bad_posture_not_a_nod():
    s = Sim()
    s.feed(10, "good")
    for _ in range(3):
        s.feed(6, "bad", -0.1)                          # 6 s down each time: posture, not a nod
        s.feed(10, "good")
    assert s.e.nodding.count(s.t) == 0 and "drowsy" not in s.alerts


def test_small_dips_are_ignored():
    s = Sim()
    s.feed(10, "good")
    for _ in range(5):
        nod(s, depth=0.15)                              # reading the keyboard
        s.feed(5, "good")
    assert "drowsy" not in s.alerts


def test_drowsy_goes_away_after_a_quiet_minute():
    s = Sim()
    s.feed(10, "good")
    for _ in range(3):
        nod(s)
        s.feed(12, "good")
    d = s.feed(65, "good")
    assert "drowsy" not in d.active and d.led == "green"


# ---------------------------------------------------------------- motion measure
def test_motion_inside_last_user_box():
    est = PoseEstimator.__new__(PoseEstimator)          # no MediaPipe model needed for _motion
    est._prev_small, est._roi = None, None
    still = np.full((480, 640), 100, np.uint8)
    assert est._motion(still) is None                   # first frame: nothing to compare
    assert est._motion(still) == 0.0
    moved = still.copy()
    moved[:, :320] = 200                                # left half changes
    assert abs(est._motion(moved) - 0.5) < 0.02
    est._roi = (0.5, 0.0, 1.0, 1.0)                     # user sits on the right half
    assert est._motion(moved) == 0.0
