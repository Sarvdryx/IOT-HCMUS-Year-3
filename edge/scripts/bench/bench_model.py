# Đo độ bền của model trong các tình huống khó: phòng tối, camera nhìn ngang, nhấp nháy quanh ngưỡng.
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from posture import features  # noqa: E402
from posture.features import FrameResult, PoseEstimator, PostureParams, PostureStatus, classify  # noqa: E402


# Tỷ lệ nhận ra người khi ảnh tối và nhiễu, trước và sau tăng sáng.
def dark_room(person: Path) -> list[dict]:
    from bench_stream import person_images
    imgs = person_images(person, 640, 480, 16)
    rng = np.random.default_rng(1)
    rows = []
    for noise in (4, 10, 16):
        for k in (0.30, 0.22, 0.15, 0.12, 0.08, 0.06):
            res = {}
            for mode in ("raw", "brightened"):
                saved = features.LOW_LIGHT
                features.LOW_LIGHT = -1 if mode == "raw" else saved
                est = PoseEstimator()
                found, n = 0, 40
                br = []
                for i in range(n):
                    f = imgs[i % 16].astype(np.float32) * k + rng.normal(0, noise, imgs[0].shape)
                    img = np.clip(f, 0, 255).astype(np.uint8)
                    r = est.process(img, i * 66)
                    br.append(r.brightness)
                    found += r.status in (PostureStatus.GOOD, PostureStatus.BAD)
                est.close()
                features.LOW_LIGHT = saved
                res[mode] = round(100 * found / n)
            rows.append({"noise": noise, "brightness": round(float(np.mean(br))), **res})
    return rows


# Tỷ lệ báo nhầm gục khi camera đặt ngang.
def side_view() -> dict:
    p = PostureParams()
    h, w = 480, 640
    wrong_before = wrong_after = total = 0
    for sw_frac in (0.01, 0.02, 0.03, 0.04):
        sw = sw_frac * w
        for below_px in range(0, 26):
            total += 1
            for which in ("before", "after"):
                scale = sw if which == "before" else max(sw, features.MIN_SCALE_FRAC * h)
                r = FrameResult(PostureStatus.UNKNOWN, None, 0.0, below_px / scale, sw / w, 120, 0.95, "L")
                slumped = classify(r, p) == PostureStatus.SLUMPED
                if which == "before":
                    wrong_before += slumped
                else:
                    wrong_after += slumped
    caught = sum(classify(FrameResult(PostureStatus.UNKNOWN, None, 0.0, px / max(sw_frac * w, features.MIN_SCALE_FRAC * h),
                                      sw_frac, 120, 0.95, "L"), p) == PostureStatus.SLUMPED
                 for sw_frac in (0.01, 0.02, 0.03, 0.04) for px in range(60, 121, 10))
    return {"lean_frames": total, "false_slump_before_pct": round(100 * wrong_before / total, 1),
            "false_slump_after_pct": round(100 * wrong_after / total, 1),
            "real_slump_detected_after_pct": round(100 * caught / 28, 1)}


# Số lần đổi trạng thái mỗi phút khi giá trị dao động quanh ngưỡng.
def flicker() -> dict:
    p = PostureParams()
    rng = np.random.default_rng(0)
    out = {}
    for sigma in (0.005, 0.01, 0.02):
        vals = p.nose_limit() + rng.normal(0, sigma, 15 * 60)
        res = lambda v: FrameResult(PostureStatus.UNKNOWN, None, 0.0, v, 0.4, 120, 0.9, "L")  # noqa: E731
        before = sum(classify(res(a), p) != classify(res(b), p) for a, b in zip(vals, vals[1:]))
        prev, after = None, 0
        for v in vals:
            s = classify(res(v), p, prev)
            after += prev is not None and s != prev
            prev = s
        out[f"noise_{sigma}"] = {"flips_per_min_before": before, "flips_per_min_after": after}
    return out


# Chạy các bài đo và ghi kết quả JSON.
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--person", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()
    res = {"side_view": side_view(), "flicker": flicker(), "dark_room": dark_room(args.person)}
    print(json.dumps(res, indent=1, ensure_ascii=False))
    if args.json:
        args.json.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
