"""Unit tests for posture classification and AlertEngine (no camera, no MediaPipe).

    cd edge
    python -m pytest tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.features import FrameResult, PostureParams, PostureStatus, classify  # noqa: E402


def frame(status: str, brightness: float = 120.0) -> FrameResult:
    present = status != "no_person"
    return FrameResult(PostureStatus(status), 10.0 if present else None, 0.0, -0.5 if present else None,
                       0.3 if present else None, brightness, 0.9 if present else 0.0, "L", ear_in_frame=present)


def run(engine: AlertEngine, status: str, seconds: float, start: float, fps: float = 2.0, **kw):
    """Feed `seconds` of frames, return (last decision, all new alerts, end time)."""
    alerts, d, t = [], None, start
    for i in range(int(seconds * fps) + 1):
        t = start + i / fps
        d = engine.update(t, frame(status, **kw))
        alerts += d.new_alerts
    return d, alerts, t


# ---------------------------------------------------------------- classify
def test_classify_uses_baseline_when_calibrated():
    p = PostureParams(neck_max_deg=30, neck_delta_deg=15)
    r = FrameResult(PostureStatus.UNKNOWN, 25.0, 0.0, -0.5, 0.3, 120, 0.9, "L", ear_in_frame=True)
    assert classify(r, p) == PostureStatus.GOOD            # 25 < 30 absolute
    p.baseline_neck_deg = 5.0
    assert classify(r, p) == PostureStatus.BAD             # 25 > 5 + 15
    p.baseline_neck_deg = 12.0
    assert classify(r, p) == PostureStatus.GOOD            # 25 < 12 + 15


def test_classify_low_confidence_and_slump():
    p = PostureParams()
    low = FrameResult(PostureStatus.UNKNOWN, 50.0, 0.0, -0.5, 0.3, 120, 0.3, "L")
    assert classify(low, p) == PostureStatus.UNKNOWN
    slump = FrameResult(PostureStatus.UNKNOWN, 80.0, 0.0, 0.5, 0.3, 120, 0.9, "L")
    assert classify(slump, p) == PostureStatus.SLUMPED
    none = FrameResult(PostureStatus.NO_PERSON, None, None, None, None, 120, 0.0, None)
    assert classify(none, p) == PostureStatus.NO_PERSON


def test_neck_ignored_when_ear_out_of_frame_but_nose_drop_counts():
    p = PostureParams()
    r = FrameResult(PostureStatus.UNKNOWN, 60.0, 0.0, -0.4, 0.3, 120, 0.9, "L", ear_in_frame=False)
    assert classify(r, p) == PostureStatus.GOOD            # 60 deg from a guessed ear: ignored
    r.ear_in_frame = True
    assert classify(r, p) == PostureStatus.BAD
    r.ear_in_frame, r.nose_rel = False, -0.05                # nose dropped to the shoulder line
    assert classify(r, p) == PostureStatus.BAD
    p.baseline_nose_rel = -0.15                              # this user's straight posture is lower
    assert classify(r, p) == PostureStatus.GOOD            # -0.05 < -0.15 + 0.15


# ---------------------------------------------------------------- engine
def test_bad_posture_needs_10_seconds():
    e = AlertEngine()
    d, alerts, _ = run(e, "bad", 9.5, 0)
    assert d.led == "green" and alerts == []
    d, alerts, _ = run(e, "bad", 1.0, 10.0)
    assert d.led == "red" and alerts == ["bad_posture"]


def test_short_bad_posture_is_ignored():
    e = AlertEngine()
    t = 0.0
    for _ in range(5):                 # 6 s bad, 1 s good, repeated: never 10 s in a row
        _, alerts, t = run(e, "bad", 6, t)
        assert alerts == []
        _, _, t = run(e, "good", 2.5, t + 0.5)    # break longer than gap_tolerance_s
        t += 0.5


def test_unsure_frames_do_not_restart_the_count():
    e = AlertEngine()
    alerts, t = [], 0.0
    for i in range(30):                # 15 s: bad, with 1 unknown frame in every 3
        t = i / 2
        alerts += e.update(t, frame("unknown" if i % 3 == 2 else "bad")).new_alerts
    assert "bad_posture" in alerts


def test_alert_reported_once_then_buzzer_after_15s():
    e = AlertEngine()
    d, alerts, t = run(e, "bad", 24, 0)
    assert alerts == ["bad_posture"] and d.buzzer == "off"   # red since 10 s, 14 s ago
    d, alerts, t = run(e, "bad", 2, t + 0.5)
    assert alerts == [] and d.buzzer == "beep"
    d, _, _ = run(e, "good", 2.5, t + 0.5)
    assert d.led == "green" and d.buzzer == "off"


def test_slump_sos_once_and_continuous_buzzer():
    e = AlertEngine()
    sos_count, d, t = 0, None, 0.0
    for i in range(80):                # 40 s slumped at 2 fps
        t = i / 2
        d = e.update(t, frame("slumped"))
        sos_count += d.sos
    assert sos_count == 1 and d.buzzer == "continuous" and d.led == "red"


def test_buzzer_can_be_disabled():
    e = AlertEngine(buzzer_enabled=False)
    d, _, _ = run(e, "slumped", 40, 0)
    assert d.buzzer == "off" and d.led == "red"


def test_dark_room_gives_yellow_after_10s():
    e = AlertEngine()
    d, _, t = run(e, "good", 9, 0, brightness=20)
    assert d.led == "green"
    d, alerts, _ = run(e, "good", 2, t + 0.5, brightness=20)
    assert d.led == "yellow" and alerts == ["poor_environment"]


def test_no_person_turns_led_off_and_long_break_resets_sitting():
    e = AlertEngine()
    _, _, t = run(e, "good", 60, 0)
    d, _, t = run(e, "no_person", 30, t + 0.5)
    assert d.led == "off"
    d, _, t = run(e, "good", 1, t + 0.5)
    assert d.sitting_s > 60                     # 30 s away < 2 min: same session
    _, _, t = run(e, "no_person", 130, t + 0.5)
    d, _, _ = run(e, "good", 1, t + 0.5)
    assert d.sitting_s < 5                      # > 2 min away: new session


def test_demo_mode_long_sitting_in_30_seconds():
    e = AlertEngine(speed=90)
    d, alerts, _ = run(e, "good", 29, 0)
    assert "long_sitting" not in alerts
    d, alerts, _ = run(e, "good", 2, 29.5)
    assert alerts == ["long_sitting"] and d.led == "red"


def test_dark_room_without_distance_sensor_gives_yellow_not_off():
    e = AlertEngine()
    _, _, t = run(e, "good", 5, 0)                       # someone sitting, normal light
    d, alerts, t = run(e, "no_person", 11, t + 0.5, brightness=10)   # lights off: AI loses the person
    assert d.led == "yellow" and "poor_environment" in alerts


def test_person_leaving_in_normal_light_turns_led_off():
    e = AlertEngine()
    _, _, t = run(e, "good", 5, 0)
    d, _, _ = run(e, "no_person", 3, t + 0.5)               # bright, nobody: really gone
    assert d.led == "off"


# ---------------------------------------------------------------- HC-SR04 distance
def run_dist(engine: AlertEngine, status: str, seconds: float, start: float, distance: float,
             brightness: float = 120.0, fps: float = 2.0):
    alerts, d, t = [], None, start
    for i in range(int(seconds * fps) + 1):
        t = start + i / fps
        d = engine.update(t, frame(status, brightness=brightness), distance)
        alerts += d.new_alerts
    return d, alerts, t


def test_sensor_echo_alone_does_not_invent_a_person():
    e = AlertEngine()                                     # nobody in front, sensor sees the desk at 20 cm
    d, alerts, _ = run_dist(e, "no_person", 40, 0, distance=20)
    assert d.led == "off" and d.buzzer == "off" and alerts == []


def test_too_close_needs_the_camera_to_see_the_user():
    e = AlertEngine()
    d, alerts, _ = run_dist(e, "good", 11, 0, distance=30)
    assert "too_close" in alerts and d.led == "red"
    d, _, _ = run_dist(e, "good", 3, 12, distance=70)    # moved back: no longer too close
    assert d.led == "green"


def test_dark_room_with_sensor_keeps_the_user_present():
    e = AlertEngine()
    _, _, t = run_dist(e, "good", 3, 0, distance=60)
    d, alerts, _ = run_dist(e, "no_person", 11, t + 0.5, distance=60, brightness=10)
    assert d.led == "yellow" and "poor_environment" in alerts and "too_close" not in alerts
