"""Pose features for posture monitoring - Smart Posture Monitor, Nhom 06.

One PoseEstimator per camera/video: BGR frame -> FrameResult (features + status).
Model: MediaPipe Pose Landmarker (lite by default, 33 landmarks), pre-trained by
Google. The team does not retrain it; thresholds are chosen on recorded sessions
(see scripts/extract_features.py and scripts/analyze.py).

Same logic as report/code/edge_inference.py (branch docs), plus:
  * calibration: compare the neck angle with the user's own baseline (+15 deg)
  * extra features for analysis: nose vs shoulders, shoulder width, visibilities
"""

from __future__ import annotations

import math
import time
import urllib.request
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path

import cv2
import numpy as np

EDGE_DIR = Path(__file__).resolve().parents[1]
MODEL_DIR = EDGE_DIR / "models"
MODEL_URLS = {
    "lite": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "full": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_full/float16/latest/pose_landmarker_full.task",
}

# MediaPipe landmark indices used by the features
NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER = 0, 7, 8, 11, 12
KEY_POINTS = (NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER)
UPPER_BODY = (NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER, 13, 14, 15, 16)   # + elbows, wrists
MOTION_SIZE = (80, 60)        # motion is measured on a tiny gray copy: cheap and ignores JPEG noise
MOTION_PIXEL_DIFF = 15        # gray levels; a pixel that changed more than this counts as "moved"
# Side view / far away: the two shoulders almost overlap and the shoulder width stops being a
# usable scale (nose_rel would explode and a slight lean would read as "slumped"). The scale is
# then at least this share of the image height.
MIN_SCALE_FRAC = 0.15
# Dark frames: denoise, then brighten with a gamma curve before the model. In the dark the
# OV2640 raises its gain and the picture gets grainy; gamma alone amplified that grain and made
# MediaPipe lose the user even sooner (scripts/bench_model.py), the blur first keeps it usable.
# Only the model's input changes; `brightness` (dark-room alert) is measured on the raw frame.
LOW_LIGHT = 45.0              # mean gray level below which the frame is enhanced
LOW_LIGHT_TARGET = 0.35       # target mean after the gamma curve, 0..1
LOW_LIGHT_BLUR = 7            # Gaussian kernel (px) applied before the gamma curve
# Hysteresis: once BAD, the posture is GOOD again only this far below the limit, so a value
# sitting on the limit does not flicker between the two on every frame.
HYST_NECK_DEG = 2.0
HYST_NOSE = 0.02
# Skeleton lines drawn on the preview (upper body only)
SKELETON = [(0, 7), (0, 8), (7, 11), (8, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]


class PostureStatus(str, Enum):
    GOOD = "good"
    BAD = "bad"              # forward head / hunched back
    SLUMPED = "slumped"      # head lower than shoulders (possible collapse)
    NO_PERSON = "no_person"
    UNKNOWN = "unknown"      # person found but key points not reliable


@dataclass
class PostureParams:
    """Classification thresholds. Neck-angle defaults = report table tab:nguong.

    Two signals for "bad posture" (forward head / hunched back):
      * neck angle (ear -> shoulder vs vertical), only when an ear is inside the image
      * nose_rel: how far the nose has dropped towards the shoulder line, in shoulder
        widths. Works even when the top of the head is cut off by a low camera.
    After calibration both are compared with the user's own baseline.
    """
    neck_max_deg: float = 30.0          # absolute limit when not calibrated
    neck_delta_deg: float = 15.0        # limit above the calibrated baseline
    nose_rel_max: float = -0.18         # absolute limit when not calibrated (chosen on p01 sessions)
    nose_delta: float = 0.15            # limit above the calibrated baseline
    min_confidence: float = 0.5
    slump_nose_rel: float = 0.35        # nose this far BELOW the shoulder line -> slumped
    use_neck: bool = True
    use_nose: bool = True
    baseline_neck_deg: float | None = None   # set by calibration
    baseline_nose_rel: float | None = None   # set by calibration

    @property
    def calibrated(self) -> bool:
        return self.baseline_neck_deg is not None or self.baseline_nose_rel is not None

    def neck_limit(self) -> float:
        if self.baseline_neck_deg is None:
            return self.neck_max_deg
        return self.baseline_neck_deg + self.neck_delta_deg

    def nose_limit(self) -> float:
        if self.baseline_nose_rel is None:
            return self.nose_rel_max
        return self.baseline_nose_rel + self.nose_delta


@dataclass
class FrameResult:
    status: PostureStatus
    neck_angle_deg: float | None
    shoulder_tilt_deg: float | None
    nose_rel: float | None              # (nose_y - shoulder_mid_y) / shoulder_width; > 0: nose below shoulders
    shoulder_width: float | None        # shoulder distance / image width (bigger = closer)
    brightness: float                   # mean gray level, 0..255
    confidence: float                   # mean visibility of the key points used, 0..1
    side: str | None                    # "L" / "R": ear-shoulder pair used for the neck angle
    ear_in_frame: bool = False          # neck angle is only trusted when the ear is inside the image
    vis: dict[str, float] = field(default_factory=dict)   # visibility per key point
    landmarks: list[tuple[float, float, float]] | None = None  # normalized x, y, visibility
    inference_ms: float = 0.0
    motion: float | None = None         # share of pixels that changed since the previous frame,
                                        # around where the user was last seen (0..1)
    side_view: bool = False             # shoulders overlap (camera at the side): scale floored
    enhanced: bool = False              # frame was brightened for the model (dark room)

    def row(self) -> dict:
        """Flat dict for CSV (no landmarks)."""
        d = asdict(self)
        d.pop("landmarks")
        vis = d.pop("vis")
        d["status"] = self.status.value
        for k in ("nose", "l_ear", "r_ear", "l_shoulder", "r_shoulder"):
            d[f"vis_{k}"] = vis.get(k)
        return d


def ensure_model(variant: str = "lite") -> Path:
    """Download the .task model once into edge/models/."""
    path = MODEL_DIR / f"pose_landmarker_{variant}.task"
    if not path.exists():
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {path.name} ...")
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URLS[variant], tmp)
        tmp.replace(path)
    return path


def neck_angle(ear: tuple[float, float], shoulder: tuple[float, float]) -> float:
    """Angle between the shoulder->ear segment and the vertical, in degrees.

    0 deg = ear right above the shoulder; grows as the head moves forward/down.
    Above 90 deg means the ear is below the shoulder.
    """
    dx = ear[0] - shoulder[0]
    dy = shoulder[1] - ear[1]            # > 0 when the ear is above the shoulder
    return math.degrees(math.atan2(abs(dx), dy))


def shoulder_tilt(ls: tuple[float, float], rs: tuple[float, float]) -> float:
    """Angle of the shoulder line against the horizontal, in degrees (0..90)."""
    return math.degrees(math.atan2(abs(ls[1] - rs[1]), abs(ls[0] - rs[0]) + 1e-6))


def classify(r: FrameResult, p: PostureParams, prev: PostureStatus | None = None) -> PostureStatus:
    """prev = status of the previous frame: after BAD the limits are lowered a little (hysteresis)."""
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


def brighten(bgr: np.ndarray, mean_gray: float) -> np.ndarray:
    """Denoise + gamma curve that lifts the mean gray level to LOW_LIGHT_TARGET (dark frames only)."""
    g = math.log(LOW_LIGHT_TARGET) / math.log(max(mean_gray, 1.0) / 255.0)
    key = int(round(min(max(g, 0.25), 1.0) * 50))          # 0.02 steps -> at most ~40 LUTs
    lut = _gamma_luts.get(key)
    if lut is None:
        lut = _gamma_luts[key] = np.array([((i / 255.0) ** (key / 50)) * 255 for i in range(256)], np.uint8)
    return cv2.LUT(cv2.GaussianBlur(bgr, (LOW_LIGHT_BLUR, LOW_LIGHT_BLUR), 0), lut)


class PoseEstimator:
    def __init__(self, params: PostureParams | None = None, variant: str = "lite"):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        self._mp = mp
        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(ensure_model(variant))),
            running_mode=vision.RunningMode.VIDEO,   # tracking between frames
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
        self._roi: tuple[float, float, float, float] | None = None   # last user box, normalized

    def _motion(self, gray: np.ndarray) -> float | None:
        """Share of changed pixels inside the last known user box (whole image before that).

        Kept when the camera loses the user, so it still covers someone lying on the desk.
        """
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

    def _remember_roi(self, lm) -> None:
        pts = [(lm[i].x, lm[i].y) for i in UPPER_BODY if lm[i].visibility > 0.5]
        if len(pts) < 3:
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        # wider than the points, and lower: a head going down ends up on the desk below them
        self._roi = (max(0.0, min(xs) - 0.25 * bw), max(0.0, min(ys) - 0.25 * bh),
                     min(1.0, max(xs) + 0.25 * bw), min(1.0, max(ys) + 0.75 * bh))

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> PoseEstimator:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def process(self, bgr: np.ndarray, timestamp_ms: int) -> FrameResult:
        t0 = time.perf_counter()
        h, w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        brightness = float(gray.mean())
        motion = self._motion(gray)

        # VIDEO mode requires strictly increasing timestamps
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

        def px(i: int) -> tuple[float, float]:   # pixels keep the real aspect ratio
            return lm[i].x * w, lm[i].y * h

        def inside(i: int, margin: float = 0.01) -> bool:
            return margin <= lm[i].x <= 1 - margin and margin <= lm[i].y <= 1 - margin

        def v(i: int) -> float:
            # MediaPipe also "guesses" points outside the image with high visibility:
            # a point that is not inside the frame counts as not seen.
            return float(lm[i].visibility) if inside(i) else 0.0

        # Use the side (left/right) that the camera sees better
        left = v(L_EAR) + v(L_SHOULDER)
        right = v(R_EAR) + v(R_SHOULDER)
        side, ear, sh = ("L", L_EAR, L_SHOULDER) if left >= right else ("R", R_EAR, R_SHOULDER)
        # confidence: nose + both shoulders (the ear is optional, see ear_in_frame)
        confidence = float(np.mean([v(NOSE), v(L_SHOULDER), v(R_SHOULDER)]))

        ls, rs = px(L_SHOULDER), px(R_SHOULDER)
        sw_px = math.dist(ls, rs) + 1e-6
        scale = max(sw_px, MIN_SCALE_FRAC * h)          # see MIN_SCALE_FRAC (side view)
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


def draw_skeleton(img: np.ndarray, r: FrameResult, color=(233, 165, 14)) -> None:
    """Draw upper-body skeleton (color BGR, default Cyber Blue #0EA5E9)."""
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
