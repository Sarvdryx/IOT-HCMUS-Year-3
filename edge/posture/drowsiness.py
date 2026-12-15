# Phát hiện gục mặt xuống bàn khi camera mất mặt người dùng và đếm số lần gật gù buồn ngủ.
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


# Nhận biết gục xuống bàn hoặc chồm sát camera khi không còn thấy người.
class HiddenSlump:
    # Khởi tạo lịch sử vị trí mũi và mức khoảng cách lúc ngồi.
    def __init__(self, th: Thresholds) -> None:
        self.th = th
        self.track: deque[tuple[float, float]] = deque()
        self.since: float | None = None
        self.ref_dist: float | None = None
        self.moving_since: float | None = None
        self.seated: deque[tuple[float, float]] = deque()
        self.last_tracked: float | None = None
        self.close_up = False

    # Đang trong một đợt gục mặt không.
    @property
    def active(self) -> bool:
        return self.since is not None

    # Kết thúc đợt gục mặt hiện tại.
    def _cancel(self) -> None:
        self.since = self.ref_dist = self.moving_since = None
        self.track.clear()

    # Đầu có cúi xuống ngay trước khi camera mất người không.
    def head_went_down(self, now: float) -> bool:
        th = self.th
        recent = [v for t, v in self.track if now - t <= th.head_down_lookback_s]
        if not recent:
            return False
        return recent[-1] >= th.head_down_nose_rel or recent[-1] - min(recent) >= th.head_drop

    # Khoảng cách trung vị lúc người dùng ngồi thẳng.
    def seated_level(self) -> float | None:
        return median(d for _, d in self.seated) if self.seated else None

    # Thiết bị có thể đặt gần ngay cả khi người dùng đang ngồi bình thường.
    def _at_close_seated_distance(self, distance_cm: float | None) -> bool:
        th = self.th
        if distance_cm is None or distance_cm >= th.close_lost_cm:
            return False
        seated = self.seated_level()
        return seated is not None and seated < th.close_lost_cm and seated - distance_cm < th.approach_cm

    # Người dùng có đang chồm sát camera không.
    def _leaning_in(self, now: float, distance_cm: float | None) -> bool:
        th = self.th
        if distance_cm is None:
            return False
        recent = self.last_tracked is not None and now - self.last_tracked <= th.head_down_lookback_s
        if not (self.close_up or self.active or recent):
            return False
        if distance_cm < th.close_lost_cm:
            return True
        seated = self.seated_level()
        return seated is not None and seated - distance_cm >= th.approach_cm

    # Cập nhật theo khung hình mới, trả về có đang gục mặt hoặc chồm sát không.
    def update(self, now: float, frame: FrameResult, distance_cm: float | None) -> bool:
        th = self.th
        if distance_cm is not None and distance_cm <= 0:
            distance_cm = None

        if frame.status in TRACKED and frame.nose_rel is not None:
            self.last_tracked = now
            if frame.status in UPRIGHT:
                if self.active:
                    self._cancel()
                if distance_cm is not None:
                    self.seated.append((now, distance_cm))
            while self.seated and now - self.seated[0][0] > th.seated_window_s:
                self.seated.popleft()
            self.track.append((now, frame.nose_rel))
            while self.track and now - self.track[0][0] > th.head_down_lookback_s:
                self.track.popleft()
            self.close_up = (frame.status == PostureStatus.SLUMPED
                             and not self._at_close_seated_distance(distance_cm)
                             and self._leaning_in(now, distance_cm))
            return False
        if frame.status not in LOST:
            return self.active

        # Tiếng vọng vốn đã gần khi còn thấy người không chứng minh người vẫn ở đó.
        if self._at_close_seated_distance(distance_cm):
            self._cancel()
            self.close_up = False
            return False

        if self._leaning_in(now, distance_cm):
            if self.active:
                self._cancel()
            self.track.clear()
            self.close_up = True
            return False
        self.close_up = False

        if not self.active:
            if not self.head_went_down(now):
                return False
            if distance_cm is not None and distance_cm >= th.no_person_cm:
                return False
            self.since, self.ref_dist, self.moving_since = now, distance_cm, None
            return True

        if distance_cm is not None and (distance_cm >= th.no_person_cm
                                        or (self.ref_dist is not None and distance_cm - self.ref_dist > th.leave_cm)):
            self._cancel()
            return False
        if frame.motion is not None and frame.motion > th.still_motion:
            if self.moving_since is None:
                self.moving_since = now
            elif now - self.moving_since >= th.move_cancel_s:
                self._cancel()
                return False
        else:
            self.moving_since = None
        return True


# Đếm số lần gật đầu nhanh trong một phút.
class NodCounter:
    # Khởi tạo danh sách lần gật và mức mũi thường ngày.
    def __init__(self, th: Thresholds) -> None:
        self.th = th
        self.hist: deque[tuple[float, float]] = deque()
        self.nods: deque[float] = deque()
        self.dip_start: float | None = None
        self.held = False

    # Số lần gật trong cửa sổ thời gian.
    def count(self, now: float) -> int:
        while self.nods and now - self.nods[0] > self.th.nod_window_s:
            self.nods.popleft()
        return len(self.nods)

    # Cập nhật theo vị trí mũi mới và trả về số lần gật trong cửa sổ.
    def update(self, now: float, frame: FrameResult) -> int:
        th = self.th
        if frame.status not in UPRIGHT or frame.nose_rel is None:
            if self.dip_start is not None and now - self.dip_start > th.nod_max_s:
                self.dip_start, self.held = None, True
            return self.count(now)

        self.hist.append((now, frame.nose_rel))
        while self.hist and now - self.hist[0][0] > th.nod_baseline_s:
            self.hist.popleft()
        if len(self.hist) < 6:
            return self.count(now)
        rise = frame.nose_rel - median(v for _, v in self.hist)

        if rise <= th.nod_amp / 2:
            if self.dip_start is not None and now - self.dip_start <= th.nod_max_s:
                self.nods.append(now)
            self.dip_start, self.held = None, False
        elif self.dip_start is None and not self.held and rise >= th.nod_amp:
            self.dip_start = now
        elif self.dip_start is not None and now - self.dip_start > th.nod_max_s:
            self.dip_start, self.held = None, True
        return self.count(now)
