"""Edge cases of the posture features (MediaPipe replaced by fixed landmarks).

    cd edge
    python -m pytest tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture import features  # noqa: E402
from posture.features import (  # noqa: E402
    FrameResult,
    PoseEstimator,
    PostureParams,
    PostureStatus,
    brighten,
    classify,
)

W, H = 640, 480


def estimator(points: dict[int, tuple[float, float]]) -> PoseEstimator:
    """PoseEstimator whose 'model' always returns these normalized landmarks (visibility 0.99)."""
    est = PoseEstimator.__new__(PoseEstimator)
    est.params = PostureParams()
    est._last_ts = -1
    est._prev_small = None
    est._prev_status = None
    est._roi = None
    lm = [SimpleNamespace(x=0.5, y=0.5, visibility=0.0) for _ in range(33)]
    for i, (x, y) in points.items():
        lm[i] = SimpleNamespace(x=x, y=y, visibility=0.99)
    est._mp = SimpleNamespace(Image=lambda **kw: None, ImageFormat=SimpleNamespace(SRGB=0))
    est._landmarker = SimpleNamespace(detect_for_video=lambda img, ts: SimpleNamespace(pose_landmarks=[lm]))
    return est


def frame(gray: int = 120) -> np.ndarray:
    return np.full((H, W, 3), gray, np.uint8)


def test_side_view_slight_lean_is_not_slumped():
    """Camera at 90 degrees: shoulders overlap (width ~2% of the image). The nose a little below
    the shoulder line used to give nose_rel > 1 -> SLUMPED."""
    pts = {0: (0.62, 0.52), 7: (0.52, 0.40), 11: (0.50, 0.50), 12: (0.52, 0.50)}
    r = estimator(pts).process(frame(), 0)
    assert r.side_view
    assert r.nose_rel is not None and r.nose_rel < 0.35
    assert r.status != PostureStatus.SLUMPED


def test_side_view_real_slump_still_detected():
    pts = {0: (0.62, 0.66), 7: (0.56, 0.58), 11: (0.50, 0.50), 12: (0.52, 0.50)}
    r = estimator(pts).process(frame(), 0)
    assert r.status == PostureStatus.SLUMPED


def test_front_view_unchanged_by_the_floor():
    """Normal desk framing: shoulders 40% of the width -> the scale floor does not apply."""
    pts = {0: (0.5, 0.30), 7: (0.42, 0.28), 8: (0.58, 0.28), 11: (0.30, 0.55), 12: (0.70, 0.55)}
    r = estimator(pts).process(frame(), 0)
    assert not r.side_view
    sw = 0.4 * W
    assert abs(r.nose_rel - (0.30 - 0.55) * H / sw) < 1e-6


def result(nose_rel: float) -> FrameResult:
    return FrameResult(PostureStatus.UNKNOWN, None, 0.0, nose_rel, 0.4, 120.0, 0.9, "L")


def test_hysteresis_stops_flicker_on_the_limit():
    p = PostureParams()
    lim = p.nose_limit()
    rng = np.random.default_rng(0)
    values = lim + rng.normal(0, 0.008, 600)           # user sitting right on the limit
    flips_without = sum(classify(result(a), p) != classify(result(b), p) for a, b in zip(values, values[1:]))
    prev, flips_with = None, 0
    for v in values:
        s = classify(result(v), p, prev)
        flips_with += prev is not None and s != prev
        prev = s
    assert flips_with * 10 < flips_without


def test_hysteresis_still_returns_to_good():
    p = PostureParams()
    lim = p.nose_limit()
    assert classify(result(lim + 0.05), p) == PostureStatus.BAD
    assert classify(result(lim - 0.01), p, PostureStatus.BAD) == PostureStatus.BAD     # inside the band
    assert classify(result(lim - 0.03), p, PostureStatus.BAD) == PostureStatus.GOOD


def test_dark_frame_is_brightened_for_the_model_only():
    img = frame(12)
    out = brighten(img, 12.0)
    assert out.mean() > 80                              # the model gets a usable picture
    est = estimator({0: (0.5, 0.3), 11: (0.3, 0.55), 12: (0.7, 0.55)})
    r = est.process(img, 0)
    assert r.enhanced and abs(r.brightness - 12) < 1    # dark-room alert still sees the real level


def test_normal_light_is_not_touched(monkeypatch):
    called = []
    monkeypatch.setattr(features, "brighten", lambda *a: called.append(1))
    r = estimator({0: (0.5, 0.3), 11: (0.3, 0.55), 12: (0.7, 0.55)}).process(frame(120), 0)
    assert not called and not r.enhanced
