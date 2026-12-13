# Trích đặc trưng tư thế bằng MediaPipe Pose và phân loại ngồi đúng, ngồi sai, gục.
from __future__ import annotations

import math
import time
import urllib.request
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path

import cv2
import numpy as np

from .config import LOW_LIGHT as _LOW, POSTURE as _POS, USER_DEFAULTS as _USER

EDGE_DIR = Path(__file__).resolve().parents[1]
MODEL_DIR = EDGE_DIR / "models"
MODEL_URLS = {
    "lite": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "full": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_full/float16/latest/pose_landmarker_full.task",
}

NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER = 0, 7, 8, 11, 12
KEY_POINTS = (NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER)
UPPER_BODY = (NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER, 13, 14, 15, 16)
MOTION_SIZE = (80, 60)
MOTION_PIXEL_DIFF = 15
MIN_SCALE_FRAC = float(_POS["min_scale_frac"])
LOW_LIGHT = float(_LOW["brightness"])
LOW_LIGHT_TARGET = float(_LOW["target"])
LOW_LIGHT_BLUR = int(_LOW["blur"])
HYST_NECK_DEG = float(_POS["hyst_neck_deg"])
HYST_NOSE = float(_POS["hyst_nose"])
SKELETON = [(0, 7), (0, 8), (7, 11), (8, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]


# Các trạng thái tư thế.
class PostureStatus(str, Enum):
    GOOD = "good"
    BAD = "bad"
    SLUMPED = "slumped"
    NO_PERSON = "no_person"
    UNKNOWN = "unknown"


# Ngưỡng phân loại tư thế và mốc hiệu chỉnh riêng, mặc định lấy từ config/monitoring.toml.
@dataclass
class PostureParams:
    neck_max_deg: float = _USER["neck_max_deg"]
    neck_delta_deg: float = _USER["neck_delta_deg"]
    nose_rel_max: float = _USER["nose_rel_max"]
    nose_delta: float = _USER["nose_delta"]
    min_confidence: float = float(_POS["min_confidence"])
    slump_nose_rel: float = float(_POS["slump_nose_rel"])
    use_neck: bool = True
    use_nose: bool = True
    baseline_neck_deg: float | None = None
    baseline_nose_rel: float | None = None

    # Đã hiệu chỉnh tư thế chuẩn chưa.
    @property
    def calibrated(self) -> bool:
        return self.baseline_neck_deg is not None or self.baseline_nose_rel is not None

    # Ngưỡng góc cổ đang áp dụng.
    def neck_limit(self) -> float:
        if self.baseline_neck_deg is None:
            return self.neck_max_deg
        return self.baseline_neck_deg + self.neck_delta_deg

    # Ngưỡng vị trí mũi đang áp dụng.
    def nose_limit(self) -> float:
        if self.baseline_nose_rel is None:
            return self.nose_rel_max
        return self.baseline_nose_rel + self.nose_delta


# Kết quả phân tích một khung hình.
@dataclass
class FrameResult:
    status: PostureStatus
    neck_angle_deg: float | None
    shoulder_tilt_deg: float | None
    nose_rel: float | None
    shoulder_width: float | None
    brightness: float
    confidence: float
    side: str | None
    ear_in_frame: bool = False
    vis: dict[str, float] = field(default_factory=dict)
    landmarks: list[tuple[float, float, float]] | None = None
    inference_ms: float = 0.0
    motion: float | None = None
    side_view: bool = False
    enhanced: bool = False

    # Dữ liệu phẳng để ghi CSV.
    def row(self) -> dict:
        d = asdict(self)
        d.pop("landmarks")
        vis = d.pop("vis")
        d["status"] = self.status.value
        for k in ("nose", "l_ear", "r_ear", "l_shoulder", "r_shoulder"):
            d[f"vis_{k}"] = vis.get(k)
        return d


# Tải file model MediaPipe về edge/models nếu chưa có.
def ensure_model(variant: str = "lite") -> Path:
    path = MODEL_DIR / f"pose_landmarker_{variant}.task"
    if not path.exists():
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {path.name} ...")
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URLS[variant], tmp)
        tmp.replace(path)
    return path


# Góc giữa đoạn vai tới tai và phương thẳng đứng, đơn vị độ.
def neck_angle(ear: tuple[float, float], shoulder: tuple[float, float]) -> float:
    dx = ear[0] - shoulder[0]
    dy = shoulder[1] - ear[1]
    return math.degrees(math.atan2(abs(dx), dy))


# Góc nghiêng của đường nối hai vai so với phương ngang.
def shoulder_tilt(ls: tuple[float, float], rs: tuple[float, float]) -> float:
    return math.degrees(math.atan2(abs(ls[1] - rs[1]), abs(ls[0] - rs[0]) + 1e-6))


# Phân loại tư thế từ đặc trưng, có trễ ngưỡng để không nhấp nháy.
def classify(r: FrameResult, p: PostureParams, prev: PostureStatus | None = None) -> PostureStatus:
    if r.shoulder_width is None:
        return PostureStatus.NO_PERSON
    if r.confidence < p.min_confidence or r.nose_rel is None:
        return PostureStatus.UNKNOWN
    if r.nose_rel > p.slump_nose_rel:
        return PostureStatus.SLUMPED
    was_bad = prev in (PostureStatus.BAD, PostureStatus.SLUMPED)
    neck_limit = p.neck_limit() - (HYST_NECK_DEG if was_bad else 0.0)
    nose_limit = p.nose_limit() - (HYST_NOSE if was_bad else 0.0)
    neck_bad = (p.use_neck and r.ear_in_frame and r.neck_angle_deg is not None
                and r.neck_angle_deg > neck_limit)
    nose_bad = p.use_nose and r.nose_rel > nose_limit
    return PostureStatus.BAD if (neck_bad or nose_bad) else PostureStatus.GOOD


_gamma_luts: dict[int, np.ndarray] = {}


# Khử nhiễu và tăng sáng ảnh tối trước khi đưa vào model.
def brighten(bgr: np.ndarray, mean_gray: float) -> np.ndarray:
    g = math.log(LOW_LIGHT_TARGET) / math.log(max(mean_gray, 1.0) / 255.0)
    key = int(round(min(max(g, 0.25), 1.0) * 50))
    lut = _gamma_luts.get(key)
    if lut is None:
        lut = _gamma_luts[key] = np.array([((i / 255.0) ** (key / 50)) * 255 for i in range(256)], np.uint8)
    return cv2.LUT(cv2.GaussianBlur(bgr, (LOW_LIGHT_BLUR, LOW_LIGHT_BLUR), 0), lut)


# Chạy MediaPipe trên từng khung hình và trả về FrameResult.
class PoseEstimator:
    # Nạp model và khởi tạo trạng thái.
    def __init__(self, params: PostureParams | None = None, variant: str = "lite"):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        self._mp = mp
        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(ensure_model(variant))),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self.params = params or PostureParams()
        self._last_ts = -1
        self._prev_small: np.ndarray | None = None
        self._prev_status: PostureStatus | None = None
        self._roi: tuple[float, float, float, float] | None = None

    # Tỷ lệ điểm ảnh thay đổi quanh vùng người dùng.
    def _motion(self, gray: np.ndarray) -> float | None:
        small = cv2.resize(gray, MOTION_SIZE, interpolation=cv2.INTER_AREA)
        prev, self._prev_small = self._prev_small, small
        if prev is None:
            return None
        moved = cv2.absdiff(small, prev) > MOTION_PIXEL_DIFF
        if self._roi is not None:
            w, h = MOTION_SIZE
            x0, y0, x1, y1 = self._roi
            moved = moved[int(y0 * h):max(int(y1 * h), int(y0 * h) + 1),
                          int(x0 * w):max(int(x1 * w), int(x0 * w) + 1)]
        return float(moved.mean()) if moved.size else None

    # Lưu khung bao quanh người dùng để đo chuyển động.
    def _remember_roi(self, lm) -> None:
        pts = [(lm[i].x, lm[i].y) for i in UPPER_BODY if lm[i].visibility > 0.5]
        if len(pts) < 3:
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        self._roi = (max(0.0, min(xs) - 0.25 * bw), max(0.0, min(ys) - 0.25 * bh),
                     min(1.0, max(xs) + 0.25 * bw), min(1.0, max(ys) + 0.75 * bh))

    # Giải phóng model.
    def close(self) -> None:
        self._landmarker.close()

    # Dùng được với câu lệnh with.
    def __enter__(self) -> PoseEstimator:
        return self

    # Đóng model khi ra khỏi with.
    def __exit__(self, *_exc) -> None:
        self.close()

    # Phân tích một khung hình BGR.
    def process(self, bgr: np.ndarray, timestamp_ms: int) -> FrameResult:
        t0 = time.perf_counter()
        h, w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        brightness = float(gray.mean())
        motion = self._motion(gray)

        timestamp_ms = max(int(timestamp_ms), self._last_ts + 1)
        self._last_ts = timestamp_ms
        enhanced = brightness < LOW_LIGHT
        rgb = cv2.cvtColor(brighten(bgr, brightness) if enhanced else bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, timestamp_ms)
        ms = (time.perf_counter() - t0) * 1000

        if not result.pose_landmarks:
            self._prev_status = PostureStatus.NO_PERSON
            return FrameResult(PostureStatus.NO_PERSON, None, None, None, None,
                               brightness, 0.0, None, inference_ms=ms, motion=motion, enhanced=enhanced)

        lm = result.pose_landmarks[0]

        # Đổi tọa độ chuẩn hóa sang điểm ảnh.
        def px(i: int) -> tuple[float, float]:
            return lm[i].x * w, lm[i].y * h

        # Điểm có nằm trong ảnh không.
        def inside(i: int, margin: float = 0.01) -> bool:
            return margin <= lm[i].x <= 1 - margin and margin <= lm[i].y <= 1 - margin

        # Độ tin cậy của một điểm mốc.
        def v(i: int) -> float:
            return float(lm[i].visibility) if inside(i) else 0.0

        left = v(L_EAR) + v(L_SHOULDER)
        right = v(R_EAR) + v(R_SHOULDER)
        side, ear, sh = ("L", L_EAR, L_SHOULDER) if left >= right else ("R", R_EAR, R_SHOULDER)
        confidence = float(np.mean([v(NOSE), v(L_SHOULDER), v(R_SHOULDER)]))

        ls, rs = px(L_SHOULDER), px(R_SHOULDER)
        sw_px = math.dist(ls, rs) + 1e-6
        scale = max(sw_px, MIN_SCALE_FRAC * h)
        mid_y = (ls[1] + rs[1]) / 2
        r = FrameResult(
            status=PostureStatus.UNKNOWN,
            neck_angle_deg=neck_angle(px(ear), px(sh)),
            shoulder_tilt_deg=shoulder_tilt(ls, rs),
            nose_rel=(px(NOSE)[1] - mid_y) / scale,
            shoulder_width=sw_px / w,
            brightness=brightness,
            confidence=confidence,
            side=side,
            ear_in_frame=v(ear) > 0.5,
            vis={"nose": v(NOSE), "l_ear": v(L_EAR), "r_ear": v(R_EAR),
                 "l_shoulder": v(L_SHOULDER), "r_shoulder": v(R_SHOULDER)},
            landmarks=[(p.x, p.y, p.visibility) for p in lm],
            inference_ms=ms,
            motion=motion,
            side_view=scale > sw_px,
            enhanced=enhanced,
        )
        r.status = classify(r, self.params, self._prev_status)
        self._prev_status = r.status
        if r.status in (PostureStatus.GOOD, PostureStatus.BAD):
            self._remember_roi(lm)
        return r


# Vẽ khung xương nửa thân trên lên ảnh.
def draw_skeleton(img: np.ndarray, r: FrameResult, color=(233, 165, 14)) -> None:
    if not r.landmarks:
        return
    h, w = img.shape[:2]
    pts = [(int(x * w), int(y * h), vis) for x, y, vis in r.landmarks]
    for a, b in SKELETON:
        if pts[a][2] > 0.3 and pts[b][2] > 0.3:
            cv2.line(img, pts[a][:2], pts[b][:2], color, 2, cv2.LINE_AA)
    for i in KEY_POINTS:
        x, y, vis = pts[i]
        cv2.circle(img, (x, y), 4, color if vis > 0.5 else (128, 128, 128), -1, cv2.LINE_AA)
