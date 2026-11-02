"""Edge-tier pose inference (draft) - Smart Posture Monitor, Nhom 06.

One PoseEstimator per device: JPEG bytes -> FrameResult (features + status).
Runs on the edge server (laptop in the LAN demo, VPS in production), CPU only.
Model: MediaPipe Pose Landmarker "lite" (33 landmarks), pre-trained by Google;
the team does not retrain it, only tunes thresholds on its own sample photos.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from enum import Enum

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

MODEL_PATH = "models/pose_landmarker_lite.task"

# MediaPipe landmark indices used by the features
NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER = 0, 7, 8, 11, 12


class PostureStatus(str, Enum):
    GOOD = "good"
    BAD = "bad"              # forward head / hunched back
    SLUMPED = "slumped"      # head lower than shoulders (possible collapse)
    NO_PERSON = "no_person"
    UNKNOWN = "unknown"      # person found but landmarks not reliable


@dataclass
class FrameResult:
    status: PostureStatus
    neck_angle_deg: float | None
    shoulder_tilt_deg: float | None
    brightness: float                    # mean gray level, 0..255
    confidence: float                    # mean visibility of key points, 0..1
    landmarks: list[tuple[float, float]] | None   # normalized (x, y) for the web
    inference_ms: float


def neck_angle(ear: tuple[float, float], shoulder: tuple[float, float]) -> float:
    """Angle between the shoulder->ear segment and the vertical, in degrees."""
    dx = ear[0] - shoulder[0]
    dy = shoulder[1] - ear[1]            # > 0 when the ear is above the shoulder
    return math.degrees(math.atan2(abs(dx), dy))


def shoulder_tilt(ls: tuple[float, float], rs: tuple[float, float]) -> float:
    """Angle of the shoulder line against the horizontal, in degrees."""
    return math.degrees(math.atan2(abs(ls[1] - rs[1]), abs(ls[0] - rs[0]) + 1e-6))


class PoseEstimator:
    def __init__(self, neck_max_deg: float = 30.0, min_confidence: float = 0.5):
        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=vision.RunningMode.VIDEO,   # uses tracking between frames
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self.neck_max_deg = neck_max_deg
        self.min_confidence = min_confidence
        self._last_ts = 0

    def close(self) -> None:
        self._landmarker.close()

    def process(self, jpeg: bytes, timestamp_ms: int) -> FrameResult:
        t0 = time.perf_counter()
        bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("invalid JPEG frame")
        h, w = bgr.shape[:2]
        brightness = float(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).mean())

        # VIDEO mode requires strictly increasing timestamps
        timestamp_ms = max(timestamp_ms, self._last_ts + 1)
        self._last_ts = timestamp_ms
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        result = self._landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp_ms)

        def elapsed() -> float:
            return (time.perf_counter() - t0) * 1000

        if not result.pose_landmarks:
            return FrameResult(PostureStatus.NO_PERSON, None, None,
                               brightness, 0.0, None, elapsed())

        lm = result.pose_landmarks[0]

        def px(i: int) -> tuple[float, float]:   # pixels keep the real aspect ratio
            return lm[i].x * w, lm[i].y * h

        # Use the side (left/right) that the camera sees better
        left = lm[L_EAR].visibility + lm[L_SHOULDER].visibility
        right = lm[R_EAR].visibility + lm[R_SHOULDER].visibility
        ear, shoulder = (L_EAR, L_SHOULDER) if left >= right else (R_EAR, R_SHOULDER)
        confidence = float(np.mean(
            [lm[i].visibility for i in (NOSE, ear, L_SHOULDER, R_SHOULDER)]))

        neck = neck_angle(px(ear), px(shoulder))
        tilt = shoulder_tilt(px(L_SHOULDER), px(R_SHOULDER))
        status = self._classify(px(NOSE), px(L_SHOULDER), px(R_SHOULDER),
                                neck, confidence)
        points = [(p.x, p.y) for p in lm]
        return FrameResult(status, neck, tilt, brightness, confidence,
                           points, elapsed())

    def _classify(self, nose, ls, rs, neck_deg: float,
                  confidence: float) -> PostureStatus:
        if confidence < self.min_confidence:
            return PostureStatus.UNKNOWN
        shoulder_y = (ls[1] + rs[1]) / 2
        if nose[1] > shoulder_y:             # image y grows downward
            return PostureStatus.SLUMPED
        if neck_deg > self.neck_max_deg:
            return PostureStatus.BAD
        return PostureStatus.GOOD
