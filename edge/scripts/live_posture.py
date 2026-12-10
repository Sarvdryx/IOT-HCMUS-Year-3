# Edge worker: đọc camera ESP32-CAM, chạy AI tư thế, gửi kết quả lên backend và phát lại video cho trang web.
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2  # noqa: E402

from posture.alert_engine import AlertEngine, Thresholds  # noqa: E402
from posture.backend_client import (  # noqa: E402
    DEFAULT_POST, StatePoster, apply_config, read_backend_env, read_edge_token, state_payload)
from posture.board_output import BoardOutput  # noqa: E402
from posture.calibration import Calibration  # noqa: E402
from posture.camera_finder import CameraFinder, board_ip  # noqa: E402
from posture.features import PoseEstimator, PostureParams, PostureStatus  # noqa: E402
from posture.mjpeg_reader import MjpegReader  # noqa: E402
from posture.mjpeg_relay import FrameRelay, lan_ip, start_relay  # noqa: E402
from posture.preview import WINDOW, draw_preview  # noqa: E402
from posture.video_source import open_source  # noqa: E402

EDGE_DIR = Path(__file__).resolve().parents[1]
BUZZER_TEST_S = 2.0
STATUS_EVERY_S = 10.0
KEYS_HELP = """
    C  calibrate: sit straight, hold 5 s
    D  toggle demo mode (sitting time x90)
    R  start or stop recording features to edge/runs/live_<time>.csv
    +  -  fake distance (cm) while there is no HC-SR04 (0 = no sensor)
    Q  Esc  quit
"""


# In một dòng log có giờ.
def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}")


# Ngưỡng mặc định, ghi đè bằng thresholds.json nếu đã chạy analyze.py.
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


# Đọc tham số dòng lệnh.
def parse_args() -> argparse.Namespace:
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
                         "(default 81 for auto and stream URLs, 0 = off)")
    ap.add_argument("--calibrate-at-start", action="store_true",
                    help="calibrate on the first 5 s (sit straight, or a video that starts with GOOD)")
    ap.add_argument("--no-board-output", action="store_true",
                    help="do not drive the LED and buzzer of the ESP32-CAM (POST :8080/output)")
    ap.add_argument("--ignore-distance", action="store_true",
                    help="ignore the HC-SR04 distance reported by the board (no 'too close' alert)")
    ap.add_argument("--reader", choices=("auto", "mjpeg", "opencv"), default="auto",
                    help="how to read a stream URL: mjpeg (ESP32 video forwarded untouched) or opencv")
    ap.add_argument("--ai-fps", type=float, default=15.0,
                    help="analyse at most this many frames per second (0 = every frame)")
    args = ap.parse_args()
    if args.no_post:
        args.post = None
    if args.post and not args.token:
        args.token = read_edge_token()
        if not args.token:
            ap.error("no EDGE_TOKEN: pass --token, set EDGE_TOKEN or create backend/.env (tools/make_dev_env.py)")
    if args.serve is None:
        args.serve = 81 if args.source == "auto" or args.source.startswith("http") else 0
    if args.source == "auto" and not args.post:
        ap.error("--source auto asks the backend for the camera; it needs --post (not --no-post)")
    return args


# Theo dõi lệnh từ trang web gửi kèm phản hồi backend: cài đặt, yêu cầu hiệu chỉnh, thử còi.
class WebCommands:
    # Khởi tạo trạng thái lệnh đã xử lý.
    def __init__(self) -> None:
        self.applied = None
        self.calib_req: int | None = None
        self.buzz_req: int | None = None
        self.buzz_until = 0.0

    # Xử lý cấu hình mới nhất, trả về id hiệu chỉnh nếu web vừa yêu cầu.
    def handle(self, cfg: dict | None, now: float, params, engine, keep_baseline: bool,
               calibrating: bool, has_board: bool) -> int | None:
        if not cfg or not cfg.get("owned"):
            return None
        key = json.dumps(cfg, sort_keys=True)
        if key != self.applied:
            self.applied = key
            apply_config(cfg, params, engine, keep_baseline=keep_baseline)
            log(f"settings from website applied (demo {'on' if engine.speed > 1 else 'off'}, "
                f"hold {engine.th.bad_hold_s:.0f}s)")
        start = None
        req_id = int(cfg.get("calibrate_id") or 0)
        if self.calib_req is not None and req_id > self.calib_req and not calibrating:
            start = req_id
            log("calibration requested from the website: sit straight 5 s")
        self.calib_req = req_id if self.calib_req is None else max(self.calib_req, req_id)
        buzz_id = int(cfg.get("buzzer_test_id") or 0)
        if self.buzz_req is not None and buzz_id > self.buzz_req:
            self.buzz_until = now + BUZZER_TEST_S
            log("buzzer test requested from the website"
                + ("" if has_board else " (board output is off: nothing to beep)"))
        self.buzz_req = buzz_id if self.buzz_req is None else max(self.buzz_req, buzz_id)
        return start


# Ghi đặc trưng từng khung hình ra file CSV khi người dùng bấm R.
class Recorder:
    # Khởi tạo chưa ghi.
    def __init__(self) -> None:
        self.file = None
        self.writer = None

    # Bật hoặc tắt ghi.
    def toggle(self, columns: list[str]) -> None:
        if self.writer:
            self.close()
            print("Recording stopped")
            return
        path = EDGE_DIR / "runs" / f"live_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(path, "w", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.file, fieldnames=["t_s", "led", "buzzer", "distance_cm", *columns])
        self.writer.writeheader()
        print(f"Recording to {path}")

    # Ghi kết quả một khung hình nếu đang bật.
    def write(self, t_s: float, d, dist: float, r) -> None:
        if self.writer:
            self.writer.writerow({"t_s": round(t_s, 3), "led": d.led, "buzzer": d.buzzer,
                                  "distance_cm": dist or "", **r.row()})

    # Đóng file.
    def close(self) -> None:
        if self.file:
            self.file.close()
        self.file = self.writer = None


# Vòng lặp chính: lấy khung mới, phân tích, cảnh báo, gửi backend, vẽ preview.
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    finder = None
    if args.source == "auto":
        finder = CameraFinder(args.post.rsplit("/edge/state", 1)[0] + "/edge/cameras", args.token)

    params = load_params(args.model)
    est = PoseEstimator(params, variant=args.model)
    engine = AlertEngine(Thresholds(), speed=90.0 if args.demo else 1.0)
    reader = open_source(args.source, args.speed, finder, args.reader)
    if finder is not None:
        finder.healthy = lambda: time.monotonic() - reader.last_frame_at < 10
    relay = server = None
    passthrough = isinstance(reader, MjpegReader)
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
    board = None
    if not args.no_board_output and (args.source == "auto" or board_ip(args.source)):
        password = read_backend_env("ESP32_API_PASSWORD")
        if password:
            board = BoardOutput(password)
        else:
            print("ESP32_API_PASSWORD is not set (backend/.env): the board's LED and buzzer are not driven")
    poster = StatePoster(args.post, args.token) if args.post else None
    web = WebCommands()
    recorder = Recorder()
    distance = 0.0
    calib: Calibration | None = None
    calib_pending = args.calibrate_at_start
    cal_done_at = -1e9
    last_seq = last_pub = -1
    fps_t = deque(maxlen=30)
    ai_period = 1.0 / args.ai_fps if args.ai_fps > 0 else 0.0
    next_ai = 0.0
    cam_frames0, cam_t0, camera_fps = 0, time.monotonic(), 0.0
    t_start = time.monotonic()
    last_status_print = 0.0

    print(KEYS_HELP)
    try:
        while True:
            if ai_period and time.monotonic() < next_ai:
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
                test_beep = now < web.buzz_until and d.buzzer == "off"
                board.set(board_ip(reader.current), d.led, "beep" if test_beep else d.buzzer)
            if calib_pending and r.status in (PostureStatus.GOOD, PostureStatus.BAD):
                calib, calib_pending = Calibration(now), False
                print("Calibrating on the next 5 s ...")

            req = web.handle(poster.config if poster else None, now, params, engine,
                             keep_baseline=now - cal_done_at < 3 or calib is not None,
                             calibrating=calib is not None, has_board=board is not None)
            if req is not None:
                calib = Calibration(now, req)
            fps = (len(fps_t) - 1) / (fps_t[-1] - fps_t[0]) if len(fps_t) > 1 else 0
            if poster:
                truth = reader.label()
                poster.offer(state_payload(r, d, params, dist, fps, str(reader.current or args.source),
                                           truth.split("truth: ")[-1] if "truth: " in truth else "", args.device,
                                           args.serve or None, board is not None and board.reachable(),
                                           camera_fps))
                if d.sos:
                    poster.attach_once("sos", True)

            if calib is not None:
                calib.add(r)
                if calib.done(now):
                    result = calib.finish(params)
                    cal_done_at = now
                    if poster:
                        poster.attach_once("calibration", result)
                    if result["ok"]:
                        neck = ("not visible (ear out of frame)" if params.baseline_neck_deg is None else
                                f"{params.baseline_neck_deg:.1f}, limit {params.neck_limit():.1f} deg")
                        print(f"Calibrated ({len(calib.nose)} frames): nose {params.baseline_nose_rel:.2f}, "
                              f"limit {params.nose_limit():.2f}; neck {neck}")
                    else:
                        print("Calibration failed: person not seen clearly, try again")
                    calib = None

            recorder.write(now - t_start, d, dist, r)
            for a in d.new_alerts:
                log(f"ALERT {a}")
            if d.sos:
                log("SOS would be sent now")
            if args.headless:
                if now - last_status_print > STATUS_EVERY_S:
                    last_status_print = now
                    board_cm = board.fresh_distance() if board is not None else None
                    cam = f"camera {camera_fps:.0f} fps, " if passthrough else ""
                    log(f"{cam}{fps:.0f} fps, {r.status.value}"
                        f"{' (head on desk)' if d.hidden_slump else ''}{' (too close to camera)' if d.close_up else ''}"
                        f", nods/min {d.nods}, led {d.led}, buzzer {d.buzzer}, HC-SR04 "
                        + (f"{board_cm:.0f} cm" if board_cm is not None else "-")
                        + (" (ignored)" if args.ignore_distance else "")
                        + (f", sent {poster.sent}" if poster else "") + f"  {reader.label()}")
                continue

            img = draw_preview(frame, args.width, r, d, params, fps=fps, label=reader.label(), dist=dist,
                               demo=args.demo, calib_left=calib.left(now) if calib else None,
                               recording=recorder.writer is not None, now=now)
            cv2.imshow(WINDOW, img)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                calib = Calibration(now)
            elif key == ord("d"):
                args.demo = not args.demo
                engine.speed = 90.0 if args.demo else 1.0
            elif key in (ord("+"), ord("=")):
                distance = min(distance + 5, 200) if distance else 60
            elif key in (ord("-"), ord("_")):
                distance = max(distance - 5, 0)
            elif key == ord("r"):
                recorder.toggle(list(r.row().keys()))
    finally:
        recorder.close()
        if relay:
            relay.stop()
            server.shutdown()
        reader.stop()
        est.close()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
