# Kiểm thử phát hiện gục mặt, chồm sát camera và gật gù buồn ngủ.
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.features import FrameResult, PoseEstimator, PostureStatus  # noqa: E402

FPS = 2.0


# Tạo FrameResult mẫu.
def fr(status: str, nose_rel: float | None = -0.5, motion: float | None = 0.0) -> FrameResult:
    seen = status not in ("no_person", "unknown")
    return FrameResult(PostureStatus(status), 10.0 if seen else None, 0.0, nose_rel if seen else None,
                       0.3 if seen else None, 120.0, 0.9 if seen else 0.0, "L",
                       ear_in_frame=seen, motion=motion)


# Mô phỏng chuỗi khung hình 2 fps và ghi lại quyết định.
class Sim:
    # Khởi tạo engine và thời gian.
    def __init__(self, engine: AlertEngine | None = None) -> None:
        self.e = engine or AlertEngine()
        self.t = 0.0
        self.alerts: list[str] = []
        self.sos = 0
        self.d = None

    # Đưa khung hình vào engine trong số giây cho trước.
    def feed(self, seconds: float, status: str, nose_rel: float | None = -0.5,
             distance: float | None = None, motion: float | None = 0.0):
        for _ in range(int(seconds * FPS)):
            self.t += 1 / FPS
            self.d = self.e.update(self.t, fr(status, nose_rel, motion), distance)
            self.alerts += self.d.new_alerts
            self.sos += self.d.sos
        return self.d

    # Mô phỏng đầu cúi dần xuống.
    def head_goes_down(self, distance: float | None = None) -> None:
        for v in (-0.35, -0.1, 0.15):
            self.feed(0.5, "bad", v, distance)


# Gục mặt có cảm biến thì đèn đỏ rồi SOS.
def test_head_on_desk_with_sensor_gives_red_then_sos():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    d = s.feed(12, "no_person", distance=45)
    assert d.led == "red" and "slumped" in s.alerts and d.hidden_slump
    d = s.feed(20, "no_person", distance=46)
    assert s.sos == 1 and d.buzzer == "continuous"
    assert "poor_environment" not in s.alerts and "too_close" not in s.alerts


# Gục mặt không có cảm biến vẫn phát hiện.
def test_head_on_desk_without_sensor_still_detected():
    s = Sim()
    s.feed(5, "good")
    s.head_goes_down()
    d = s.feed(12, "unknown")
    assert d.led == "red" and "slumped" in s.alerts


# Rời ghế không tính là gục.
def test_leaving_the_seat_is_not_a_slump_even_if_the_sensor_sees_the_chair():
    s = Sim()
    s.feed(5, "good", distance=60)
    d = s.feed(40, "no_person", distance=70)
    assert d.led == "off" and "slumped" not in s.alerts and s.sos == 0


# Cúi đầu rồi cảm biến báo đi mất.
def test_head_down_then_sensor_says_gone():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    d = s.feed(40, "no_person", distance=220)
    assert "slumped" not in s.alerts and d.led == "off"


# Ngả ra sau xa thì hủy.
def test_leaning_back_far_cancels():
    s = Sim()
    s.feed(5, "good", distance=50)
    s.head_goes_down(distance=50)
    s.feed(3, "no_person", distance=52)
    d = s.feed(20, "no_person", distance=90)
    assert "slumped" not in s.alerts and not d.hidden_slump


# Cúi nhặt đồ có chuyển động không tính là gục.
def test_picking_something_up_keeps_moving_and_is_not_a_slump():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    s.feed(8, "no_person", distance=50, motion=0.2)
    s.feed(5, "no_person", distance=50, motion=0.0)
    d = s.feed(3, "good", distance=60)
    assert "slumped" not in s.alerts and d.led == "green"


# Cựa quậy ngắn không kết thúc đợt gục.
def test_stirring_briefly_does_not_end_the_episode():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    s.feed(6, "no_person", distance=45)
    s.feed(1.5, "no_person", distance=45, motion=0.2)
    d = s.feed(6, "no_person", distance=45)
    assert d.led == "red" and "slumped" in s.alerts


# Ngồi dậy thì kết thúc đợt gục.
def test_sitting_up_again_ends_it():
    s = Sim()
    s.feed(5, "good", distance=60)
    s.head_goes_down(distance=55)
    s.feed(12, "no_person", distance=45)
    d = s.feed(3, "good", distance=60)
    assert d.led == "green" and not d.hidden_slump and "slumped" not in d.active


# Mất hình ngắn khi ngồi thẳng không sao.
def test_short_dropout_while_upright_is_nothing():
    s = Sim()
    s.feed(5, "good", distance=60)
    d = s.feed(15, "unknown", distance=60)
    assert not d.hidden_slump and "slumped" not in s.alerts


# Mô phỏng chồm sát camera.
def lean_in(s: Sim) -> None:
    for v, dist in ((-0.35, 50), (-0.1, 38), (0.15, 30)):
        s.feed(0.5, "bad", v, dist)


# Mặt sát camera là quá gần, không phải gục.
def test_face_at_the_camera_is_too_close_not_a_slump():
    s = Sim()
    s.feed(10, "good", distance=60)
    lean_in(s)
    d = s.feed(12, "no_person", distance=22)
    assert d.close_up and not d.hidden_slump
    assert "slumped" not in s.alerts and "too_close" in s.alerts and d.led == "red"
    d = s.feed(25, "no_person", distance=22)
    assert s.sos == 0 and d.buzzer != "continuous"
    d = s.feed(3, "good", distance=60)
    assert not d.close_up and d.led == "green"


# Tiến lại gần nhiều vẫn tính dù trên ngưỡng tuyệt đối.
def test_big_approach_counts_even_above_the_absolute_limit():
    s = Sim()
    s.feed(10, "good", distance=80)
    s.head_goes_down(distance=70)
    d = s.feed(12, "unknown", distance=55)
    assert d.close_up and "slumped" not in s.alerts and "too_close" in s.alerts


# Mũi thấp khi sát ống kính không tính là gục.
def test_low_nose_close_to_the_lens_is_not_slumped():
    s = Sim()
    s.feed(10, "good", distance=60)
    d = s.feed(12, "slumped", 0.5, distance=25)
    assert d.close_up and "slumped" not in s.alerts and "too_close" in s.alerts


# Khoảng cách gần quen thuộc vẫn cho phép nhận diện gục khi thấy rõ người.
def test_visible_slump_at_normal_close_seated_distance():
    s = Sim(AlertEngine(Thresholds(too_close_cm=20, slump_hold_s=5, slump_sos_s=10)))
    s.feed(5, "good", distance=25)

    d = s.feed(6, "slumped", 0.17, distance=24)
    assert not d.close_up and d.active == ["slumped"] and s.sos == 0
    d = s.feed(5, "slumped", 0.17, distance=24)
    assert d.buzzer == "continuous" and s.sos == 1


# Cảm biến thấy lưng vẫn phát hiện gục.
def test_slump_still_detected_when_the_sensor_sees_the_back():
    s = Sim()
    s.feed(10, "good", distance=60)
    s.head_goes_down(distance=58)
    d = s.feed(12, "no_person", distance=48)
    assert d.hidden_slump and not d.close_up and "slumped" in s.alerts


# Chồm rồi gục cần đầu cúi xuống lại.
def test_leaning_in_then_face_on_the_desk_needs_the_head_to_go_down_again():
    s = Sim()
    s.feed(10, "good", distance=60)
    lean_in(s)
    s.feed(5, "no_person", distance=22)
    d = s.feed(12, "no_person", distance=55)
    assert not d.hidden_slump and "slumped" not in s.alerts


# Tiếng vọng gần mà chưa thấy người thì bỏ qua.
def test_close_echo_without_a_tracked_user_is_nothing():
    s = Sim()
    d = s.feed(20, "no_person", distance=20)
    assert not d.close_up and d.led == "off" and s.alerts == []


# Tiếng vọng gần như lúc ngồi không giữ cảnh báo khi người rời khung hình.
def test_leaving_with_a_persistent_close_echo_turns_led_off():
    s = Sim()
    d = s.feed(5, "good", distance=25)
    assert d.led == "red" and "too_close" in d.active
    s.head_goes_down(distance=25)

    d = s.feed(0.5, "no_person", distance=26)
    assert d.led == "off" and not d.close_up and not d.hidden_slump
    assert "too_close" not in d.active
    d = s.feed(35, "no_person", distance=26)
    assert d.led == "off" and not d.close_up and not d.hidden_slump
    assert s.alerts.count("too_close") == 1 and "slumped" not in s.alerts and s.sos == 0


# Mô phỏng một lần gật đầu.
def nod(s: Sim, depth: float = 0.35, seconds: float = 1.0) -> None:
    s.feed(seconds, "bad" if depth > 0.3 else "good", -0.5 + depth)


# Ba lần gật trong một phút thì đèn vàng.
def test_three_nods_in_a_minute_give_yellow():
    s = Sim()
    s.feed(10, "good")
    for _ in range(3):
        nod(s)
        d = s.feed(12, "good")
    assert "drowsy" in s.alerts and d.led == "yellow" and d.nods == 3


# Hai lần liếc xuống không tính buồn ngủ.
def test_two_glances_down_are_not_drowsy():
    s = Sim()
    s.feed(10, "good")
    for _ in range(2):
        nod(s)
        d = s.feed(20, "good")
    assert "drowsy" not in s.alerts and d.led == "green"


# Cúi lâu là ngồi sai, không phải gật.
def test_long_lean_is_bad_posture_not_a_nod():
    s = Sim()
    s.feed(10, "good")
    for _ in range(3):
        s.feed(6, "bad", -0.1)
        s.feed(10, "good")
    assert s.e.nodding.count(s.t) == 0 and "drowsy" not in s.alerts


# Cúi nhẹ bị bỏ qua.
def test_small_dips_are_ignored():
    s = Sim()
    s.feed(10, "good")
    for _ in range(5):
        nod(s, depth=0.15)
        s.feed(5, "good")
    assert "drowsy" not in s.alerts


# Hết buồn ngủ sau một phút yên.
def test_drowsy_goes_away_after_a_quiet_minute():
    s = Sim()
    s.feed(10, "good")
    for _ in range(3):
        nod(s)
        s.feed(12, "good")
    d = s.feed(65, "good")
    assert "drowsy" not in d.active and d.led == "green"


# Đo chuyển động trong khung người dùng cuối.
def test_motion_inside_last_user_box():
    est = PoseEstimator.__new__(PoseEstimator)
    est._prev_small, est._roi = None, None
    still = np.full((480, 640), 100, np.uint8)
    assert est._motion(still) is None
    assert est._motion(still) == 0.0
    moved = still.copy()
    moved[:, :320] = 200
    assert abs(est._motion(moved) - 0.5) < 0.02
    est._roi = (0.5, 0.0, 1.0, 1.0)
    assert est._motion(moved) == 0.0
