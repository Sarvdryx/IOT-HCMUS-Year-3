"""Live posture check from a webcam or the ESP32-CAM stream.

    python scripts/live_posture.py                                 # laptop webcam
    python scripts/live_posture.py --source http://192.168.1.88:81/stream
    python scripts/live_posture.py --demo                          # 45 min sitting -> 30 s
    python scripts/live_posture.py --source datasets/raw/p01_s01_45_bright.mp4   # recorded video
    python scripts/live_posture.py --source datasets/raw                         # all videos, looped

Edge worker for the website (no window, pushes the state to the backend):
    python scripts/live_posture.py --source http://127.0.0.1:81/stream --headless \
        --post http://localhost:8000/api/v1/edge/state --token <EDGE_TOKEN> --calibrate-at-start

Real ESP32-CAM: its stream server serves one viewer at a time, so let the worker keep the
only link to the board and re-serve the frames on this PC (website: camera IP = this PC):
    python scripts/live_posture.py --source http://192.168.1.88:81/stream --serve 81 \
        --post http://localhost:8000/api/v1/edge/state --token <EDGE_TOKEN>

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
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.features import PoseEstimator, PostureParams, PostureStatus, draw_skeleton  # noqa: E402
from posture.mjpeg_relay import FrameRelay, lan_ip, start_relay  # noqa: E402
from posture.video_source import VideoPlayer  # noqa: E402

EDGE_DIR = Path(__file__).resolve().parents[1]
LED_BGR = {"green": (105, 150, 5), "yellow": (0, 200, 250), "red": (38, 38, 220), "off": (90, 90, 90)}
CALIB_S = 5.0
STATUS_GIVE_UP = 20     # failed /status polls in a row before assuming a real board (no /status there)


class LatestFrame:
    """Read frames in a thread and keep only the newest (an MJPEG stream must not lag)."""

    def __init__(self, source: int | str):
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            sys.exit(f"Cannot open source {source!r}")
        self.frame: np.ndarray | None = None
        self.seq = 0
        self.running = True
        self.lock = threading.Lock()
        self._label = ""
        threading.Thread(target=self._run, daemon=True).start()
        if isinstance(source, str) and source.startswith("http") and source.rstrip("/").endswith("/stream"):
            # fake_esp32.py exposes the replayed video's ground-truth label at /status
            self._status_url = source.rstrip("/")[: -len("/stream")] + "/status"
            threading.Thread(target=self._poll_status, daemon=True).start()

    def _poll_status(self) -> None:
        # Only fake_esp32.py answers /status on the stream port. A real ESP32-CAM queues the
        # request behind the running stream (one task per server), so stop asking it soon.
        failures = 0
        while self.running and failures < STATUS_GIVE_UP:
            try:
                with urllib.request.urlopen(self._status_url, timeout=1) as resp:
                    info = json.loads(resp.read())
                if not info.get("fake"):
                    return
                failures = 0
                self._label = f"{info.get('video', '')}  truth: {info.get('label', '')}"
            except (urllib.error.URLError, OSError, ValueError):
                failures += 1
            time.sleep(0.5)

    def _run(self) -> None:
        while self.running:
            ok, img = self.cap.read()
            if not ok:
                time.sleep(0.05)
                continue
            with self.lock:
                self.frame, self.seq = img, self.seq + 1

    def get(self) -> tuple[int, np.ndarray | None]:
        with self.lock:
            return self.seq, self.frame

    def label(self) -> str:
        return self._label

    def stop(self) -> None:
        self.running = False
        self.cap.release()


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

    def stop(self) -> None:
        self.player.stop()


def open_source(source: str, speed: float):
    path = Path(source)
    if not path.is_absolute() and not path.exists():
        path = EDGE_DIR / source                     # allow paths relative to edge/
    if path.exists():
        return RecordedVideo(path, speed)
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
                  device: str = "edge-1") -> dict:
    kps = {}
    if r.landmarks:
        for name, i in KP_INDEX.items():
            x, y, vis = r.landmarks[i]
            kps[name] = {"x": round(min(max(x, -1), 2), 4), "y": round(min(max(y, -1), 2), 4),
                         "v": round(min(max(vis, 0), 1), 3)}
    rnd = lambda v, n=2: None if v is None else round(v, n)  # noqa: E731
    return {
        "status": r.status.value, "neck_angle_deg": rnd(r.neck_angle_deg, 1), "ear_in_frame": r.ear_in_frame,
        "shoulder_tilt_deg": rnd(r.shoulder_tilt_deg, 1), "nose_rel": rnd(r.nose_rel, 3),
        "shoulder_width": rnd(r.shoulder_width, 3), "brightness": round(min(max(r.brightness, 0), 255), 1),
        "confidence": round(min(max(r.confidence, 0), 1), 3), "distance_cm": distance or None,
        "led": d.led, "buzzer": d.buzzer, "active_alerts": d.active, "sitting_s": round(d.sitting_s, 1),
        "calibrated": params.calibrated, "neck_limit_deg": round(params.neck_limit(), 1),
        "nose_limit": round(params.nose_limit(), 3), "keypoints": kps,
        "inference_ms": round(r.inference_ms, 1), "fps": round(fps, 1), "source": source[:200],
        "truth_label": truth[:100], "device_key": device,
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
    ap.add_argument("--source", default="0", help="webcam index, stream URL, .mp4 file or folder of .mp4")
    ap.add_argument("--speed", type=float, default=1.0, help="playback speed for recorded video")
    ap.add_argument("--model", choices=("lite", "full"), default="lite")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--post", default=None, help="backend URL of POST /edge/state")
    ap.add_argument("--token", default=None, help="EDGE_TOKEN of the backend")
    ap.add_argument("--headless", action="store_true", help="no preview window (edge worker)")
    ap.add_argument("--device", default="edge-1", help="device name sent to the backend (one per camera)")
    ap.add_argument("--serve", type=int, default=None, metavar="PORT",
                    help="re-serve the camera frames at http://<this PC>:PORT/stream (use 81 with a real ESP32-CAM)")
    ap.add_argument("--calibrate-at-start", action="store_true",
                    help="calibrate on the first 5 s (sit straight, or a video that starts with GOOD)")
    args = ap.parse_args()
    if args.post and not args.token:
        ap.error("--post needs --token")

    params = load_params(args.model)
    est = PoseEstimator(params, variant=args.model)
    engine = AlertEngine(Thresholds(), speed=90.0 if args.demo else 1.0)
    reader = open_source(args.source, args.speed)
    relay = server = None
    if args.serve is not None:
        relay = FrameRelay()
        try:
            server = start_relay(relay, args.serve, str(args.source))
        except OSError as exc:
            reader.stop()
            sys.exit(f"Cannot serve on port {args.serve}: {exc} (is fake_esp32.py still running?)")
        print(f"Relay: http://127.0.0.1:{args.serve}/stream (this PC), "
              f"http://{lan_ip()}:{args.serve}/stream (LAN) -> website camera IP = this PC")
    distance = 0.0                      # 0 = no sensor
    calib: dict[str, list[float]] | None = None
    calib_until = 0.0
    rec_writer = rec_file = None
    last_seq = -1
    fps_t = deque(maxlen=30)
    t_start = time.monotonic()
    poster = StatePoster(args.post, args.token) if args.post else None
    calib_pending = args.calibrate_at_start
    calib_id = 0                      # 0 = started here (key C / --calibrate-at-start), > 0 = asked by the website
    last_calib_req = None             # first reply only records the current id (no stale request replay)
    applied_cfg: str | None = None
    cal_done_at = -1e9
    last_status_print = 0.0

    print(__doc__.split("Keys:")[1].split("Thresholds:")[0])
    try:
        while True:
            seq, frame = reader.get()
            if frame is None or seq == last_seq:
                if args.headless:
                    time.sleep(0.005)
                elif cv2.waitKey(5) & 0xFF in (ord("q"), 27):
                    break
                continue
            last_seq = seq
            if relay:
                relay.publish(frame)
            now = time.monotonic()
            fps_t.append(now)
            r = est.process(frame, int((now - t_start) * 1000))
            d = engine.update(now, r, distance or None)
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
            fps = (len(fps_t) - 1) / (fps_t[-1] - fps_t[0]) if len(fps_t) > 1 else 0
            if poster:
                truth = reader.label()
                poster.offer(state_payload(r, d, params, distance, fps, str(args.source),
                                           truth.split("truth: ")[-1] if "truth: " in truth else "", args.device))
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
                                     "distance_cm": distance or "", **r.row()})

            for a in d.new_alerts:
                print(f"[{datetime.now():%H:%M:%S}] ALERT {a}")
            if d.sos:
                print(f"[{datetime.now():%H:%M:%S}] SOS would be sent now")
            if args.headless:
                if now - last_status_print > 10:
                    last_status_print = now
                    print(f"[{datetime.now():%H:%M:%S}] {fps:.0f} fps, {r.status.value}, led {d.led}"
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
            put(img, f"{r.status.value.upper()}", 24, st_color, 0.7)
            nose = "-" if r.nose_rel is None else f"{r.nose_rel:.2f}"
            put(img, f"neck {neck}{'' if r.ear_in_frame else ' (no ear)'} / {params.neck_limit():.0f}  "
                     f"nose {nose} / {params.nose_limit():.2f}{'  CAL' if params.calibrated else ''}", 46)
            put(img, f"tilt {tilt} deg  conf {r.confidence:.2f}  light {r.brightness:.0f}", 66)
            dist_txt = f"  dist {distance:.0f} cm" if distance else "  dist -"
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
