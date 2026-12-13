# Kiểm thử bộ quyết định cảnh báo.
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.features import FrameResult, PostureParams, PostureStatus, classify  # noqa: E402


# Tạo FrameResult mẫu.
def frame(status: str, brightness: float = 120.0) -> FrameResult:
    present = status != "no_person"
    return FrameResult(PostureStatus(status), 10.0 if present else None, 0.0, -0.5 if present else None,
                       0.3 if present else None, brightness, 0.9 if present else 0.0, "L", ear_in_frame=present)


# Chạy engine trong số giây cho trước, trả về quyết định cuối và các cảnh báo.
def run(engine: AlertEngine, status: str, seconds: float, start: float, fps: float = 2.0, **kw):
    alerts, d, t = [], None, start
    for i in range(int(seconds * fps) + 1):
        t = start + i / fps
        d = engine.update(t, frame(status, **kw))
        alerts += d.new_alerts
    return d, alerts, t


# Đã hiệu chỉnh thì dùng mốc riêng.
def test_classify_uses_baseline_when_calibrated():
    p = PostureParams(neck_max_deg=30, neck_delta_deg=15)
    r = FrameResult(PostureStatus.UNKNOWN, 25.0, 0.0, -0.5, 0.3, 120, 0.9, "L", ear_in_frame=True)
    assert classify(r, p) == PostureStatus.GOOD
    p.baseline_neck_deg = 5.0
    assert classify(r, p) == PostureStatus.BAD
    p.baseline_neck_deg = 12.0
    assert classify(r, p) == PostureStatus.GOOD


# Độ tin cậy thấp và gục được phân loại đúng.
def test_classify_low_confidence_and_slump():
    p = PostureParams()
    low = FrameResult(PostureStatus.UNKNOWN, 50.0, 0.0, -0.5, 0.3, 120, 0.3, "L")
    assert classify(low, p) == PostureStatus.UNKNOWN
    slump = FrameResult(PostureStatus.UNKNOWN, 80.0, 0.0, 0.5, 0.3, 120, 0.9, "L")
    assert classify(slump, p) == PostureStatus.SLUMPED
    none = FrameResult(PostureStatus.NO_PERSON, None, None, None, None, 120, 0.0, None)
    assert classify(none, p) == PostureStatus.NO_PERSON


# Mất tai thì bỏ góc cổ nhưng vẫn xét mũi.
def test_neck_ignored_when_ear_out_of_frame_but_nose_drop_counts():
    p = PostureParams()
    r = FrameResult(PostureStatus.UNKNOWN, 60.0, 0.0, -0.4, 0.3, 120, 0.9, "L", ear_in_frame=False)
    assert classify(r, p) == PostureStatus.GOOD
    r.ear_in_frame = True
    assert classify(r, p) == PostureStatus.BAD
    r.ear_in_frame, r.nose_rel = False, -0.05
    assert classify(r, p) == PostureStatus.BAD
    p.baseline_nose_rel = -0.15
    assert classify(r, p) == PostureStatus.GOOD


# Ngồi sai phải đủ 3 giây mới cảnh báo.
def test_bad_posture_needs_3_seconds():
    e = AlertEngine()
    d, alerts, _ = run(e, "bad", 2.5, 0)
    assert d.led == "green" and alerts == []
    d, alerts, _ = run(e, "bad", 1.0, 3.0)
    assert d.led == "red" and alerts == ["bad_posture"]


# Ngồi sai ngắn không cảnh báo.
def test_short_bad_posture_is_ignored():
    e = AlertEngine()
    t = 0.0
    for _ in range(5):
        _, alerts, t = run(e, "bad", 2, t)
        assert alerts == []
        _, _, t = run(e, "good", 2.5, t + 0.5)
        t += 0.5


# Khung không chắc chắn không làm đếm lại.
def test_unsure_frames_do_not_restart_the_count():
    e = AlertEngine()
    alerts, t = [], 0.0
    for i in range(30):
        t = i / 2
        alerts += e.update(t, frame("unknown" if i % 3 == 2 else "bad")).new_alerts
    assert "bad_posture" in alerts


# Cảnh báo báo một lần, còi kêu sau 15 giây.
def test_alert_reported_once_then_buzzer_after_15s():
    e = AlertEngine()
    d, alerts, t = run(e, "bad", 17, 0)
    assert alerts == ["bad_posture"] and d.buzzer == "off"
    d, alerts, t = run(e, "bad", 2, t + 0.5)
    assert alerts == [] and d.buzzer == "beep"
    d, _, _ = run(e, "good", 2.5, t + 0.5)
    assert d.led == "green" and d.buzzer == "off"


# Gục lâu gửi SOS một lần và còi kêu liên tục.
def test_slump_sos_once_and_continuous_buzzer():
    e = AlertEngine()
    sos_count, d, t = 0, None, 0.0
    for i in range(80):
        t = i / 2
        d = e.update(t, frame("slumped"))
        sos_count += d.sos
    assert sos_count == 1 and d.buzzer == "continuous" and d.led == "red"


# Tắt được còi.
def test_buzzer_can_be_disabled():
    e = AlertEngine(buzzer_enabled=False)
    d, _, _ = run(e, "slumped", 40, 0)
    assert d.buzzer == "off" and d.led == "red"


# Phòng tối bật đèn vàng sau 10 giây.
def test_dark_room_gives_yellow_after_10s():
    e = AlertEngine()
    d, _, t = run(e, "good", 9, 0, brightness=20)
    assert d.led == "green"
    d, alerts, _ = run(e, "good", 2, t + 0.5, brightness=20)
    assert d.led == "yellow" and alerts == ["poor_environment"]


# Không có người thì tắt đèn, có người lại thì bật lại.
def test_no_person_turns_led_off():
    e = AlertEngine()
    _, _, t = run(e, "good", 60, 0)
    d, _, t = run(e, "no_person", 30, t + 0.5)
    assert d.led == "off"
    d, _, _ = run(e, "good", 1, t + 0.5)
    assert d.led == "green"


# Edge không theo dõi thời gian ngồi, ngồi đúng lâu vẫn đèn xanh và không có cảnh báo.
def test_sitting_long_with_good_posture_never_alerts():
    e = AlertEngine()
    d, alerts, _ = run(e, "good", 3 * 3600, 0, fps=0.5)
    assert alerts == [] and d.led == "green"


# Phòng tối không có cảm biến vẫn đèn vàng.
def test_dark_room_without_distance_sensor_gives_yellow_not_off():
    e = AlertEngine()
    _, _, t = run(e, "good", 5, 0)
    d, alerts, t = run(e, "no_person", 11, t + 0.5, brightness=10)
    assert d.led == "yellow" and "poor_environment" in alerts


# Người rời đi khi đủ sáng thì tắt đèn.
def test_person_leaving_in_normal_light_turns_led_off():
    e = AlertEngine()
    _, _, t = run(e, "good", 5, 0)
    d, _, _ = run(e, "no_person", 3, t + 0.5)
    assert d.led == "off"


# Chạy engine với khoảng cách cho trước.
def run_dist(engine: AlertEngine, status: str, seconds: float, start: float, distance: float,
             brightness: float = 120.0, fps: float = 2.0):
    alerts, d, t = [], None, start
    for i in range(int(seconds * fps) + 1):
        t = start + i / fps
        d = engine.update(t, frame(status, brightness=brightness), distance)
        alerts += d.new_alerts
    return d, alerts, t


# Chỉ có tiếng vọng cảm biến không tính là có người.
def test_sensor_echo_alone_does_not_invent_a_person():
    e = AlertEngine()
    d, alerts, _ = run_dist(e, "no_person", 40, 0, distance=20)
    assert d.led == "off" and d.buzzer == "off" and alerts == []


# Ngồi quá gần cần camera thấy người.
def test_too_close_needs_the_camera_to_see_the_user():
    e = AlertEngine()
    d, alerts, _ = run_dist(e, "good", 11, 0, distance=30)
    assert "too_close" in alerts and d.led == "red"
    d, _, _ = run_dist(e, "good", 3, 12, distance=70)
    assert d.led == "green"


# Phòng tối có cảm biến vẫn giữ người dùng.
def test_dark_room_with_sensor_keeps_the_user_present():
    e = AlertEngine()
    _, _, t = run_dist(e, "good", 3, 0, distance=60)
    d, alerts, _ = run_dist(e, "no_person", 11, t + 0.5, distance=60, brightness=10)
    assert d.led == "yellow" and "poor_environment" in alerts and "too_close" not in alerts


# Phòng đủ sáng mà camera chưa nhìn rõ thì không báo môi trường kém.
def test_unsure_frames_in_bright_room_are_not_poor_environment():
    e = AlertEngine()
    d, alerts, _ = run(e, "unknown", 15, 0)
    assert "poor_environment" not in alerts and d.led == "green"
