"""Extract training frames from sessions recorded with record_session.py.

For every edge/datasets/raw/<base>.mp4 (with its _frames.csv and _segments.csv):
  1. keep only frames inside usable segments: bad = 0 and usable_from_s <= t_s <= end_s
  2. sample at most --rate frames per second (by real timestamp, ESP32-CAM fps varies)
  3. drop near-duplicates of the last kept frame (person sitting still)
  4. drop motion-blurred frames (variance of Laplacian below --min-sharpness)

Output:
    edge/datasets/frames/<person>/<base>_<frame_idx>.jpg
    edge/datasets/frames/index.csv   image, video, person, session, camera_angle, light,
                                     frame_idx, t_s, segment_id, label, sharpness

Videos already in index.csv are skipped, so it can be re-run after every new
recording; --overwrite re-extracts them.

Examples:
    python scripts/extract_frames.py
    python scripts/extract_frames.py --videos "p01_*.mp4" --rate 1 --overwrite
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

EDGE_DIR = Path(__file__).resolve().parents[1]
DATASETS = EDGE_DIR / "datasets"
NAME_RE = re.compile(r"(?P<person>p\d{2})_(?P<session>s\d{2})_(?P<angle>\d+)_(?P<light>\w+)")
INDEX_FIELDS = [
    "image", "video", "person", "session", "camera_angle", "light",
    "frame_idx", "t_s", "segment_id", "label", "sharpness",
]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Trích frame hợp lệ từ video đã quay để gán nhãn keypoint.")
    p.add_argument("--raw", type=Path, default=DATASETS / "raw", help="thư mục video gốc")
    p.add_argument("--out", type=Path, default=DATASETS / "frames", help="thư mục ảnh đầu ra")
    p.add_argument("--videos", default="*.mp4", help="glob chọn video, vd. 'p01_*.mp4'")
    p.add_argument("--rate", type=float, default=2.0, help="tối đa N frame mỗi giây")
    p.add_argument("--min-diff", type=float, default=2.5,
                   help="chênh lệch xám trung bình tối thiểu (0–255) so với frame giữ trước; 0 = tắt lọc trùng")
    p.add_argument("--min-sharpness", type=float, default=25.0,
                   help="phương sai Laplacian tối thiểu; 0 = tắt lọc mờ")
    p.add_argument("--quality", type=int, default=95, help="chất lượng JPEG")
    p.add_argument("--overwrite", action="store_true", help="trích lại video đã có trong index.csv")
    args = p.parse_args()
    if args.rate <= 0:
        p.error("--rate phải > 0")
    return args


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_index(path: Path) -> list[dict]:
    return read_csv(path) if path.exists() and path.stat().st_size else []


def save_index(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["video"], int(r["frame_idx"])))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
        w.writeheader()
        w.writerows(rows)


def usable_segments(path: Path) -> dict[int, dict]:
    segs = {}
    for r in read_csv(path):
        if int(r["bad"]):
            continue
        segs[int(r["segment_id"])] = {
            "label": r["label"],
            "from": float(r["usable_from_s"]),
            "end": float(r["end_s"]),
        }
    return segs


def thumb(gray: np.ndarray) -> np.ndarray:
    return cv2.resize(gray, (64, 48), interpolation=cv2.INTER_AREA).astype(np.int16)


def extract_video(video: Path, meta: dict, args: argparse.Namespace, out_root: Path,
                  stats: Counter) -> list[dict]:
    base = video.stem
    frames_csv = video.with_name(f"{base}_frames.csv")
    segments_csv = video.with_name(f"{base}_segments.csv")
    if not frames_csv.exists() or not segments_csv.exists():
        print(f"  ! bỏ qua {video.name}: thiếu _frames.csv hoặc _segments.csv")
        return []

    times = read_csv(frames_csv)
    segs = usable_segments(segments_csv)
    cap = cv2.VideoCapture(str(video))
    n_video = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if n_video and abs(n_video - len(times)) > 1:
        print(f"  ! {video.name}: video có {n_video} frame nhưng _frames.csv có {len(times)} dòng")

    out_dir = out_root / meta["person"]
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    min_gap = 1.0 / args.rate
    last_t, last_thumb = -1e9, None

    for row in times:
        ok, frame = cap.read()
        if not ok:
            break
        stats["total"] += 1
        t, seg = float(row["t_s"]), segs.get(int(row["segment_id"]))
        if seg is None or not seg["from"] <= t <= seg["end"]:
            stats["ngoài đoạn hợp lệ"] += 1
            continue
        if t - last_t < min_gap:
            stats["vượt --rate"] += 1
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        small = thumb(gray)
        if args.min_diff > 0 and last_thumb is not None and np.abs(small - last_thumb).mean() < args.min_diff:
            stats["trùng frame trước"] += 1
            continue
        sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
        if sharpness < args.min_sharpness:
            stats["bị mờ"] += 1
            continue

        name = f"{base}_{int(row['frame_idx']):06d}.jpg"
        cv2.imwrite(str(out_dir / name), frame, [cv2.IMWRITE_JPEG_QUALITY, args.quality])
        last_t, last_thumb = t, small
        stats["giữ lại"] += 1
        rows.append({
            "image": f"{meta['person']}/{name}",
            "video": video.name,
            "person": meta["person"],
            "session": meta["session"],
            "camera_angle": meta["angle"],
            "light": meta["light"],
            "frame_idx": row["frame_idx"],
            "t_s": row["t_s"],
            "segment_id": row["segment_id"],
            "label": seg["label"],
            "sharpness": f"{sharpness:.1f}",
        })
    cap.release()
    return rows


def main() -> None:
    args = parse_args()
    videos = sorted(args.raw.glob(args.videos))
    if not videos:
        sys.exit(f"Không có video nào khớp '{args.videos}' trong {args.raw}")

    index_path = args.out / "index.csv"
    index = load_index(index_path)
    done = {r["video"] for r in index}
    stats: Counter = Counter()

    for video in videos:
        m = NAME_RE.fullmatch(video.stem)
        if not m:
            print(f"  ! bỏ qua {video.name}: tên không theo dạng p01_s01_45_bright")
            continue
        if video.name in done:
            if not args.overwrite:
                print(f"  = {video.name}: đã trích (thêm --overwrite để làm lại)")
                continue
            for r in index:
                if r["video"] == video.name:
                    (args.out / r["image"]).unlink(missing_ok=True)
            index = [r for r in index if r["video"] != video.name]

        before = stats["giữ lại"]
        index += extract_video(video, m.groupdict(), args, args.out, stats)
        print(f"  + {video.name}: {stats['giữ lại'] - before} ảnh")
        save_index(index_path, index)  # after each video, so an interrupt keeps finished work

    if stats["total"]:
        print(f"\nĐã duyệt {stats['total']} frame:")
        for reason in ("giữ lại", "ngoài đoạn hợp lệ", "vượt --rate", "trùng frame trước", "bị mờ"):
            print(f"  {reason:<20} {stats[reason]:6d}")

    per_person: dict[str, Counter] = defaultdict(Counter)
    for r in index:
        per_person[r["person"]][r["label"]] += 1
    labels = sorted({r["label"] for r in index})
    if labels:
        print(f"\nTổng trong {index_path} ({len(index)} ảnh):")
        print("  " + "person".ljust(8) + "".join(label[:12].rjust(13) for label in labels) + "total".rjust(8))
        for person in sorted(per_person):
            c = per_person[person]
            print("  " + person.ljust(8) + "".join(str(c[label]).rjust(13) for label in labels)
                  + str(sum(c.values())).rjust(8))


if __name__ == "__main__":
    main()
