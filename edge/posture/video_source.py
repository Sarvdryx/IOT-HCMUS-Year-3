# Các nguồn khung hình cho edge worker: webcam, URL stream qua OpenCV, video đã quay, và hàm chọn nguồn.
from __future__ import annotations

import csv
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from posture.mjpeg_reader import MjpegReader

EDGE_DIR = Path(__file__).resolve().parents[1]
STALL_S = 3.0


# Đọc file CSV thành danh sách dict.
def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


# Phát lại video đã quay theo đúng thời gian thật, kèm nhãn tư thế chuẩn của từng đoạn.
class VideoPlayer:
    # Khởi tạo danh sách video, tốc độ phát và bộ đệm khung hình.
    def __init__(self, paths: Path | list[Path], loop: bool = True, speed: float = 1.0,
                 max_gap_s: float = 2.0):
        self.paths = [paths] if isinstance(paths, Path) else list(paths)
        self.loop = loop
        self.speed = speed
        self.max_gap_s = max_gap_s
        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None
        self._jpeg: bytes | None = None
        self._label = ""
        self._video = ""
        self._seq = 0
        self._cond = threading.Condition(self._lock)
        self.running = False

    # Bắt đầu luồng phát.
    def start(self) -> VideoPlayer:
        self.running = True
        threading.Thread(target=self._run, daemon=True).start()
        return self

    # Dừng luồng phát.
    def stop(self) -> None:
        self.running = False

    # Khung hình mới nhất kèm số thứ tự và nhãn.
    def latest(self) -> tuple[int, np.ndarray | None, str]:
        with self._lock:
            return self._seq, self._frame, self._label

    # Tên video và nhãn đang phát.
    def info(self) -> tuple[str, str]:
        with self._lock:
            return self._video, self._label

    # Chờ khung hình mới hơn after_seq rồi trả về dạng JPEG.
    def wait_jpeg(self, after_seq: int, timeout: float = 2.0) -> tuple[int, bytes | None]:
        with self._cond:
            self._cond.wait_for(lambda: self._seq > after_seq or not self.running, timeout)
            if self._jpeg is None and self._frame is not None:
                ok, buf = cv2.imencode(".jpg", self._frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                self._jpeg = buf.tobytes() if ok else None
            return self._seq, self._jpeg

    # Đọc mốc thời gian và nhãn từng khung hình từ file CSV đi kèm video, rút ngắn các khoảng nghỉ dài.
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
                shift += t - prev - 1 / fps
            prev = t
            times.append(t - shift)
            labs.append(labels.get(r["segment_id"], ""))
        return times, labs

    # Vòng lặp phát lần lượt từng video, lặp lại nếu loop bật.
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


# Mở webcam hoặc URL stream bằng OpenCV, stream mạng có timeout ngắn để board chết không treo lâu.
def open_capture(source: int | str) -> cv2.VideoCapture:
    if isinstance(source, str) and source.startswith("http") and hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
        return cv2.VideoCapture(source, cv2.CAP_FFMPEG, [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                                                        cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
    return cv2.VideoCapture(source)


# Đọc khung hình bằng OpenCV trong luồng nền, chỉ giữ khung mới nhất và tự mở lại khi stream đứng.
class LatestFrame:
    # Lưu nguồn và chạy luồng đọc.
    def __init__(self, source):
        self._source_fn = source if callable(source) else (lambda: source)
        self.current: int | str | None = None
        self.frame: np.ndarray | None = None
        self.seq = 0
        self.last_frame_at = 0.0
        self.running = True
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    # Vòng lặp đọc khung hình, đổi nguồn khi URL thay đổi và kết nối lại khi mất hình.
    def _run(self) -> None:
        cap = None
        last_frame = 0.0
        warned = None
        while self.running:
            want = self._source_fn()
            if cap is None or want != self.current:
                if cap is not None:
                    cap.release()
                    print(f"[{datetime.now():%H:%M:%S}] Camera source changed: {want}")
                cap, self.current = None, want
                if want is None:
                    time.sleep(0.5)
                    continue
                if warned != want:
                    print(f"[{datetime.now():%H:%M:%S}] Opening {want} ...")
                cap = open_capture(want)
                if not cap.isOpened():
                    if warned != want:
                        print(f"[{datetime.now():%H:%M:%S}] Cannot open {want!r} (another viewer on the board? "
                              "close any browser tab showing the ESP32 IP directly); retrying ...")
                        warned = want
                    cap.release()
                    cap = None
                    time.sleep(2)
                    continue
                print(f"[{datetime.now():%H:%M:%S}] Reading {want}")
                warned, last_frame = None, time.monotonic()
            ok, img = cap.read()
            if not ok:
                if time.monotonic() - last_frame > STALL_S:
                    print(f"[{datetime.now():%H:%M:%S}] No frame for {STALL_S:.0f} s, reconnecting ...")
                    cap.release()
                    cap = None
                    time.sleep(1)
                else:
                    time.sleep(0.05)
                continue
            last_frame = self.last_frame_at = time.monotonic()
            with self.lock:
                self.frame, self.seq = img, self.seq + 1
        if cap is not None:
            cap.release()

    # Số thứ tự và khung hình mới nhất.
    def get(self) -> tuple[int, np.ndarray | None]:
        with self.lock:
            return self.seq, self.frame

    # Nhãn hiển thị, nguồn trực tiếp không có nhãn.
    def label(self) -> str:
        return ""

    # Dừng luồng đọc.
    def stop(self) -> None:
        self.running = False


# Nguồn từ video đã quay hoặc cả thư mục video, phát lặp theo thời gian thật.
class RecordedVideo:
    # Mở danh sách video và bắt đầu phát lặp.
    def __init__(self, path: Path, speed: float):
        files = sorted(path.glob("*.mp4")) if path.is_dir() else [path]
        if not files:
            sys.exit(f"No .mp4 in {path}")
        self.player = VideoPlayer(files, loop=True, speed=speed).start()

    # Số thứ tự và khung hình mới nhất.
    def get(self) -> tuple[int, np.ndarray | None]:
        seq, frame, _ = self.player.latest()
        return seq, frame

    # Tên video kèm nhãn tư thế chuẩn của đoạn đang phát.
    def label(self) -> str:
        video, label = self.player.info()
        return f"{video}  truth: {label}" if label else video

    # Tên video đang phát.
    @property
    def current(self) -> str:
        return self.player.info()[0]

    # Dừng phát.
    def stop(self) -> None:
        self.player.stop()


# Chọn cách đọc nguồn: ESP32 dùng MjpegReader, video đã quay dùng RecordedVideo, còn lại dùng OpenCV.
def open_source(source: str, speed: float, finder=None, reader: str = "auto"):
    if finder is not None:
        return LatestFrame(finder) if reader == "opencv" else MjpegReader(finder)
    path = Path(source)
    if not path.is_absolute() and not path.exists():
        path = EDGE_DIR / source
    if path.exists():
        return RecordedVideo(path, speed)
    if source.startswith("http") and reader != "opencv":
        return MjpegReader(source)
    return LatestFrame(int(source) if source.isdigit() else source)
