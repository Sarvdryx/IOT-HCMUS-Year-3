# Bộ quyết định cảnh báo: từ kết quả AI và khoảng cách, chọn màu LED, còi và cảnh báo mới.
from __future__ import annotations

from dataclasses import dataclass, field

from .config import ALERTS, DROWSY, HIDDEN_SLUMP, USER_DEFAULTS
from .drowsiness import HiddenSlump, NodCounter
from .features import FrameResult, PostureStatus


# Ngưỡng cảnh báo lấy từ config/monitoring.toml, người dùng ghi đè một phần trên trang Cài đặt.
@dataclass
class Thresholds:
    bad_hold_s: float = USER_DEFAULTS["bad_hold_s"]
    too_close_cm: float = USER_DEFAULTS["too_close_cm"]
    buzzer_after_s: float = USER_DEFAULTS["buzzer_after_s"]
    slump_sos_s: float = USER_DEFAULTS["slump_sos_s"]
    dark_brightness: float = USER_DEFAULTS["dark_brightness"]
    poor_env_hold_s: float = float(ALERTS["poor_env_hold_s"])
    slump_hold_s: float = float(ALERTS["slump_hold_s"])
    no_person_cm: float = float(ALERTS["no_person_cm"])
    gap_tolerance_s: float = float(ALERTS["gap_tolerance_s"])
    dark_presence_s: float = float(ALERTS["dark_presence_s"])
    head_down_nose_rel: float = float(HIDDEN_SLUMP["head_down_nose_rel"])
    head_drop: float = float(HIDDEN_SLUMP["head_drop"])
    head_down_lookback_s: float = float(HIDDEN_SLUMP["head_down_lookback_s"])
    still_motion: float = float(HIDDEN_SLUMP["still_motion"])
    move_cancel_s: float = float(HIDDEN_SLUMP["move_cancel_s"])
    leave_cm: float = float(HIDDEN_SLUMP["leave_cm"])
    close_lost_cm: float = float(HIDDEN_SLUMP["close_lost_cm"])
    approach_cm: float = float(HIDDEN_SLUMP["approach_cm"])
    seated_window_s: float = float(HIDDEN_SLUMP["seated_window_s"])
    nod_amp: float = float(DROWSY["nod_amp"])
    nod_max_s: float = float(DROWSY["nod_max_s"])
    nod_window_s: float = float(DROWSY["nod_window_s"])
    nod_count: int = int(DROWSY["nod_count"])
    nod_baseline_s: float = float(DROWSY["nod_baseline_s"])


# Kết quả quyết định cho một khung hình: LED, còi, cảnh báo, SOS.
@dataclass
class Decision:
    led: str
    buzzer: str
    new_alerts: list[str] = field(default_factory=list)
    active: list[str] = field(default_factory=list)
    sos: bool = False
    hidden_slump: bool = False
    nods: int = 0
    close_up: bool = False


# Ghi nhớ một điều kiện đã đúng liên tục từ lúc nào, bỏ qua các lần gián đoạn ngắn.
class _Timer:
    # Khởi tạo bộ đếm với độ trễ cho phép.
    def __init__(self, release_s: float = 0.0) -> None:
        self.release_s = release_s
        self.since: float | None = None
        self.last_true: float | None = None

    # Cập nhật điều kiện và trả về số giây đã đúng liên tục.
    def update(self, active: bool, now: float) -> float:
        if active:
            if self.since is None:
                self.since = now
            self.last_true = now
            return now - self.since
        if self.since is not None and now - self.last_true <= self.release_s:
            return self.last_true - self.since
        self.since = self.last_true = None
        return 0.0


# Máy trạng thái cảnh báo của một thiết bị.
class AlertEngine:
    # Khởi tạo bộ đếm giờ và bộ phát hiện buồn ngủ.
    def __init__(self, th: Thresholds | None = None, buzzer_enabled: bool = True) -> None:
        self.th = th or Thresholds()
        self.buzzer_enabled = buzzer_enabled
        g = self.th.gap_tolerance_s
        self.bad, self.close, self.poor = _Timer(g), _Timer(g), _Timer(g)
        self.slump, self.red = _Timer(g), _Timer(g)
        self.last_seen: float | None = None
        self.active: set[str] = set()
        self._sos_sent = False
        self.hidden = HiddenSlump(self.th)
        self.nodding = NodCounter(self.th)

    # Xử lý một khung hình và trả về quyết định LED, còi, cảnh báo.
    def update(self, now: float, frame: FrameResult,
               distance_cm: float | None = None) -> Decision:
        th = self.th
        has_dist = distance_cm is not None and distance_cm > 0
        camera_sees = frame.status != PostureStatus.NO_PERSON
        dark_now = frame.brightness < th.dark_brightness
        seen = camera_sees or (dark_now and has_dist and distance_cm < th.no_person_cm)
        if seen:
            self.last_seen = now
        still_there = (not has_dist and dark_now and self.last_seen is not None
                       and now - self.last_seen <= th.dark_presence_s)
        hidden = self.hidden.update(now, frame, distance_cm)
        close_up = self.hidden.close_up
        nods = self.nodding.update(now, frame)
        present = seen or still_there or hidden or close_up

        bad_for = self.bad.update(present and frame.status == PostureStatus.BAD, now)
        close_for = self.close.update(close_up or (camera_sees and not hidden and has_dist
                                                   and distance_cm < th.too_close_cm), now)
        poor_for = self.poor.update(present and dark_now and not hidden and not close_up, now)
        slumped_frame = frame.status == PostureStatus.SLUMPED and not close_up
        slump_for = self.slump.update(slumped_frame or hidden, now)

        conditions = {
            "bad_posture": bad_for >= th.bad_hold_s,
            "too_close": (camera_sees or close_up) and close_for >= th.bad_hold_s,
            "poor_environment": poor_for >= th.poor_env_hold_s,
            "slumped": slump_for >= th.slump_hold_s,
            "drowsy": present and nods >= th.nod_count,
        }
        new_alerts = [k for k, on in conditions.items() if on and k not in self.active]
        self.active = {k for k, on in conditions.items() if on}

        red = any(conditions[k] for k in ("bad_posture", "too_close", "slumped"))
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
        return Decision(led, buzzer, new_alerts, sorted(self.active), sos,
                        hidden_slump=hidden and frame.status != PostureStatus.SLUMPED, nods=nods,
                        close_up=close_up)
