"""Record a guided posture-data session from the ESP32-CAM (or a webcam).

The sitter is walked through the posture script in record_script.yaml: the
preview shows the current posture and a countdown, and every change is
announced with a beep plus a Vietnamese voice prompt. Because the script
decides when each posture starts, the recording comes out already labelled.

Output (edge/datasets/raw/):
    <base>.mp4            clean video, no overlay
    <base>_frames.csv     frame_idx, t_s, segment_id   (real timestamp per frame)
    <base>_segments.csv   segment_id, label, start_s, end_s, usable_from_s, bad, note
and one row appended to edge/datasets/manifest.csv.
<base> = <person>_<session>_<angle>_<light>, e.g. p01_s01_45_bright.

Keys:
    SPACE  start / pause (resuming restarts the paused segment from the beginning)
    X      mark the current segment bad (the previous one if pressed within 3 s of a change)
    Q/ESC  stop and save

Examples:
    python scripts/record_session.py --person p01 --session s01 --angle 45 --light bright --source 0
    python scripts/record_session.py --person p01 --session s01 --angle 45 --light bright \
        --source http://192.168.1.50:81/stream
    python scripts/record_session.py --person p99 --session s01 --angle 45 --light bright --scale 0.1   # dry run
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import math
import queue
import re
import sys
import threading
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import yaml

EDGE_DIR = Path(__file__).resolve().parents[1]
DATASETS = EDGE_DIR / "datasets"
TTS_CACHE = EDGE_DIR / ".cache" / "tts"

COUNTDOWN_S = 3
LATE_MARK_S = 3.0  # X pressed this soon after a change marks the previous segment
GAP_S = 1.0  # a frame gap longer than this is noted on the segment
SAY_PAUSE = "Tạm dừng."
SAY_DONE = "Hoàn thành. Cảm ơn bạn."

MANIFEST_FIELDS = [
    "file", "person", "session", "camera_angle", "light", "glasses", "clothes",
    "duration_s", "frames", "fps_avg", "segments_ok", "segments_bad",
    "status", "recorded_at", "notes",
]

WHITE, GRAY = (255, 255, 255), (175, 175, 175)
GREEN, ORANGE, RED = (70, 220, 100), (255, 170, 40), (255, 75, 75)


def ascii_fold(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return text.encode("ascii", "ignore").decode()


# --------------------------------------------------------------------------- capture


class LatestFrameReader:
    """Reads the camera on a background thread and keeps only the newest frame.

    Reading an MJPEG stream in the main loop lets frames pile up in the buffer and
    the preview drifts seconds behind; here old frames are simply overwritten.
    """

    def __init__(self, source: int | str, width: int, height: int):
        self.source = source
        self.size = (width, height)
        self.is_file = isinstance(source, str) and Path(source).is_file()
        self.connected = False
        self._lock = threading.Lock()
        self._seq, self._ts, self._frame = 0, 0.0, None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="capture", daemon=True)

    def start(self) -> LatestFrameReader:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def latest(self) -> tuple[int, float, np.ndarray | None]:
        with self._lock:
            return self._seq, self._ts, self._frame

    def _open(self) -> cv2.VideoCapture:
        if isinstance(self.source, int):
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            cap = cv2.VideoCapture(self.source, backend)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
        else:
            cap = cv2.VideoCapture(self.source)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _run(self) -> None:
        while not self._stop.is_set():
            cap = self._open()
            if not cap.isOpened():
                cap.release()
                self._stop.wait(1.0)
                continue
            # a video file is replayed at its own fps so it behaves like a live camera
            delay = 1.0 / (cap.get(cv2.CAP_PROP_FPS) or 15) if self.is_file else 0.0
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    break
                with self._lock:
                    self._seq += 1
                    self._ts = time.monotonic()
                    self._frame = frame
                self.connected = True
                if delay:
                    self._stop.wait(delay)
            self.connected = False
            cap.release()
            self._stop.wait(0.5)


# --------------------------------------------------------------------------- prompts


class Prompter:
    """Beeps and Vietnamese voice prompts on a worker thread, so capture never blocks.

    Windows SAPI usually ships without a Vietnamese voice, so prompts are generated
    once with edge-tts (or gTTS) into edge/.cache/tts and replayed from there.
    """

    def __init__(self, engine: str, voice: str, texts: list[str]):
        self._q: queue.Queue = queue.Queue()
        self._clips = self._prepare(engine, voice, texts) if engine != "off" else {}
        threading.Thread(target=self._run, name="prompter", daemon=True).start()

    def beep(self, freq: int = 1200, ms: int = 120) -> None:
        self._q.put(("beep", freq, ms))

    def say(self, text: str) -> None:
        self.beep()
        if text in self._clips:
            self._q.put(("play", self._clips[text]))

    @staticmethod
    def _prepare(engine: str, voice: str, texts: list[str]) -> dict[str, Path]:
        if sys.platform != "win32":
            try:
                import pygame  # noqa: F401
            except ImportError:
                print("[voice] cần pygame để phát mp3 ngoài Windows → chỉ dùng tiếng bíp")
                return {}

        makers = []
        if engine in ("auto", "edge"):
            try:
                import edge_tts

                def make_edge(text: str, path: Path) -> None:
                    asyncio.run(edge_tts.Communicate(text, voice).save(str(path)))

                makers.append(("edge-tts", make_edge))
            except ImportError:
                pass
        if engine in ("auto", "gtts"):
            try:
                from gtts import gTTS

                makers.append(("gTTS", lambda text, path: gTTS(text, lang="vi").save(str(path))))
            except ImportError:
                pass
        if not makers:
            print("[voice] chưa cài edge-tts / gTTS → chỉ dùng tiếng bíp (pip install edge-tts)")
            return {}

        TTS_CACHE.mkdir(parents=True, exist_ok=True)
        for name, make in makers:
            clips: dict[str, Path] = {}
            try:
                for text in dict.fromkeys(texts):
                    key = hashlib.sha1(f"{name}|{voice}|{text}".encode()).hexdigest()[:16]
                    path = TTS_CACHE / f"{key}.mp3"
                    if not path.exists() or path.stat().st_size == 0:
                        tmp = path.with_suffix(".part")
                        make(text, tmp)
                        tmp.replace(path)
                    clips[text] = path
            except Exception as exc:  # network down, voice name wrong, ...
                print(f"[voice] {name} lỗi: {exc}")
                continue
            print(f"[voice] {len(clips)} câu nhắc sẵn sàng ({name})")
            return clips
        print("[voice] không tạo được giọng nói (lần đầu cần Internet) → chỉ dùng tiếng bíp")
        return {}

    def _run(self) -> None:
        while True:
            kind, *args = self._q.get()
            try:
                if kind == "beep":
                    self._beep(*args)
                else:
                    self._play(*args)
            except Exception as exc:
                print(f"[voice] lỗi phát âm thanh: {exc}")

    @staticmethod
    def _beep(freq: int, ms: int) -> None:
        if sys.platform == "win32":
            import winsound

            winsound.Beep(freq, ms)
        else:
            sys.stdout.write("\a")
            sys.stdout.flush()

    @staticmethod
    def _play(path: Path) -> None:
        if sys.platform == "win32":
            import ctypes

            mci = ctypes.windll.winmm.mciSendStringW
            alias = f"clip{time.monotonic_ns()}"
            if mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, None) == 0:
                mci(f"play {alias} wait", None, 0, None)
                mci(f"close {alias}", None, 0, None)
        else:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)


# --------------------------------------------------------------------------- overlay


class Overlay:
    """Draws the prompt panel on a copy of the frame; Pillow is used so Vietnamese renders."""

    FONT_CANDIDATES = (
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    )

    def __init__(self):
        self._fonts: dict[int, object] = {}
        self._font_path = None
        try:
            import PIL  # noqa: F401

            self._font_path = next((p for p in self.FONT_CANDIDATES if Path(p).exists()), None)
        except ImportError:
            pass
        if self._font_path is None:
            print("[overlay] thiếu Pillow hoặc font Unicode → chữ trên preview không dấu")

    def _font(self, size: int):
        from PIL import ImageFont

        if size not in self._fonts:
            self._fonts[size] = ImageFont.truetype(self._font_path, size)
        return self._fonts[size]

    def render(self, frame: np.ndarray, lines: list[tuple[str, tuple, float]]) -> np.ndarray:
        """lines: (text, rgb, size factor), drawn top-down on a darkened panel."""
        out = frame.copy()
        scale = out.shape[1] / 640
        sizes = [max(12, int(18 * f * scale)) for _, _, f in lines]
        panel_h = min(out.shape[0], int(10 * scale) + sum(int(s * 1.35) for s in sizes))
        out[:panel_h] = (out[:panel_h] * 0.35).astype(np.uint8)
        x, y = int(10 * scale), int(6 * scale)

        if self._font_path:
            from PIL import Image, ImageDraw

            img = Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(img)
            for (text, rgb, _), size in zip(lines, sizes):
                draw.text((x, y), text, font=self._font(size), fill=rgb)
                y += int(size * 1.35)
            return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)

        for (text, rgb, _), size in zip(lines, sizes):
            y += int(size * 1.35)
            cv2.putText(out, ascii_fold(text), (x, y - size // 3), cv2.FONT_HERSHEY_SIMPLEX,
                        size / 30, rgb[::-1], 2 if size >= 24 else 1, cv2.LINE_AA)
        return out


# --------------------------------------------------------------------------- recording


@dataclass
class Segment:
    id: int
    label: str
    text: str
    duration: float
    start_s: float
    end_s: float = 0.0
    bad: bool = False
    notes: list[str] = field(default_factory=list)


class Recording:
    """Owns the output files of one session."""

    def __init__(self, base: Path, fps: float, size: tuple[int, int], skip_s: float):
        self.base = base
        self.size = size
        self.skip_s = skip_s
        self.video_path = base.parent / f"{base.name}.mp4"
        self.writer = cv2.VideoWriter(str(self.video_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
        if not self.writer.isOpened():
            raise RuntimeError(f"không mở được VideoWriter cho {self.video_path}")
        self._frames_f = open(base.parent / f"{base.name}_frames.csv", "w", newline="", encoding="utf-8")
        self._frames = csv.writer(self._frames_f)
        self._frames.writerow(["frame_idx", "t_s", "segment_id"])
        self.segments: list[Segment] = []
        self.n_frames = 0

    def write(self, frame: np.ndarray, t_s: float, segment_id: int) -> None:
        if (frame.shape[1], frame.shape[0]) != self.size:
            frame = cv2.resize(frame, self.size)
        self.writer.write(frame)
        self._frames.writerow([self.n_frames, f"{max(t_s, 0.0):.3f}", segment_id])
        self.n_frames += 1
        if self.n_frames % 30 == 0:
            self._frames_f.flush()

    def usable_from(self, seg: Segment) -> float:
        return min(seg.start_s + self.skip_s, seg.end_s)

    def save_segments(self) -> None:
        path = self.base.parent / f"{self.base.name}_segments.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["segment_id", "label", "start_s", "end_s", "usable_from_s", "bad", "note"])
            for s in self.segments:
                w.writerow([s.id, s.label, f"{s.start_s:.3f}", f"{s.end_s:.3f}",
                            f"{self.usable_from(s):.3f}", int(s.bad), "; ".join(s.notes)])

    def close(self) -> None:
        self.writer.release()
        self._frames_f.close()


class GuidedSession:
    """State machine WAIT → COUNTDOWN → RUN ⇄ PAUSE → DONE driven by the main loop."""

    def __init__(self, plan: list[dict], skip_s: float, base: Path, prompter: Prompter):
        self.plan = plan
        self.skip_s = skip_s
        self.base = base
        self.prompter = prompter
        self.state = "WAIT"
        self.status = "complete"
        self.rec: Recording | None = None
        self.cur: Segment | None = None
        self.plan_i = 0
        self.t0: float | None = None
        self.countdown_end = 0.0
        self.next_beep = 0.0
        self.last_ts: float | None = None
        self.flash_text, self.flash_until = "", 0.0

    def elapsed(self, now: float) -> float:
        return now - self.t0 if self.t0 is not None else 0.0

    # ---- input

    def press_space(self, now: float, frame: np.ndarray | None, fps: float) -> None:
        if self.state == "WAIT":
            if frame is None:
                self._flash("Chưa có hình từ camera", now)
                return
            h, w = frame.shape[:2]
            self.rec = Recording(self.base, fps, (w, h), self.skip_s)
            self._begin_countdown(now)
        elif self.state == "RUN":
            self._close_cur(now, bad=True, note="paused")
            self.state = "PAUSE"
            self.prompter.say(SAY_PAUSE)
        elif self.state == "PAUSE":
            self._begin_countdown(now)

    def press_x(self, now: float) -> None:
        if self.state != "RUN":
            return
        target = self.cur
        prev = self.rec.segments[-1] if self.rec.segments else None
        if prev and not prev.bad and self.elapsed(now) - self.cur.start_s < LATE_MARK_S:
            target = prev
        if not target.bad:
            target.bad = True
            target.notes.append("marked")
        if target is prev:
            self.rec.save_segments()
        self._flash(f"Đã đánh dấu hỏng: #{target.id} {target.label}", now)

    def stop(self, now: float) -> None:
        if self.state == "RUN":
            self._close_cur(now, bad=True, note="aborted")
        if self.state != "DONE":
            self.status = "aborted"
        self.state = "DONE"

    # ---- clock

    def update(self, now: float) -> None:
        if self.state == "COUNTDOWN":
            if self.next_beep <= now < self.countdown_end:
                self.prompter.beep(880, 100)
                self.next_beep += 1.0
            if now >= self.countdown_end:
                if self.t0 is None:
                    self.t0 = now
                self.state = "RUN"
                self._open_cur(now)
        elif self.state == "RUN" and self.elapsed(now) - self.cur.start_s >= self.cur.duration:
            self._close_cur(now)
            self.plan_i += 1
            if self.plan_i < len(self.plan):
                self._open_cur(now)
            else:
                self.state = "DONE"
                self.prompter.say(SAY_DONE)

    def on_frame(self, frame: np.ndarray, ts: float) -> None:
        if self.state != "RUN":
            return
        if self.last_ts is not None and ts - self.last_ts > GAP_S:
            self.cur.notes.append(f"gap {ts - self.last_ts:.1f}s")
        self.last_ts = ts
        self.rec.write(frame, ts - self.t0, self.cur.id)

    def _begin_countdown(self, now: float) -> None:
        self.state = "COUNTDOWN"
        self.countdown_end = now + COUNTDOWN_S
        self.next_beep = now

    def _open_cur(self, now: float) -> None:
        item = self.plan[self.plan_i]
        self.cur = Segment(len(self.rec.segments), item["label"], item["text"], item["duration"],
                           self.elapsed(now))
        self.last_ts = None
        self.prompter.say(item["say"])

    def _close_cur(self, now: float, bad: bool = False, note: str = "") -> None:
        self.cur.end_s = self.elapsed(now)
        self.cur.bad = self.cur.bad or bad
        if note:
            self.cur.notes.append(note)
        self.rec.segments.append(self.cur)
        self.rec.save_segments()
        self.cur = None

    def _flash(self, text: str, now: float) -> None:
        self.flash_text, self.flash_until = text, now + 2.5

    # ---- preview

    def panel(self, now: float, connected: bool, fps: float) -> list[tuple[str, tuple, float]]:
        lines: list[tuple[str, tuple, float]] = []
        if self.state == "WAIT":
            total = sum(p["duration"] for p in self.plan)
            lines += [
                (f"Sẵn sàng: {self.base.name}", WHITE, 1.4),
                (f"Kịch bản {len(self.plan)} đoạn, ~{total / 60:.1f} phút   |   {fps:.1f} fps", GRAY, 1.0),
                ("SPACE: bắt đầu      Q: thoát", WHITE, 1.0),
            ]
        elif self.state == "COUNTDOWN":
            lines += [
                (f"Chuẩn bị: {self.plan[self.plan_i]['text']}", WHITE, 1.3),
                (str(max(1, math.ceil(self.countdown_end - now))), ORANGE, 2.6),
            ]
        elif self.state == "RUN":
            remain = self.cur.duration - (self.elapsed(now) - self.cur.start_s)
            nxt = self.plan[self.plan_i + 1]["text"] if self.plan_i + 1 < len(self.plan) else "Kết thúc"
            color = GREEN if self.cur.label == "GOOD" else GRAY if self.cur.label == "NO_PERSON" else ORANGE
            lines += [
                (self.cur.label, color, 1.8),
                (self.cur.text, WHITE, 1.3),
                (f"Còn {max(remain, 0):.0f}s   Đoạn {self.plan_i + 1}/{len(self.plan)}   Tiếp: {nxt}", GRAY, 1.0),
                (f"• REC {self.elapsed(now):.0f}s  {fps:.1f} fps   SPACE dừng · X hỏng · Q thoát", RED, 0.9),
            ]
        elif self.state == "PAUSE":
            lines += [
                ("TẠM DỪNG", ORANGE, 1.8),
                (f"SPACE: quay lại đoạn {self.plan[self.plan_i]['label']} từ đầu      Q: kết thúc", WHITE, 1.0),
            ]
        if not connected:
            lines.append(("MẤT KẾT NỐI CAMERA", RED, 1.3))
        if now < self.flash_until:
            lines.append((self.flash_text, ORANGE, 1.0))
        return lines


# --------------------------------------------------------------------------- main


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Quay dữ liệu tư thế có nhắc (ESP32-CAM / webcam).")
    p.add_argument("--person", required=True, help="mã người, vd. p01 (không dùng tên thật)")
    p.add_argument("--session", required=True, help="mã phiên, vd. s01")
    p.add_argument("--angle", type=int, required=True, help="góc camera so với người (độ): 0 chính diện, 45, 90 ngang")
    p.add_argument("--light", required=True, choices=["bright", "dim", "lamp"])
    p.add_argument("--source", default="0", help="chỉ số webcam (0, 1…), URL stream, hoặc file video")
    p.add_argument("--glasses", choices=["yes", "no"], default="no")
    p.add_argument("--clothes", default="", help="vd. dark / light")
    p.add_argument("--notes", default="")
    p.add_argument("--script", type=Path, default=Path(__file__).with_name("record_script.yaml"))
    p.add_argument("--out", type=Path, default=DATASETS / "raw")
    p.add_argument("--manifest", type=Path, default=DATASETS / "manifest.csv")
    p.add_argument("--tts", choices=["auto", "edge", "gtts", "off"], default="auto")
    p.add_argument("--width", type=int, default=640, help="chỉ áp dụng cho webcam")
    p.add_argument("--height", type=int, default=480, help="chỉ áp dụng cho webcam")
    p.add_argument("--scale", type=float, default=1.0, help="nhân thời lượng mỗi đoạn, vd. 0.1 để chạy thử")
    p.add_argument("--overwrite", action="store_true", help="ghi đè phiên đã có")
    p.add_argument("--headless", action="store_true", help="không mở cửa sổ, tự bắt đầu (dùng để test)")
    args = p.parse_args()
    if not re.fullmatch(r"p\d{2}", args.person):
        p.error("--person phải có dạng p01, p02…")
    if not re.fullmatch(r"s\d{2}", args.session):
        p.error("--session phải có dạng s01, s02…")
    if args.scale <= 0:
        p.error("--scale phải > 0")
    return args


def load_script(path: Path, scale: float) -> tuple[list[dict], float, str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    plan = []
    for i, item in enumerate(data.get("segments") or [], 1):
        if not item.get("label") or float(item.get("duration", 0)) <= 0:
            raise SystemExit(f"{path}: đoạn #{i} thiếu label hoặc duration")
        text = str(item.get("text", item["label"]))
        plan.append({
            "label": str(item["label"]),
            "duration": float(item["duration"]) * scale,
            "text": text,
            "say": str(item.get("say", text)),
        })
    if not plan:
        raise SystemExit(f"{path}: kịch bản không có đoạn nào")
    return plan, float(data.get("skip_s", 2)), str(data.get("voice", "vi-VN-HoaiMyNeural"))


def measured_fps(stamps: deque) -> float:
    if len(stamps) < 2 or stamps[-1] == stamps[0]:
        return 0.0
    return (len(stamps) - 1) / (stamps[-1] - stamps[0])


def append_manifest(path: Path, row: dict, replace: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields, rows = MANIFEST_FIELDS, []
    if path.exists() and path.stat().st_size:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames or MANIFEST_FIELDS
            rows = list(reader)
    if replace:
        rows = [r for r in rows if r.get("file") != row["file"]]
    rows.append(row)
    # utf-8-sig so Excel shows Vietnamese notes correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def summarize(rec: Recording, status: str) -> tuple[int, int]:
    duration = rec.segments[-1].end_s if rec.segments else 0.0
    usable: dict[str, float] = {}
    for s in rec.segments:
        if not s.bad:
            usable[s.label] = usable.get(s.label, 0.0) + s.end_s - rec.usable_from(s)
    bad = [s for s in rec.segments if s.bad]
    print(f"\nĐã lưu {rec.video_path}  ({rec.n_frames} frame, {duration:.0f}s, trạng thái: {status})")
    print("  nhãn            giây dùng được")
    for label, secs in usable.items():
        print(f"  {label:<15} {secs:6.1f}")
    for s in bad:
        print(f"  ✗ đoạn #{s.id} {s.label}: {'; '.join(s.notes)}")
    gaps = [s for s in rec.segments if any(n.startswith("gap") for n in s.notes)]
    if gaps:
        print(f"  ! {len(gaps)} đoạn bị mất hình > {GAP_S:.0f}s — kiểm tra Wi-Fi / nguồn ESP32-CAM")
    return len(rec.segments) - len(bad), len(bad)


def main() -> None:
    args = parse_args()
    plan, skip_s, voice = load_script(args.script, args.scale)
    base_name = f"{args.person}_{args.session}_{args.angle}_{args.light}"
    args.out.mkdir(parents=True, exist_ok=True)
    base = args.out / base_name
    if (args.out / f"{base_name}.mp4").exists() and not args.overwrite:
        sys.exit(f"{base_name}.mp4 đã tồn tại trong {args.out}. Đổi --session hoặc thêm --overwrite.")

    prompter = Prompter(args.tts, voice, [p["say"] for p in plan] + [SAY_PAUSE, SAY_DONE])
    source = int(args.source) if args.source.isdigit() else args.source
    reader = LatestFrameReader(source, args.width, args.height).start()
    overlay = Overlay()
    session = GuidedSession(plan, skip_s, base, prompter)
    window = None if args.headless else f"record_session - {base_name}"
    if window:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)

    stamps: deque = deque(maxlen=60)
    last_seq, started = 0, time.monotonic()
    blank = np.zeros((args.height, args.width, 3), np.uint8)
    try:
        while session.state != "DONE":
            now = time.monotonic()
            seq, ts, frame = reader.latest()
            is_new = frame is not None and seq != last_seq
            if is_new:
                last_seq = seq
                stamps.append(ts)
            session.update(now)
            if is_new:
                session.on_frame(frame, ts)
            fps = measured_fps(stamps)

            key = -1
            if window:
                view = frame if frame is not None else blank
                cv2.imshow(window, overlay.render(view, session.panel(now, reader.connected, fps)))
                key = cv2.waitKey(15) & 0xFF
                if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                    key = ord("q")
            else:
                time.sleep(0.01)
                if session.state == "WAIT" and frame is not None and now - started > 2:
                    key = ord(" ")

            if key == ord(" "):
                # the writer needs a fixed fps; the real timing lives in _frames.csv
                session.press_space(now, frame, min(max(fps or 15.0, 5.0), 30.0))
            elif key in (ord("x"), ord("X")):
                session.press_x(now)
            elif key in (ord("q"), ord("Q"), 27):
                session.stop(now)
    except KeyboardInterrupt:
        session.stop(time.monotonic())
    finally:
        reader.stop()
        if window:
            cv2.destroyAllWindows()

    rec = session.rec
    if rec is None:
        print("Chưa ghi gì.")
        return
    rec.close()
    ok, bad = summarize(rec, session.status)
    duration = rec.segments[-1].end_s if rec.segments else 0.0
    append_manifest(args.manifest, {
        "file": rec.video_path.name,
        "person": args.person,
        "session": args.session,
        "camera_angle": args.angle,
        "light": args.light,
        "glasses": args.glasses,
        "clothes": args.clothes,
        "duration_s": f"{duration:.1f}",
        "frames": rec.n_frames,
        "fps_avg": f"{rec.n_frames / duration:.1f}" if duration else "0",
        "segments_ok": ok,
        "segments_bad": bad,
        "status": session.status,
        "recorded_at": datetime.now().isoformat(timespec="seconds"),
        "notes": args.notes,
    }, replace=args.overwrite)
    print(f"Đã cập nhật {args.manifest}")


if __name__ == "__main__":
    main()
