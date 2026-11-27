"""Play a recorded session as if it were a live camera.

The ESP32-CAM recordings have a variable frame rate, so frames are released at the
real times stored in <video>_frames.csv (when it exists), otherwise at the mp4 fps.
The current ground-truth label (from <video>_segments.csv) is exposed too, which
makes it easy to see whether the live classification matches.

    player = VideoPlayer(Path("datasets/raw/p01_s01_45_bright.mp4")).start()
    seq, frame, label = player.latest()
"""

from __future__ import annotations

import csv
import threading
import time
from pathlib import Path

import cv2
import numpy as np


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class VideoPlayer:
    def __init__(self, paths: Path | list[Path], loop: bool = True, speed: float = 1.0,
                 max_gap_s: float = 2.0):
        self.paths = [paths] if isinstance(paths, Path) else list(paths)
        self.loop = loop
        self.speed = speed
        self.max_gap_s = max_gap_s          # long pauses in a recording are shortened
        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None
        self._jpeg: bytes | None = None
        self._label = ""
        self._video = ""
        self._seq = 0
        self._cond = threading.Condition(self._lock)
        self.running = False

    def start(self) -> VideoPlayer:
        self.running = True
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def stop(self) -> None:
        self.running = False

    # ------------------------------------------------------------ consumers
    def latest(self) -> tuple[int, np.ndarray | None, str]:
        with self._lock:
            return self._seq, self._frame, self._label

    def info(self) -> tuple[str, str]:
        with self._lock:
            return self._video, self._label

    def wait_jpeg(self, after_seq: int, timeout: float = 2.0) -> tuple[int, bytes | None]:
        """Block until a frame newer than after_seq exists; return it JPEG-encoded."""
        with self._cond:
            self._cond.wait_for(lambda: self._seq > after_seq or not self.running, timeout)
            if self._jpeg is None and self._frame is not None:
                ok, buf = cv2.imencode(".jpg", self._frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                self._jpeg = buf.tobytes() if ok else None
            return self._seq, self._jpeg

    # ------------------------------------------------------------ producer
    def _timeline(self, mp4: Path, fps: float) -> tuple[list[float], list[str]]:
        frames_csv = mp4.with_name(f"{mp4.stem}_frames.csv")
        segs_csv = mp4.with_name(f"{mp4.stem}_segments.csv")
        if not frames_csv.exists():
            return [], []
        labels = {}
        if segs_csv.exists():
            labels = {s["segment_id"]: s["label"] for s in _read_csv(segs_csv)}
        rows = _read_csv(frames_csv)
        times, labs, shift, prev = [], [], 0.0, None
        for r in rows:
            t = float(r["t_s"])
            if prev is not None and t - prev > self.max_gap_s:
                shift += t - prev - 1 / fps          # skip long pauses
            prev = t
            times.append(t - shift)
            labs.append(labels.get(r["segment_id"], ""))
        return times, labs

    def _run(self) -> None:
        while self.running:
            for mp4 in self.paths:
                if not self.running:
                    return
                cap = cv2.VideoCapture(str(mp4))
                fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
                times, labs = self._timeline(mp4, fps)
                t0 = time.perf_counter()
                i = 0
                while self.running:
                    ok, img = cap.read()
                    if not ok:
                        break
                    due = (times[i] if i < len(times) else i / fps) / self.speed
                    delay = t0 + due - time.perf_counter()
                    if delay > 0:
                        time.sleep(delay)
                    with self._cond:
                        self._frame, self._jpeg = img, None
                        self._label = labs[i] if i < len(labs) else ""
                        self._video = mp4.stem
                        self._seq += 1
                        self._cond.notify_all()
                    i += 1
                cap.release()
            if not self.loop:
                self.running = False
                with self._cond:
                    self._cond.notify_all()
                return


class LiveCamera:
    """A real camera (laptop webcam, USB camera) with the same interface as VideoPlayer.

    Only one process can usually open a webcam on Windows, so fake_esp32.py opens it
    once and re-serves it as an MJPEG stream; the edge worker and the website both
    read that stream, exactly as they will read the ESP32-CAM.
    """

    def __init__(self, index: int = 0, width: int = 640, height: int = 480):
        self.index = index
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW) if hasattr(cv2, "CAP_DSHOW") else cv2.VideoCapture(index)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open camera {index}")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cond = threading.Condition()
        self._frame: np.ndarray | None = None
        self._jpeg: bytes | None = None
        self._seq = 0
        self.running = False

    def start(self) -> LiveCamera:
        self.running = True
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def stop(self) -> None:
        self.running = False

    def latest(self) -> tuple[int, np.ndarray | None, str]:
        with self._cond:
            return self._seq, self._frame, ""

    def info(self) -> tuple[str, str]:
        return f"camera {self.index}", ""

    def wait_jpeg(self, after_seq: int, timeout: float = 2.0) -> tuple[int, bytes | None]:
        with self._cond:
            self._cond.wait_for(lambda: self._seq > after_seq or not self.running, timeout)
            if self._jpeg is None and self._frame is not None:
                ok, buf = cv2.imencode(".jpg", self._frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                self._jpeg = buf.tobytes() if ok else None
            return self._seq, self._jpeg

    def _run(self) -> None:
        fails = 0
        while self.running:
            ok, img = self.cap.read()
            if not ok:
                fails += 1
                time.sleep(0.05)
                if fails > 100:
                    print("Camera stopped delivering frames")
                    fails = 0
                continue
            fails = 0
            with self._cond:
                self._frame, self._jpeg = img, None
                self._seq += 1
                self._cond.notify_all()
        self.cap.release()
