"""Run MediaPipe Pose on recorded sessions and save per-frame features + labels.

Input  (from record_session.py): edge/datasets/raw/<base>.mp4, <base>_frames.csv, <base>_segments.csv
Output: edge/datasets/features/<base>__<model>.csv   one row per video frame
        edge/runs/samples/<base>__<model>.jpg        one annotated frame per segment (contact sheet)

Labels come from the frame index (_frames.csv), NOT from the mp4 clock: the ESP32-CAM
frame rate varies, so the container timestamps drift from real time.
Every frame is processed in order (MediaPipe VIDEO mode tracks between frames);
`usable` = 1 only inside a good segment (bad = 0, usable_from_s <= t_s <= end_s).

Examples:
    python scripts/extract_features.py
    python scripts/extract_features.py --model full --overwrite
    python scripts/extract_features.py --videos "p01_s02*.mp4"
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.features import PoseEstimator, PostureParams, draw_skeleton  # noqa: E402

EDGE_DIR = Path(__file__).resolve().parents[1]
DATASETS = EDGE_DIR / "datasets"
NAME_RE = re.compile(r"(?P<person>p\d{2})_(?P<session>s\d{2})_(?P<angle>\d+)_(?P<light>\w+)")


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def contact_sheet(tiles: list[np.ndarray], cols: int = 4) -> np.ndarray:
    h, w = tiles[0].shape[:2]
    while len(tiles) % cols:
        tiles.append(np.zeros((h, w, 3), np.uint8))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    return np.vstack(rows)


def process_video(mp4: Path, out_csv: Path, sample_path: Path, model: str) -> None:
    base = mp4.stem
    meta = NAME_RE.match(base)
    frames = read_csv(mp4.with_name(f"{base}_frames.csv"))
    segs = {int(s["segment_id"]): s for s in read_csv(mp4.with_name(f"{base}_segments.csv"))}
    # middle of each usable window -> sample frame for the contact sheet
    sample_t = {sid: (float(s["usable_from_s"]) + float(s["end_s"])) / 2 for sid, s in segs.items()}
    samples: dict[int, np.ndarray] = {}

    cap = cv2.VideoCapture(str(mp4))
    n_video = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if n_video != len(frames):
        print(f"  ! {base}: mp4 has {n_video} frames, _frames.csv has {len(frames)}; using the shorter")
    rows: list[dict] = []
    t0 = time.perf_counter()
    with PoseEstimator(PostureParams(), variant=model) as est:
        for i, fr in enumerate(frames):
            ok, img = cap.read()
            if not ok:
                break
            t_s = float(fr["t_s"])
            sid = int(fr["segment_id"])
            seg = segs.get(sid)
            usable = int(seg is not None and seg["bad"] == "0"
                         and float(seg["usable_from_s"]) <= t_s <= float(seg["end_s"]))
            r = est.process(img, int(t_s * 1000))
            rows.append({
                "video": base, "person": meta["person"] if meta else "",
                "session": meta["session"] if meta else "",
                "camera_angle": meta["angle"] if meta else "", "light": meta["light"] if meta else "",
                "frame_idx": int(fr["frame_idx"]), "t_s": t_s, "segment_id": sid,
                "label": seg["label"] if seg else "", "usable": usable, **r.row(),
            })
            if usable and sid not in samples and t_s >= sample_t[sid]:
                tile = img.copy()
                draw_skeleton(tile, r)
                neck = "-" if r.neck_angle_deg is None else f"{r.neck_angle_deg:.0f}"
                for k, text in enumerate((f"#{sid} {seg['label']}", f"{r.status.value} neck={neck} c={r.confidence:.2f}")):
                    cv2.putText(tile, text, (4, 14 + 14 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 3, cv2.LINE_AA)
                    cv2.putText(tile, text, (4, 14 + 14 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1, cv2.LINE_AA)
                samples[sid] = cv2.resize(tile, (320, 240))
            if (i + 1) % 500 == 0:
                fps = (i + 1) / (time.perf_counter() - t0)
                print(f"  {base}: {i + 1}/{len(frames)} frames ({fps:.0f} fps)")
    cap.release()

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    if samples:
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(sample_path), contact_sheet([samples[k] for k in sorted(samples)]))
    ms = np.mean([r["inference_ms"] for r in rows])
    print(f"  -> {out_csv.name}: {len(rows)} rows, {ms:.1f} ms/frame on average")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Extract MediaPipe pose features from recorded sessions.")
    p.add_argument("--raw", type=Path, default=DATASETS / "raw")
    p.add_argument("--out", type=Path, default=DATASETS / "features")
    p.add_argument("--videos", default="*.mp4", help="glob, e.g. 'p01_*.mp4'")
    p.add_argument("--model", choices=("lite", "full"), default="lite")
    p.add_argument("--overwrite", action="store_true")
    args = p.parse_args()

    videos = sorted(args.raw.glob(args.videos))
    if not videos:
        sys.exit(f"No video matches {args.raw / args.videos}")
    for mp4 in videos:
        if not mp4.with_name(f"{mp4.stem}_frames.csv").exists():
            print(f"skip {mp4.name}: no _frames.csv")
            continue
        out_csv = args.out / f"{mp4.stem}__{args.model}.csv"
        if out_csv.exists() and not args.overwrite:
            print(f"skip {mp4.name}: {out_csv.name} exists (--overwrite to redo)")
            continue
        print(f"{mp4.name} [{args.model}]")
        process_video(mp4, out_csv, EDGE_DIR / "runs" / "samples" / f"{mp4.stem}__{args.model}.jpg", args.model)


if __name__ == "__main__":
    main()
