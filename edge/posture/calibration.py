# Hiệu chỉnh tư thế chuẩn: người dùng ngồi thẳng 5 giây, lấy trung vị góc cổ và vị trí mũi làm mốc riêng.
from __future__ import annotations

import numpy as np

from posture.features import FrameResult, PostureParams, PostureStatus

CALIB_S = 5.0
MIN_SAMPLES = 5


# Một phiên hiệu chỉnh đang chạy, gom mẫu cho tới khi hết giờ.
class Calibration:
    # Bắt đầu phiên kéo dài CALIB_S giây từ thời điểm now.
    def __init__(self, now: float, request_id: int = 0):
        self.until = now + CALIB_S
        self.request_id = request_id
        self.neck: list[float] = []
        self.nose: list[float] = []

    # Số giây còn lại của phiên.
    def left(self, now: float) -> float:
        return self.until - now

    # Thêm mẫu từ một khung hình có người.
    def add(self, r: FrameResult) -> None:
        if r.status in (PostureStatus.GOOD, PostureStatus.BAD):
            self.nose.append(r.nose_rel)
            if r.ear_in_frame and r.neck_angle_deg is not None:
                self.neck.append(r.neck_angle_deg)

    # Phiên đã hết thời gian chưa.
    def done(self, now: float) -> bool:
        return now >= self.until

    # Ghi mốc vào params nếu đủ mẫu, trả về kết quả để gửi backend.
    def finish(self, params: PostureParams) -> dict:
        ok = len(self.nose) >= MIN_SAMPLES
        if ok:
            params.baseline_nose_rel = float(np.median(self.nose))
            params.baseline_neck_deg = float(np.median(self.neck)) if len(self.neck) >= MIN_SAMPLES else None
        return {"id": self.request_id, "ok": ok,
                "neck_deg": params.baseline_neck_deg if ok else None,
                "nose_rel": params.baseline_nose_rel if ok else None}
