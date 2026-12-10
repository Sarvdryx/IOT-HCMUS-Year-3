"""Live posture check on the ESP32-CAM stream (edge AI worker of the website).

    python scripts/live_posture.py                 # find the ESP32-CAM, post to the local backend
    python scripts/live_posture.py --headless      # same, without the preview window (start_dev.bat)

By default (--source auto) the worker asks the backend which ESP32-CAM announced itself on
UDP 4210 (GET /edge/cameras), opens its :81/stream, reconnects when the board restarts or
changes IP, reads EDGE_TOKEN from backend/.env and re-serves the frames on this PC at
:81/stream, because the board serves only one viewer at a time. The website shows that relay.

Other sources, for tests:
    python scripts/live_posture.py --source http://192.168.1.88:81/stream
    python scripts/live_posture.py --source 0 --no-post                 # laptop webcam, preview only
    python scripts/live_posture.py --demo                          # 45 min sitting -> 30 s
    python scripts/live_posture.py --source datasets/raw/p01_s01_45_bright.mp4   # recorded video
    python scripts/live_posture.py --source datasets/raw                         # all videos, looped


Keys:
    C  calibrate: sit straight, hold 5 s -> baseline neck angle
    D  toggle demo mode (sitting time x90)
    R  start/stop recording features to edge/runs/live_<time>.csv
    +/-  fake distance (cm) while there is no HC-SR04 (0 = no sensor)
    Q / Esc  quit

Thresholds: report defaults, overridden by edge/runs/analysis_<model>/thresholds.json
if analyze.py has been run. The virtual LED / buzzer show what the device would do.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

# Quiet OpenCV/FFmpeg: every retry while the board is off would print several warning lines.
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.features import PoseEstimator, PostureParams, PostureStatus, draw_skeleton  # noqa: E402
from posture.mjpeg_reader import MjpegReader  # noqa: E402
from posture.mjpeg_relay import FrameRelay, lan_ip, start_relay  # noqa: E402
from posture.video_source import VideoPlayer  # noqa: E402

EDGE_DIR = Path(__file__).resolve().parents[1]
LED_BGR = {"green": (105, 150, 5), "yellow": (0, 200, 250), "red": (38, 38, 220), "off": (90, 90, 90)}
CALIB_S = 5.0
BUZZER_TEST_S = 2.0                   # "Thử còi" on the Live page: beep this long
DEFAULT_POST = "http://127.0.0.1:8000/api/v1/edge/state"
STALL_S = 3.0           # no frame for this long -> reopen the stream (board restarted, Wi-Fi dropped)
FIND_EVERY_S = 3.0      # how often --source auto asks the backend for cameras
ESP32_STREAM_PORT = 81  # firmware/app_httpd.cpp: web server 80, stream server 80 + 1
ESP32_API_PORT = 8080   # firmware/Config.h WIFI_API_PORT (Basic auth: /status, /wifi, /servo)
SCAN_AFTER_S = 10.0     # no UDP announcement for this long -> look for the board on the LAN
SCAN_EVERY_S = 30.0     # at most one LAN scan (or alive check of a scanned board) per this period


def read_backend_env(name: str) -> str | None:
    """`name` from the environment, else from backend/.env (written by tools/make_dev_env.py)."""
    if os.environ.get(name):
        return os.environ[name]
    env = EDGE_DIR.parent / "backend" / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip().strip('"').strip("'")
    return None


def read_edge_token() -> str | None:
    return read_backend_env("EDGE_TOKEN")


def open_capture(source: int | str) -> cv2.VideoCapture:
    """Open a webcam index or a stream URL; network streams get short timeouts so a dead board
    does not block for 30 s."""
    if isinstance(source, str) and source.startswith("http") and hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
        # no retry without timeouts: a board busy with another viewer would block it for minutes
        return cv2.VideoCapture(source, cv2.CAP_FFMPEG, [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                                                        cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
    return cv2.VideoCapture(source)


_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # LAN devices: never via a proxy


def _port_open(ip: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def _is_esp32_api(ip: str, timeout: float = 1.5) -> bool:
    """The team firmware answers /status on :8080 with 401 + Basic auth (requireAdmin)."""
    try:
        _direct.open(f"http://{ip}:{ESP32_API_PORT}/status", timeout=timeout)
    except urllib.error.HTTPError as exc:
        return exc.code == 401 and "basic" in (exc.headers.get("WWW-Authenticate") or "").lower()
    except (urllib.error.URLError, OSError):
        return False
    return False


def scan_for_esp32(prefix: str | None = None, timeout: float = 0.5) -> list[str]:
    """IPs on this PC's /24 with the ESP32-CAM stream port open and the firmware's API on 8080.

    Fallback when the board's UDP broadcasts never reach this PC (router filtering broadcasts,
    firewall): about 2 s for 254 addresses."""
    skip = set()
    if prefix is None:
        me = lan_ip()
        if me.startswith("127."):
            return []
        prefix, skip = me.rsplit(".", 1)[0], {me}
    hosts = [f"{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" not in skip]
    with ThreadPoolExecutor(max_workers=64) as pool:
        open_ = list(pool.map(lambda h: _port_open(h, ESP32_STREAM_PORT, timeout), hosts))
    return [h for h, ok in zip(hosts, open_) if ok and _is_esp32_api(h)]


class BoardOutput:
    """LED + buzzer on the ESP32-CAM, following the AI (firmware POST :8080/output, Basic auth
    admin / ESP32_API_PASSWORD). Sent when they change and every KEEPALIVE_S (the board turns
    both off after 10 s without a command). The reply carries the HC-SR04 distance."""

    KEEPALIVE_S = 3.0

    def __init__(self, password: str):
        import base64
        self._auth = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()
        self._want: tuple[str | None, str, str] = (None, "off", "off")    # (ip, led, buzzer)
        self._sent: tuple | None = None
        self._sent_at = 0.0
        self._cond = threading.Condition()
        self._said = ""
        self._pause_until = 0.0
        self.distance: float | None = None
        self.distance_at = 0.0
        self.ok_at = 0.0                  # last time the board accepted a command
        threading.Thread(target=self._run, daemon=True).start()

    def _say(self, msg: str) -> None:
        if msg != self._said:
            print(f"[{datetime.now():%H:%M:%S}] {msg}")
            self._said = msg

    def set(self, ip: str | None, led: str, buzzer: str) -> None:
        with self._cond:
            if (ip, led, buzzer) != self._want:
                self._want = (ip, led, buzzer)
                self._cond.notify()

    def reachable(self, max_age: float = 10.0) -> bool:
        """The board answered /output lately: its LED and buzzer follow the AI."""
        return time.monotonic() - self.ok_at < max_age

    def fresh_distance(self, max_age: float = 2.0) -> float | None:
        return self.distance if time.monotonic() - self.distance_at < max_age else None

    def _run(self) -> None:
        while True:
            with self._cond:
                self._cond.wait(0.5)
                want = self._want
            ip, led, buzzer = want
            now = time.monotonic()
            if ip is None or now < self._pause_until:
                continue
            if want == self._sent and now - self._sent_at < self.KEEPALIVE_S:
                continue
            body = urllib.parse.urlencode({"led": led, "buzzer": buzzer}).encode()
            req = urllib.request.Request(f"http://{ip}:{ESP32_API_PORT}/output", data=body, method="POST",
                                         headers={"Authorization": self._auth})
            try:
                with _direct.open(req, timeout=2) as resp:
                    info = json.loads(resp.read() or b"{}")
                self._sent, self._sent_at = want, now
                self.ok_at = now
                dist = info.get("distance_cm")
                self.distance = float(dist) if isinstance(dist, (int, float)) else None
                self.distance_at = now
                self._say(f"Board LED {led}, buzzer {buzzer}")
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    self._say("The ESP32-CAM firmware has no /output yet: flash firmware/ to drive its LED "
                              "and buzzer (retry in 30 s)")
                    self._pause_until = now + 30
                elif exc.code == 401:
                    self._say("ESP32-CAM refused ESP32_API_PASSWORD (backend/.env must equal "
                              "CONFIG_PASSWORD in firmware/Config.h); retry in 30 s")
                    self._pause_until = now + 30
                else:
                    self._say(f"POST /output on the ESP32-CAM failed: HTTP {exc.code}")
            except (urllib.error.URLError, OSError, ValueError) as exc:
                self._say(f"Cannot reach the ESP32-CAM API at {ip}:{ESP32_API_PORT} ({exc})")


def board_ip(source) -> str | None:
    """Host of an ESP32-CAM stream URL (http://<ip>:81/stream), else None."""
    if isinstance(source, str) and source.startswith("http") and source.rstrip("/").endswith("/stream"):
        host = source.split("//", 1)[1].split("/", 1)[0].split(":")[0]
        return None if host in ("127.0.0.1", "localhost") else host
    return None


class CameraFinder:
    """--source auto: the ESP32-CAM the backend heard on UDP 4210 (GET /edge/cameras); if none
    is heard for SCAN_AFTER_S, the board is looked for directly on the LAN (scan_for_esp32)."""

    def __init__(self, cameras_url: str, token: str):
        self.url, self.token = cameras_url, token
        self.camera_id: str | None = None
        self.stream: str | None = None
        self.via_scan = False
        self.healthy = lambda: False      # set by main(): frames are arriving from the current stream
        self._said = ""
        threading.Thread(target=self._run, daemon=True).start()

    def _say(self, msg: str) -> None:
        if msg != self._said:
            print(f"[{datetime.now():%H:%M:%S}] {msg}")
            self._said = msg

    def _announced(self) -> list[dict]:
        """STA cameras the backend heard on UDP (empty if none or if the backend is unreachable)."""
        try:
            req = urllib.request.Request(self.url, headers={"X-Edge-Token": self.token})
            with urllib.request.urlopen(req, timeout=3) as resp:
                info = json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            self._say(f"GET {self.url} failed: HTTP {exc.code}" + (" (wrong EDGE_TOKEN?)" if exc.code == 401 else ""))
            return []
        except (urllib.error.URLError, OSError, ValueError) as exc:
            self._say(f"Backend not reachable at {self.url} ({exc}); is it running?")
            return []
        if not info.get("listening"):
            self._say(f"Backend is not listening on UDP {info.get('port')}: {info.get('error') or ''}")
        return [c for c in info.get("cameras", []) if c.get("mode") == "STA"]

    def _use(self, camera_id: str, ip: str, via_scan: bool, note: str = "") -> None:
        stream = f"http://{ip}:{ESP32_STREAM_PORT}/stream"
        if stream != self.stream:
            self._say(f"ESP32-CAM {camera_id} at {ip}{note}")
        self.camera_id, self.stream, self.via_scan = camera_id, stream, via_scan

    def _run(self) -> None:
        silent_since = time.monotonic()      # since when no UDP announcement was heard
        next_scan = 0.0
        while True:
            cams = self._announced()
            now = time.monotonic()
            if cams:
                silent_since = now
                cam = next((c for c in cams if c["id"] == self.camera_id), cams[0])
                self._use(cam["id"], cam["ip"], False,
                          f" ({len(cams)} cameras, using the first)" if len(cams) > 1 else "")
            elif now - silent_since < SCAN_AFTER_S:
                if self.stream is None:
                    self._say("Waiting for an ESP32-CAM on the Wi-Fi (it announces itself every 5 s) ...")
            elif now >= next_scan:
                next_scan = now + SCAN_EVERY_S
                ip = self.stream.split("//")[1].split(":")[0] if self.stream else None
                if ip and (self.healthy() or _port_open(ip, ESP32_STREAM_PORT, 2.0)):
                    pass                                         # current board still there
                else:
                    self._say("No UDP announcement from an ESP32-CAM (router or firewall drops it); "
                              "looking for it on the LAN ...")
                    found = scan_for_esp32()
                    if found:
                        self._use(f"ip-{found[0]}", found[0], True, " (found on the LAN, not via UDP)")
                    else:
                        self._say("No ESP32-CAM found on this network; is it on the same Wi-Fi? "
                                  f"Next try in {SCAN_EVERY_S:.0f} s")
            time.sleep(FIND_EVERY_S)

    def __call__(self) -> str | None:
        return self.stream


class LatestFrame:
    """Read frames in a thread and keep only the newest (an MJPEG stream must not lag).

    `source` is a webcam index / URL, or a callable returning the current URL (None = not known
    yet). The stream is reopened when it stalls or when the callable returns another URL, so the
    worker survives a board restart or a Wi-Fi change.
    """

    def __init__(self, source):
        self._source_fn = source if callable(source) else (lambda: source)
        self.current: int | str | None = None
        self.frame: np.ndarray | None = None
        self.seq = 0
        self.last_frame_at = 0.0
        self.running = True
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        cap = None
        last_frame = 0.0
        warned = None
        while self.running:
            want = self._source_fn()
            if cap is None or want != self.current:
                if cap is not None:
                    cap.release()
                    print(f"[{datetime.now():%H:%M:%S}] Camera source changed -> {want}")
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

    def get(self) -> tuple[int, np.ndarray | None]:
        with self.lock:
            return self.seq, self.frame

    def label(self) -> str:
        return ""

    def stop(self) -> None:
        self.running = False


class RecordedVideo:
    """A recorded session (or a folder of them) played back in real time, looped."""

    def __init__(self, path: Path, speed: float):
        files = sorted(path.glob("*.mp4")) if path.is_dir() else [path]
        if not files:
            sys.exit(f"No .mp4 in {path}")
        self.player = VideoPlayer(files, loop=True, speed=speed).start()

    def get(self) -> tuple[int, np.ndarray | None]:
        seq, frame, _ = self.player.latest()
        return seq, frame

    def label(self) -> str:
        video, label = self.player.info()
        return f"{video}  truth: {label}" if label else video

    @property
    def current(self) -> str:
        return self.player.info()[0]

    def stop(self) -> None:
        self.player.stop()


def open_source(source: str, speed: float, finder: CameraFinder | None = None, reader: str = "auto"):
    """reader: "mjpeg" = posture.mjpeg_reader (ESP32 stream, JPEG bytes forwarded to the relay),
    "opencv" = cv2.VideoCapture, "auto" = mjpeg for http:// and --source auto, else opencv."""
    if finder is not None:
        return LatestFrame(finder) if reader == "opencv" else MjpegReader(finder)
    path = Path(source)
    if not path.is_absolute() and not path.exists():
        path = EDGE_DIR / source                     # allow paths relative to edge/
    if path.exists():
        return RecordedVideo(path, speed)
    if source.startswith("http") and reader != "opencv":
        return MjpegReader(source)
    return LatestFrame(int(source) if source.isdigit() else source)


KP_INDEX = {"nose": 0, "l_ear": 7, "r_ear": 8, "l_shoulder": 11, "r_shoulder": 12, "l_hip": 23, "r_hip": 24}


class StatePoster:
    """Send the newest state to the backend from a background thread (max `rate` per second)."""

    def __init__(self, url: str, token: str, rate: float = 5.0):
        self.url, self.token, self.period = url, token, 1.0 / rate
        self._payload: dict | None = None
        self._once: dict = {}                 # events that must not be lost (sos, calibration)
        self._cond = threading.Condition()
        self._last_error = ""
        self.sent = 0
        self.config: dict | None = None       # backend settings from the last reply (EdgeConfig)
        threading.Thread(target=self._run, daemon=True).start()

    def offer(self, payload: dict) -> None:
        with self._cond:
            self._payload = payload
            self._cond.notify()

    def attach_once(self, key: str, value) -> None:
        """Add a field to the next payload that actually reaches the backend."""
        with self._cond:
            self._once[key] = value

    def _run(self) -> None:
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._payload is not None)
                payload, self._payload = self._payload, None
                once = dict(self._once)
            req = urllib.request.Request(self.url, data=json.dumps({**payload, **once}).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "X-Edge-Token": self.token})
            try:
                with urllib.request.urlopen(req, timeout=2) as resp:
                    body = resp.read()
                with self._cond:
                    for k in once:
                        self._once.pop(k, None)
                try:
                    self.config = json.loads(body) if body else None
                except ValueError:
                    pass
                self.sent += 1
                if self._last_error:
                    print("Backend reachable again")
                    self._last_error = ""
            except (urllib.error.URLError, OSError) as exc:
                msg = str(exc)
                if isinstance(exc, urllib.error.HTTPError):
                    msg = f"HTTP {exc.code}: {exc.read()[:200]!r}"
                if msg != self._last_error:
                    print(f"POST {self.url} failed: {msg}")
                    self._last_error = msg
            time.sleep(self.period)


def state_payload(r, d, params: PostureParams, distance: float, fps: float, source: str, truth: str,
                  device: str = "edge-1", relay_port: int | None = None, board_ok: bool = False,
                  camera_fps: float = 0.0) -> dict:
    kps = {}
    if r.landmarks:
        for name, i in KP_INDEX.items():
            x, y, vis = r.landmarks[i]
            kps[name] = {"x": round(min(max(x, -1), 2), 4), "y": round(min(max(y, -1), 2), 4),
                         "v": round(min(max(vis, 0), 1), 3)}
    rnd = lambda v, n=2: None if v is None else round(v, n)  # noqa: E731
    return {
        # head on the desk: the camera lost the face, the engine still knows the user slumped.
        # face at the lens (close_up): sitting too close counts as bad posture, not as away / slumped
        "status": "slumped" if d.hidden_slump else "bad" if d.close_up else r.status.value,
        "close_up": d.close_up, "neck_angle_deg": rnd(r.neck_angle_deg, 1), "ear_in_frame": r.ear_in_frame,
        "shoulder_tilt_deg": rnd(r.shoulder_tilt_deg, 1), "nose_rel": rnd(r.nose_rel, 3),
        "shoulder_width": rnd(r.shoulder_width, 3), "brightness": round(min(max(r.brightness, 0), 255), 1),
        "confidence": round(min(max(r.confidence, 0), 1), 3), "distance_cm": distance or None,
        "led": d.led, "buzzer": d.buzzer, "active_alerts": d.active, "sitting_s": round(d.sitting_s, 1),
        "calibrated": params.calibrated, "neck_limit_deg": round(params.neck_limit(), 1),
        "nose_limit": round(params.nose_limit(), 3), "keypoints": kps,
        "inference_ms": round(r.inference_ms, 1), "fps": round(fps, 1), "camera_fps": round(camera_fps, 1),
        "source": source[:200],
        "truth_label": truth[:100], "device_key": device, "relay_port": relay_port,
        "board_output": board_ok,
    }


CONFIG_TO_PARAMS = ("neck_max_deg", "neck_delta_deg", "nose_rel_max", "nose_delta")
CONFIG_TO_ENGINE = ("bad_hold_s", "too_close_cm", "sit_max_min", "buzzer_after_s", "slump_sos_s", "dark_brightness")


def apply_config(cfg: dict, params: PostureParams, engine: AlertEngine, keep_baseline: bool) -> None:
    """Settings chosen by the device owner on the website (Settings page) -> this worker."""
    for k in CONFIG_TO_PARAMS:
        if k in cfg:
            setattr(params, k, float(cfg[k]))
    for k in CONFIG_TO_ENGINE:
        if k in cfg:
            setattr(engine.th, k, float(cfg[k]))
    engine.buzzer_enabled = bool(cfg.get("buzzer_enabled", True))
    engine.speed = 90.0 if cfg.get("demo_mode") else 1.0
    if not keep_baseline:
        params.baseline_neck_deg = cfg.get("baseline_neck_deg")
        params.baseline_nose_rel = cfg.get("baseline_nose_rel")


def load_params(model: str) -> PostureParams:
    p = PostureParams()
    path = EDGE_DIR / "runs" / f"analysis_{model}" / "thresholds.json"
    if path.exists():
        t = json.loads(path.read_text(encoding="utf-8"))
        p.neck_max_deg = t.get("neck_max_deg_uncalibrated", p.neck_max_deg)
        p.neck_delta_deg = t.get("neck_delta_deg_calibrated", p.neck_delta_deg)
        p.nose_rel_max = t.get("nose_rel_max_uncalibrated", p.nose_rel_max)
        p.nose_delta = t.get("nose_delta_calibrated", p.nose_delta)
        p.min_confidence = t.get("min_confidence", p.min_confidence)
        print(f"Thresholds from {path.relative_to(EDGE_DIR)}")
    return p


def put(img: np.ndarray, text: str, y: int, color=(255, 255, 255), scale: float = 0.5) -> None:
    cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="auto",
                    help="auto (ESP32-CAM found by the backend), webcam index, stream URL, .mp4 or folder")
    ap.add_argument("--speed", type=float, default=1.0, help="playback speed for recorded video")
    ap.add_argument("--model", choices=("lite", "full"), default="lite")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--post", default=DEFAULT_POST, help=f"backend URL of POST /edge/state (default {DEFAULT_POST})")
    ap.add_argument("--no-post", action="store_true", help="do not send anything to the backend (preview only)")
    ap.add_argument("--token", default=None, help="EDGE_TOKEN of the backend (default: from backend/.env)")
    ap.add_argument("--headless", action="store_true", help="no preview window (edge worker)")
    ap.add_argument("--device", default="edge-1", help="device name sent to the backend (one per camera)")
    ap.add_argument("--serve", type=int, default=None, metavar="PORT",
                    help="re-serve the camera at http://<this PC>:PORT/stream for the website "
                         "(default 81 for auto / stream URLs, 0 = off)")
    ap.add_argument("--calibrate-at-start", action="store_true",
                    help="calibrate on the first 5 s (sit straight, or a video that starts with GOOD)")
    ap.add_argument("--no-board-output", action="store_true",
                    help="do not drive the LED / buzzer of the ESP32-CAM (POST :8080/output)")
    ap.add_argument("--ignore-distance", action="store_true",
                    help="ignore the HC-SR04 distance reported by the board (no 'too close' alert)")
    ap.add_argument("--reader", choices=("auto", "mjpeg", "opencv"), default="auto",
                    help="how to read a stream URL: mjpeg (default for ESP32: video forwarded untouched "
                         "at the camera's frame rate) or opencv (old path, every frame decoded)")
    ap.add_argument("--ai-fps", type=float, default=15.0,
                    help="analyse at most this many frames per second (0 = every frame). The website "
                         "video keeps the camera's frame rate; posture does not change faster than this")
    args = ap.parse_args()
    if args.no_post:
        args.post = None
    if args.post and not args.token:
        args.token = read_edge_token()
        if not args.token:
            ap.error("no EDGE_TOKEN: pass --token, set EDGE_TOKEN or create backend/.env (tools/make_dev_env.py)")
    network = args.source == "auto" or args.source.startswith("http")
    if args.serve is None:
        args.serve = 81 if network else 0
    finder = None
    if args.source == "auto":
        if not args.post:
            ap.error("--source auto asks the backend for the camera; it needs --post (not --no-post)")
        finder = CameraFinder(args.post.rsplit("/edge/state", 1)[0] + "/edge/cameras", args.token)

    params = load_params(args.model)
    est = PoseEstimator(params, variant=args.model)
    engine = AlertEngine(Thresholds(), speed=90.0 if args.demo else 1.0)
    reader = open_source(args.source, args.speed, finder, args.reader)
    if finder is not None:
        finder.healthy = lambda: time.monotonic() - reader.last_frame_at < 10
    relay = server = None
    passthrough = isinstance(reader, MjpegReader)       # relay gets the camera's JPEG bytes directly
    if args.serve:
        relay = FrameRelay()
        if passthrough:
            reader.on_jpeg = relay.publish_jpeg
        try:
            server = start_relay(relay, args.serve, str(args.source))
        except OSError as exc:
            reader.stop()
            sys.exit(f"Cannot serve on port {args.serve}: {exc} (another live_posture.py still running? stop_dev.bat)")
        print(f"Relay: http://127.0.0.1:{args.serve}/stream (this PC), "
              f"http://{lan_ip()}:{args.serve}/stream (LAN); the Live page opens it by itself")
    distance = 0.0                      # 0 = no sensor; +/- keys fake one in the preview window
    board = None
    if not args.no_board_output and (args.source == "auto" or board_ip(args.source)):
        password = read_backend_env("ESP32_API_PASSWORD")
        if password:
            board = BoardOutput(password)
        else:
            print("ESP32_API_PASSWORD is not set (backend/.env): the board's LED and buzzer are not driven")
    calib: dict[str, list[float]] | None = None
    calib_until = 0.0
    rec_writer = rec_file = None
    last_seq = -1
    last_pub = -1                     # last frame given to the relay (webcam / video sources)
    fps_t = deque(maxlen=30)
    ai_period = 1.0 / args.ai_fps if args.ai_fps > 0 else 0.0
    next_ai = 0.0
    cam_frames0, cam_t0, camera_fps = 0, time.monotonic(), 0.0
    t_start = time.monotonic()
    poster = StatePoster(args.post, args.token) if args.post else None
    calib_pending = args.calibrate_at_start
    calib_id = 0                      # 0 = started here (key C / --calibrate-at-start), > 0 = asked by the website
    last_calib_req = None             # first reply only records the current id (no stale request replay)
    last_buzz_req = None              # same for "test buzzer" requests
    buzz_test_until = 0.0
    applied_cfg: str | None = None
    cal_done_at = -1e9
    last_status_print = 0.0

    print(__doc__.split("Keys:")[1].split("Thresholds:")[0])
    try:
        while True:
            if ai_period and time.monotonic() < next_ai:
                # AI rate cap: frames in between are not analysed (an ESP32 stream is not even decoded);
                # the website video still gets every camera frame
                if relay and not passthrough:
                    pub_seq, pub_frame = reader.get()
                    if pub_frame is not None and pub_seq != last_pub:
                        relay.publish(pub_frame)
                        last_pub = pub_seq
                if args.headless:
                    time.sleep(max(0.0, min(0.005, next_ai - time.monotonic())))
                elif cv2.waitKey(5) & 0xFF in (ord("q"), 27):
                    break
                continue
            seq, frame = reader.get()
            if frame is None or seq == last_seq:
                if args.headless:
                    time.sleep(0.005)
                elif cv2.waitKey(5) & 0xFF in (ord("q"), 27):
                    break
                continue
            last_seq = seq
            if relay and not passthrough and seq != last_pub:
                relay.publish(frame)
                last_pub = seq
            now = time.monotonic()
            next_ai = max(next_ai + ai_period, now) if ai_period else 0.0
            fps_t.append(now)
            if passthrough and now - cam_t0 >= 2.0:
                camera_fps = (reader.frames - cam_frames0) / (now - cam_t0)
                cam_frames0, cam_t0 = reader.frames, now
            elif not passthrough:
                camera_fps = 0.0
            r = est.process(frame, int((now - t_start) * 1000))
            sensed = None if board is None or args.ignore_distance else board.fresh_distance()
            dist = sensed if sensed is not None else distance
            d = engine.update(now, r, dist or None)
            if board is not None:
                test_beep = now < buzz_test_until and d.buzzer == "off"
                board.set(board_ip(reader.current), d.led, "beep" if test_beep else d.buzzer)
            if calib_pending and r.status in (PostureStatus.GOOD, PostureStatus.BAD):
                calib, calib_until, calib_pending, calib_id = {"neck": [], "nose": []}, now + CALIB_S, False, 0
                print("Calibrating on the next 5 s ...")

            # settings from the website (owner of this device)
            cfg = poster.config if poster else None
            if cfg and cfg.get("owned"):
                key = json.dumps(cfg, sort_keys=True)
                if key != applied_cfg:
                    applied_cfg = key
                    apply_config(cfg, params, engine, keep_baseline=now - cal_done_at < 3 or calib is not None)
                    print(f"[{datetime.now():%H:%M:%S}] settings from website applied"
                          f" (demo {'on' if engine.speed > 1 else 'off'}, hold {engine.th.bad_hold_s:.0f}s)")
                req_id = int(cfg.get("calibrate_id") or 0)
                if last_calib_req is not None and req_id > last_calib_req and calib is None:
                    calib, calib_until, calib_id = {"neck": [], "nose": []}, now + CALIB_S, req_id
                    print(f"[{datetime.now():%H:%M:%S}] calibration requested from the website: sit straight 5 s")
                last_calib_req = req_id if last_calib_req is None else max(last_calib_req, req_id)
                buzz_id = int(cfg.get("buzzer_test_id") or 0)
                if last_buzz_req is not None and buzz_id > last_buzz_req:
                    buzz_test_until = now + BUZZER_TEST_S
                    print(f"[{datetime.now():%H:%M:%S}] buzzer test requested from the website"
                          + ("" if board is not None else " (board output is off: nothing to beep)"))
                last_buzz_req = buzz_id if last_buzz_req is None else max(last_buzz_req, buzz_id)
            fps = (len(fps_t) - 1) / (fps_t[-1] - fps_t[0]) if len(fps_t) > 1 else 0
            if poster:
                truth = reader.label()
                poster.offer(state_payload(r, d, params, dist, fps, str(reader.current or args.source),
                                           truth.split("truth: ")[-1] if "truth: " in truth else "", args.device,
                                           args.serve or None, board is not None and board.reachable(),
                                           camera_fps))
                if d.sos:
                    poster.attach_once("sos", True)

            # calibration window
            if calib is not None:
                if r.status in (PostureStatus.GOOD, PostureStatus.BAD):
                    calib["nose"].append(r.nose_rel)
                    if r.ear_in_frame and r.neck_angle_deg is not None:
                        calib["neck"].append(r.neck_angle_deg)
                if now >= calib_until:
                    ok = len(calib["nose"]) >= 5
                    if ok:
                        params.baseline_nose_rel = float(np.median(calib["nose"]))
                        params.baseline_neck_deg = (float(np.median(calib["neck"]))
                                                    if len(calib["neck"]) >= 5 else None)
                    cal_done_at = now
                    if poster:
                        poster.attach_once("calibration", {
                            "id": calib_id, "ok": ok,
                            "neck_deg": params.baseline_neck_deg if ok else None,
                            "nose_rel": params.baseline_nose_rel if ok else None})
                    if ok:
                        print(f"Calibrated ({len(calib['nose'])} frames): nose {params.baseline_nose_rel:.2f} "
                              f"-> limit {params.nose_limit():.2f}; neck "
                              + ("not visible (ear out of frame)" if params.baseline_neck_deg is None else
                                 f"{params.baseline_neck_deg:.1f} -> limit {params.neck_limit():.1f} deg"))
                    else:
                        print("Calibration failed: person not seen clearly, try again")
                    calib = None

            if rec_writer:
                rec_writer.writerow({"t_s": round(now - t_start, 3), "led": d.led, "buzzer": d.buzzer,
                                     "distance_cm": dist or "", **r.row()})

            for a in d.new_alerts:
                print(f"[{datetime.now():%H:%M:%S}] ALERT {a}")
            if d.sos:
                print(f"[{datetime.now():%H:%M:%S}] SOS would be sent now")
            if args.headless:
                if now - last_status_print > 10:
                    last_status_print = now
                    board_cm = board.fresh_distance() if board is not None else None
                    cam = f"camera {camera_fps:.0f} fps, " if passthrough else ""
                    print(f"[{datetime.now():%H:%M:%S}] {cam}{fps:.0f} fps, {r.status.value}"
                          f"{' (head on desk)' if d.hidden_slump else ''}{' (too close to camera)' if d.close_up else ''}, nods/min {d.nods}, led {d.led}, "
                          f"buzzer {d.buzzer}, HC-SR04 "
                          + (f"{board_cm:.0f} cm" if board_cm is not None else "-")
                          + (" (ignored)" if args.ignore_distance else "")
                          + (f", sent {poster.sent}" if poster else "") + f"  {reader.label()}")
                continue

            # ---- draw
            scale = args.width / frame.shape[1]
            img = cv2.resize(frame, (args.width, int(frame.shape[0] * scale)))
            draw_skeleton(img, r)
            h, w = img.shape[:2]
            neck = "-" if r.neck_angle_deg is None else f"{r.neck_angle_deg:.1f}"
            tilt = "-" if r.shoulder_tilt_deg is None else f"{r.shoulder_tilt_deg:.1f}"
            st_color = {"good": (105, 150, 5), "bad": (38, 38, 220), "slumped": (38, 38, 220)}.get(
                r.status.value, (200, 200, 200))
            note = '  -> SLUMPED (face hidden)' if d.hidden_slump else '  -> TOO CLOSE' if d.close_up else ''
            put(img, f"{r.status.value.upper()}{note}", 24, (38, 38, 220) if note else st_color, 0.7)
            nose = "-" if r.nose_rel is None else f"{r.nose_rel:.2f}"
            put(img, f"neck {neck}{'' if r.ear_in_frame else ' (no ear)'} / {params.neck_limit():.0f}  "
                     f"nose {nose} / {params.nose_limit():.2f}{'  CAL' if params.calibrated else ''}", 46)
            motion = "-" if r.motion is None else f"{r.motion:.3f}"
            put(img, f"tilt {tilt} deg  conf {r.confidence:.2f}  light {r.brightness:.0f}  "
                     f"motion {motion}  nods/min {d.nods}", 66)
            dist_txt = f"  dist {dist:.0f} cm" if dist else "  dist -"
            put(img, f"sitting {d.sitting_s / 60:.1f} min{'  DEMO x90' if args.demo else ''}{dist_txt}", 86)
            put(img, f"{fps:.0f} fps  infer {r.inference_ms:.0f} ms  {reader.label()}", h - 12, (200, 200, 200), 0.45)
            if d.active:
                put(img, "alerts: " + ", ".join(d.active), 106, (80, 80, 255))
            if calib is not None:
                put(img, f"CALIBRATING... sit straight {calib_until - now:.1f}s", h // 2, (0, 255, 255), 0.7)
            if rec_writer:
                cv2.circle(img, (w - 20, h - 20), 7, (0, 0, 255), -1)
            # virtual LED + buzzer
            cv2.circle(img, (w - 30, 30), 18, LED_BGR[d.led], -1, cv2.LINE_AA)
            cv2.circle(img, (w - 30, 30), 18, (255, 255, 255), 1, cv2.LINE_AA)
            if d.buzzer != "off" and (d.buzzer == "continuous" or int(now * 4) % 2):
                cv2.putText(img, "BEEP" if d.buzzer == "beep" else "BEEP + SOS", (w - 150, 70),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)

            cv2.imshow("Posture (C calibrate, D demo, R record, +/- distance, Q quit)", img)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                calib, calib_until, calib_id = {"neck": [], "nose": []}, now + CALIB_S, 0
            elif key == ord("d"):
                args.demo = not args.demo
                engine.speed = 90.0 if args.demo else 1.0
            elif key in (ord("+"), ord("=")):
                distance = min(distance + 5, 200) if distance else 60
            elif key in (ord("-"), ord("_")):
                distance = max(distance - 5, 0)
            elif key == ord("r"):
                if rec_writer:
                    rec_file.close()
                    rec_writer = rec_file = None
                    print("Recording stopped")
                else:
                    path = EDGE_DIR / "runs" / f"live_{datetime.now():%Y%m%d_%H%M%S}.csv"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    rec_file = open(path, "w", newline="", encoding="utf-8")
                    rec_writer = csv.DictWriter(rec_file, fieldnames=[
                        "t_s", "led", "buzzer", "distance_cm", *r.row().keys()])
                    rec_writer.writeheader()
                    print(f"Recording to {path}")
    finally:
        if rec_file:
            rec_file.close()
        if relay:
            relay.stop()
            server.shutdown()
        reader.stop()
        est.close()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
