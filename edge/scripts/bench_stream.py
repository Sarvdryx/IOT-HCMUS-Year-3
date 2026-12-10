"""Benchmark of the live video path: ESP32-CAM -> edge worker (live_posture.py) -> relay -> viewers.

No board is needed: this script plays a fake ESP32-CAM that speaks exactly like
firmware/app_httpd.cpp (multipart MJPEG over HTTP/1.1 chunked encoding, 3 chunks per frame),
starts the REAL worker (scripts/live_posture.py --headless --no-post) on it, and connects
N viewers to the worker's relay, like browser tabs on the Live page.

Every frame carries its number as a 12-bit barcode in the image, so a viewer knows which
camera frame it got, even after the worker re-encodes it. Measured per viewer:
    latency   camera sent the frame -> viewer received it (ms, p50 / p95)
    fps       frames the viewer received per second
    gap       time between two received frames (p95 / max = stutter)
    identical share of received frames byte-identical to what the board sent
    psnr      quality of received frames against the board's JPEG (dB, inf = identical)
and for the worker: AI fps (from its log) and CPU use.

    python scripts/bench_stream.py --reader opencv --size qvga --quality 20     # firmware before
    python scripts/bench_stream.py --reader mjpeg  --size vga  --quality 12     # after
    python scripts/bench_stream.py ... --outage 2       # the board drops the link for 2 s mid-run
    python scripts/bench_stream.py ... --jitter 40      # Wi-Fi jitter: each frame 0..40 ms late

Results go to stdout and, with --json, to a file (one object per run).
"""

from __future__ import annotations

import argparse
import ctypes
import json
import math
import random
import re
import socket
import statistics
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

EDGE_DIR = Path(__file__).resolve().parents[1]
BOUNDARY = "123456789000000000000987654321"
SIZES = {"qvga": (320, 240), "cif": (400, 296), "vga": (640, 480), "svga": (800, 600)}
BITS = 12
CELL = 0.05                               # barcode cell = 5% of the image width


# ---------------------------------------------------------------- frames with a barcode
def person_images(path: Path, w: int, h: int, n: int = 32) -> list[np.ndarray]:
    """Upper body of a real person (so MediaPipe runs its landmark model, not only the detector),
    swaying a little from frame to frame like someone sitting at a desk."""
    src = cv2.imread(str(path))
    if src is None:
        sys.exit(f"cannot read {path}")
    H, W = src.shape[:2]
    out = []
    for i in range(n):
        dx = int(0.03 * W * math.sin(i / n * 2 * math.pi))
        dy = int(0.02 * H * math.cos(i / n * 2 * math.pi))
        cw = int(W * 0.5)
        ch = int(cw * h / w)
        x0 = max(0, min(W - cw, int(W * 0.25) + dx))
        y0 = max(0, min(H - ch, int(H * 0.27) + dy))
        out.append(cv2.resize(src[y0:y0 + ch, x0:x0 + cw], (w, h), interpolation=cv2.INTER_AREA))
    return out


def base_images(w: int, h: int, n: int = 32) -> list[np.ndarray]:
    """Desk-camera-like content: soft gradients, a few shapes and sensor noise (JPEG size close
    to a real OV2640 frame at the same quality)."""
    rng = np.random.default_rng(7)
    out = []
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for i in range(n):
        img = np.zeros((h, w, 3), np.float32)
        for c in range(3):
            img[..., c] = 90 + 50 * np.sin(xx / w * 3 + i * 0.2 + c) + 40 * np.cos(yy / h * 2 + c)
        cx, cy = int(w * (0.45 + 0.05 * math.sin(i / 5))), int(h * 0.45)
        cv2.circle(img, (cx, cy), h // 7, (170, 150, 140), -1)                         # head
        cv2.ellipse(img, (cx, int(h * 0.9)), (w // 4, h // 3), 0, 180, 360, (60, 70, 90), -1)  # body
        cv2.rectangle(img, (int(w * 0.05), int(h * 0.6)), (int(w * 0.25), int(h * 0.95)), (40, 40, 40), -1)
        img += rng.normal(0, 6, img.shape)
        out.append(np.clip(img, 0, 255).astype(np.uint8))
    return out


def stamp(img: np.ndarray, n: int) -> np.ndarray:
    img = img.copy()
    h, w = img.shape[:2]
    c = max(8, int(w * CELL))
    for b in range(BITS):
        on = (n >> b) & 1
        x0 = b * c
        img[0:c, x0:x0 + c] = 255 if on else 0
    return img


def read_stamp(img: np.ndarray) -> int:
    h, w = img.shape[:2]
    c = max(8, int(w * CELL))
    gray = cv2.cvtColor(img[0:c, 0:BITS * c], cv2.COLOR_BGR2GRAY)
    n = 0
    for b in range(BITS):
        if gray[c // 4:3 * c // 4, b * c + c // 4:b * c + 3 * c // 4].mean() > 127:
            n |= 1 << b
    return n


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape:
        b = cv2.resize(b, (a.shape[1], a.shape[0]))
    mse = float(np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2))
    return float("inf") if mse == 0 else 10 * math.log10(255 ** 2 / mse)


# ---------------------------------------------------------------- fake ESP32-CAM
class FakeBoard:
    def __init__(self, size: tuple[int, int], quality: int, fps: float, jitter_ms: float,
                 person: Path | None = None):
        self.w, self.h = size
        self.quality, self.period, self.jitter = quality, 1.0 / fps, jitter_ms / 1000
        self.bases = person_images(person, self.w, self.h) if person else base_images(self.w, self.h)
        self.sent: dict[int, tuple[float, bytes]] = {}     # frame no -> (send time, jpeg)
        self.lock = threading.Lock()
        self.n = 0
        self.down_until = 0.0
        self.clients = 0
        self.jpeg_sizes: list[int] = []
        self.done = threading.Event()
        self.kill = threading.Event()            # set -> drop current connections (outage)
        self.hang = threading.Event()            # set -> current connections go silent, never close
                                                 # (board reset by a brown-out: no FIN reaches the PC)

    def next_jpeg(self) -> tuple[int, bytes]:
        with self.lock:
            self.n += 1
            n = self.n % (1 << BITS)
        img = stamp(self.bases[self.n % len(self.bases)], n)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        return n, buf.tobytes()

    def handler(self):
        board = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def chunk(self, data: bytes) -> None:
                self.wfile.write(f"{len(data):X}\r\n".encode() + data + b"\r\n")

            def do_GET(self):
                if time.monotonic() < board.down_until:   # board rebooting: refuse
                    self.close_connection = True
                    self.send_error(503)
                    return
                self.send_response(200)
                self.send_header("Content-Type", f"multipart/x-mixed-replace;boundary={BOUNDARY}")
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                board.clients += 1
                next_t = time.perf_counter()
                try:
                    while not board.kill.is_set():
                        if board.hang.is_set():
                            while not board.done.is_set():
                                time.sleep(0.1)
                            return
                        n, jpeg = board.next_jpeg()
                        if board.jitter:
                            time.sleep(random.uniform(0, board.jitter))
                        t = time.perf_counter()
                        with board.lock:
                            board.sent[n] = (t, jpeg)
                            board.jpeg_sizes.append(len(jpeg))
                        # same 3 chunks per frame as app_httpd.cpp stream_handler
                        self.chunk(f"\r\n--{BOUNDARY}\r\n".encode())
                        self.chunk(f"Content-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n"
                                   f"X-Timestamp: 0.000000\r\n\r\n".encode())
                        self.chunk(jpeg)
                        self.wfile.flush()
                        next_t = max(next_t + board.period, time.perf_counter() - board.period)
                        while (left := next_t - time.perf_counter()) > 0:     # Windows sleep is coarse
                            time.sleep(left - 0.002 if left > 0.003 else 0)
                except OSError:
                    pass
                finally:
                    board.clients -= 1

        return H


# ---------------------------------------------------------------- viewer (browser tab)
class Viewer:
    def __init__(self, url: str, board: FakeBoard, ref_cache: dict):
        self.url, self.board, self.ref_cache = url, board, ref_cache
        self.recv: list[tuple[float, int]] = []
        self.lat: list[float] = []
        self.same: list[bool] = []          # received bytes == the board's bytes, per frame
        self.psnrs: list[float] = []
        self.first_frame_at: float | None = None
        self.connect_at = 0.0
        self.running = True
        self.reconnects = 0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        host, port = re.match(r"http://([^:/]+):(\d+)", self.url).groups()
        while self.running:
            try:
                self._session(host, int(port))
            except OSError:
                pass
            if self.running:
                self.reconnects += 1
                time.sleep(0.5)                       # a browser <img> retries (our page does now)

    def _session(self, host: str, port: int) -> None:
        self.connect_at = time.perf_counter()
        s = socket.create_connection((host, port), timeout=5)
        s.sendall(b"GET /stream HTTP/1.1\r\nHost: x\r\n\r\n")
        buf = b""
        while b"\r\n\r\n" not in buf:
            d = s.recv(65536)
            if not d:
                return
            buf += d
        buf = buf.split(b"\r\n\r\n", 1)[1]
        while self.running:
            m = re.search(rb"Content-Length: (\d+)\r\n\r\n", buf)
            if not m:
                d = s.recv(65536)
                if not d:
                    return
                buf += d
                continue
            n = int(m.group(1))
            start = m.end()
            while len(buf) < start + n:
                d = s.recv(262144)
                if not d:
                    return
                buf += d
            jpeg, buf = buf[start:start + n], buf[start + n:]
            t = time.perf_counter()
            img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            no = read_stamp(img)
            sent = self.board.sent.get(no)
            if sent is None:
                continue
            if self.first_frame_at is None:
                self.first_frame_at = t
            self.recv.append((t, no))
            self.lat.append((t - sent[0]) * 1000)
            self.same.append(jpeg == sent[1])
            if jpeg == sent[1]:
                self.psnrs.append(float("inf"))
            elif len(self.psnrs) < 200:
                ref = cv2.imdecode(np.frombuffer(sent[1], np.uint8), cv2.IMREAD_COLOR)
                self.psnrs.append(psnr(ref, img))


# ---------------------------------------------------------------- worker CPU (Windows / POSIX)
def _win_children(pid: int) -> list[int]:
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}').ProcessId"],
                         capture_output=True, text=True).stdout
    return [int(x) for x in out.split() if x.isdigit()]


def _win_cpu(pid: int) -> float:
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
    h = k32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return 0.0
    ft = [ctypes.c_ulonglong() for _ in range(4)]
    ok = k32.GetProcessTimes(ctypes.c_void_p(h), *[ctypes.byref(f) for f in ft])
    k32.CloseHandle(ctypes.c_void_p(h))
    return (ft[2].value + ft[3].value) / 1e7 if ok else 0.0


_pids: dict[int, list[int]] = {}


def limit_cpus(proc: subprocess.Popen, n: int) -> None:
    """Pin the worker to n logical CPUs: a weaker laptop on this machine."""
    mask = (1 << n) - 1
    if sys.platform == "win32":
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        for pid in _pids.setdefault(proc.pid, [proc.pid] + _win_children(proc.pid)):
            h = k32.OpenProcess(0x0200 | 0x1000, False, pid)     # SET_INFORMATION | QUERY_LIMITED
            if h:
                k32.SetProcessAffinityMask(ctypes.c_void_p(h), mask)
                k32.CloseHandle(ctypes.c_void_p(h))
    else:
        import os
        os.sched_setaffinity(proc.pid, set(range(n)))


def cpu_seconds(proc: subprocess.Popen) -> float | None:
    if sys.platform == "win32":
        pids = _pids.setdefault(proc.pid, [proc.pid] + _win_children(proc.pid))
        return sum(_win_cpu(p) for p in pids)
    try:
        with open(f"/proc/{proc.pid}/stat") as f:
            parts = f.read().split()
        return (int(parts[13]) + int(parts[14])) / 100
    except OSError:
        return None


def pct(xs: list[float], p: float) -> float:
    if not xs:
        return float("nan")
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run(args) -> dict:
    size = SIZES[args.size]
    board = FakeBoard(size, args.quality, args.fps, args.jitter, args.person)
    cam_port, relay_port = free_port(), free_port()

    class _Srv(ThreadingHTTPServer):
        daemon_threads = True

    srv = _Srv(("127.0.0.1", cam_port), board.handler())
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    wdir = args.worker_dir or EDGE_DIR
    cmd = [sys.executable, "-u", str(wdir / "scripts" / "live_posture.py"), "--headless", "--no-post",
           "--source", f"http://127.0.0.1:{cam_port}/stream", "--serve", str(relay_port)]
    if args.reader:
        cmd += ["--reader", args.reader]
    if args.ai_fps is not None:
        cmd += ["--ai-fps", str(args.ai_fps)]
    if args.model:
        cmd += ["--model", args.model]
    proc = subprocess.Popen(cmd, cwd=EDGE_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    log: list[str] = []
    threading.Thread(target=lambda: [log.append(line.rstrip()) for line in proc.stdout], daemon=True).start()

    # wait for the relay
    t0 = time.monotonic()
    while time.monotonic() - t0 < 60:
        try:
            socket.create_connection(("127.0.0.1", relay_port), timeout=0.5).close()
            break
        except OSError:
            time.sleep(0.2)
    if args.cpus:
        limit_cpus(proc, args.cpus)
    time.sleep(args.warmup)
    cpu0, wall0 = cpu_seconds(proc), time.perf_counter()
    viewers = [Viewer(f"http://127.0.0.1:{relay_port}/stream", board, {}) for _ in range(args.viewers)]

    outage_at = outage_end = None
    if args.outage or args.hang:
        time.sleep(args.duration / 2)
        outage_at = time.perf_counter()
        gone = args.outage or args.hang
        board.down_until = time.monotonic() + gone
        (board.hang if args.hang else board.kill).set()
        time.sleep(0.05)
        board.kill.clear()
        time.sleep(gone - 0.05)
        board.hang.clear()
        outage_end = time.perf_counter()
        time.sleep(args.duration / 2)
    else:
        time.sleep(args.duration)
    wall_end = time.perf_counter()
    wall = wall_end - wall0
    cpu1 = cpu_seconds(proc)
    for v in viewers:
        v.running = False
    with board.lock:
        sent = sum(1 for t, _ in board.sent.values() if wall0 <= t <= wall_end)
    for v in viewers:                       # only what arrived inside the measuring window
        keep = [i for i, (t, _) in enumerate(v.recv) if wall0 <= t <= wall_end]
        v.recv = [v.recv[i] for i in keep]
        v.lat = [v.lat[i] for i in keep]
        v.same = [v.same[i] for i in keep]
    proc.terminate()
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        proc.kill()
    board.done.set()
    srv.shutdown()

    ai_fps = [float(m.group(1)) for line in log
              if (m := re.search(r"(\d+(?:\.\d+)?) fps, (?:good|bad|slumped|no_person|unknown)", line))]
    res = {
        "reader": args.reader or "default", "model": args.model or "lite",
        "content": "person" if args.person else "synthetic", "ai_cap": args.ai_fps, "cpus": args.cpus or "all", "size": f"{size[0]}x{size[1]}", "quality": args.quality,
        "camera_fps": args.fps, "jitter_ms": args.jitter, "outage_s": args.outage, "hang_s": args.hang, "viewers": args.viewers,
        "jpeg_kb": round(statistics.mean(board.jpeg_sizes) / 1024, 1) if board.jpeg_sizes else None,
        "camera_sent_fps": round(sent / wall, 1),
        "ai_fps": round(statistics.median(ai_fps[1:] or ai_fps), 1) if ai_fps else None,
        "worker_cpu_pct": round(100 * (cpu1 - cpu0) / wall, 1) if cpu0 is not None and cpu1 is not None else None,
    }
    per = []
    for v in viewers:
        times = [t for t, _ in v.recv]
        gaps = [(b - a) * 1000 for a, b in zip(times, times[1:])]
        if outage_at is not None:      # stutter is measured outside the outage
            gaps = [g for (a, b), g in zip(zip(times, times[1:]), gaps) if not (a < outage_end + 3 and b > outage_at)]
        recover = None
        if outage_end is not None:
            # first frame the board produced after it came back (not a keep-alive copy of an old one)
            after = [t for (t, _), lat in zip(v.recv, v.lat) if t - lat / 1000 > outage_end]
            recover = round((after[0] - outage_end) * 1000) if after else None
        nos = [n for _, n in v.recv]
        per.append({
            "fps": round(len(times) / wall, 1),
            "lat_p50_ms": round(pct(v.lat, 50), 1), "lat_p95_ms": round(pct(v.lat, 95), 1),
            "gap_p95_ms": round(pct(gaps, 95), 1), "gap_max_ms": round(max(gaps), 1) if gaps else None,
            "first_frame_ms": round((v.first_frame_at - v.connect_at) * 1000) if v.first_frame_at else None,
            "identical_pct": round(100 * sum(v.same) / max(1, len(v.same)), 1),
            "psnr_db": (round(statistics.median(v.psnrs), 1) if v.psnrs and math.isfinite(statistics.median(v.psnrs))
                        else ("inf" if v.psnrs else None)),
            "stale_pct": round(100 * sum(1 for l in v.lat if l > 500) / max(1, len(v.lat)), 1),
            "dup_pct": round(100 * (len(nos) - len(set(nos))) / max(1, len(nos)), 1),
            "recover_ms": recover,
        })
    res["viewer"] = {k: (per[0][k] if len(per) == 1 else [p[k] for p in per]) for k in per[0]} if per else {}
    res["delivered_pct"] = round(100 * statistics.mean(p["fps"] for p in per) / max(0.1, res["camera_sent_fps"]), 1)
    if args.show_log:
        print("\n".join(log[-30:]))
    return res


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--reader", choices=("opencv", "mjpeg"), default=None,
                    help="worker --reader (omit for a worker without that option)")
    ap.add_argument("--size", choices=tuple(SIZES), default="qvga")
    ap.add_argument("--quality", type=int, default=20, help="ESP32 jpeg_quality 0-63 (lower = better)")
    ap.add_argument("--fps", type=float, default=25.0, help="frames per second the fake board sends")
    ap.add_argument("--viewers", type=int, default=1)
    ap.add_argument("--ai-fps", type=float, default=None, help="worker --ai-fps")
    ap.add_argument("--model", choices=("lite", "full"), default=None, help="worker --model")
    ap.add_argument("--duration", type=float, default=20.0)
    ap.add_argument("--warmup", type=float, default=4.0)
    ap.add_argument("--jitter", type=float, default=0.0, help="random 0..N ms delay before each frame")
    ap.add_argument("--outage", type=float, default=0.0, help="board drops the link for N s mid-run")
    ap.add_argument("--cpus", type=int, default=0, help="pin the worker to N logical CPUs (weaker PC)")
    ap.add_argument("--person", type=Path, default=None, help="photo of a person used as camera content")
    ap.add_argument("--hang", type=float, default=0.0,
                    help="board resets for N s mid-run without closing the link (silent hang)")
    ap.add_argument("--worker-dir", type=Path, default=None,
                    help="edge/ folder of another version of the worker (to compare before / after)")
    ap.add_argument("--json", type=Path, default=None, help="append the result to this JSON-lines file")
    ap.add_argument("--label", default="")
    ap.add_argument("--show-log", action="store_true")
    args = ap.parse_args()
    # OpenCV quality scale is 0-100 (higher = better); ESP32's is 0-63 (lower = better).
    # Map with the usual approximation: esp 10 ~ cv 90, esp 12 ~ cv 85, esp 20 ~ cv 70.
    esp_q = args.quality
    args.quality = int(max(10, min(95, 100 - esp_q * 1.5)))
    res = run(args)
    res["esp_quality"] = esp_q
    res["label"] = args.label
    print(json.dumps(res, ensure_ascii=False))
    if args.json:
        with open(args.json, "a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
