"""Pretend to be the team's ESP32-CAM, using a recorded video or the laptop webcam.

Speaks the same contract as firmware/ (branch feature/mvp-v1), so the website and the
edge scripts work unchanged and later switch to the real board by changing only the IP:

    http://<ip>:81/stream     MJPEG (multipart/x-mixed-replace), what the Live page shows
    http://<ip>:81/capture    one JPEG
    http://<ip>:81/status     small JSON (video, frame, ground-truth label)
    UDP broadcast :4210       "[wifi-status] mode=STA ip=<ip> device_id=<id> ..." every 5 s
                              (the backend uses it for camera auto-discovery)

    python scripts/fake_esp32.py                                    # all videos in datasets/raw, looped
    python scripts/fake_esp32.py --video datasets/raw/p01_s02_45_lamp.mp4
    python scripts/fake_esp32.py --ip 192.168.1.20                  # force the announced IP
    python scripts/fake_esp32.py --camera 0                         # laptop webcam instead of video

Then on the website: Live monitor -> enter the IP printed below (manual mode) or wait
for auto-discovery. Edge AI on the same stream:
    python scripts/live_posture.py --source http://127.0.0.1:81/stream
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.video_source import LiveCamera, VideoPlayer  # noqa: E402

EDGE_DIR = Path(__file__).resolve().parents[1]
BOUNDARY = "123456789000000000000987654321"     # same boundary as the ESP32 camera example
DEVICE_ID = "FA4E0000C0DE"                       # 12 hex chars, like the eFuse MAC id
START = time.monotonic()


def lan_ip() -> str:
    """IP of the interface used for the default route (no packet is actually sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def make_handler(player: VideoPlayer | LiveCamera):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args) -> None:       # quiet, except new viewers
            pass

        def _cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?")[0]
            if path == "/stream":
                return self._stream()
            if path == "/capture":
                _, jpeg = player.wait_jpeg(-1)
                if jpeg is None:
                    return self.send_error(503, "no frame yet")
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpeg)))
                self._cors()
                self.end_headers()
                self.wfile.write(jpeg)
                return
            if path in ("/", "/status"):
                video, label = player.info()
                body = json.dumps({"fake": True, "device_id": DEVICE_ID, "video": video,
                                   "label": label, "uptime_s": int(time.monotonic() - START)}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self._cors()
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_error(404)

        def _stream(self) -> None:
            print(f"[stream] viewer connected from {self.client_address[0]}")
            self.send_response(200)
            self.send_header("Content-Type", f"multipart/x-mixed-replace;boundary={BOUNDARY}")
            self._cors()
            self.send_header("Connection", "close")
            self.end_headers()
            seq = -1
            try:
                while player.running:
                    seq, jpeg = player.wait_jpeg(seq)
                    if jpeg is None:
                        continue
                    self.wfile.write(
                        f"\r\n--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                        f"Content-Length: {len(jpeg)}\r\n\r\n".encode() + jpeg)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            print(f"[stream] viewer {self.client_address[0]} left")

    return Handler


def announce(ip: str, port: int, targets: list[str], stop: threading.Event) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    while not stop.is_set():
        msg = (f"[wifi-status] mode=STA ip={ip} device_id={DEVICE_ID} ssid=FAKE-ESP32 rssi=-50 "
               f"api_port=8080 uptime={int(time.monotonic() - START)} seconds\n").encode()
        for t in targets:
            try:
                sock.sendto(msg, (t, port))
            except OSError:
                pass
        stop.wait(5)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Fake ESP32-CAM from a recorded video.")
    ap.add_argument("--video", type=Path, default=EDGE_DIR / "datasets" / "raw",
                    help=".mp4 file or folder of .mp4 (default: datasets/raw)")
    ap.add_argument("--port", type=int, default=81)
    ap.add_argument("--ip", default=None, help="IP to announce (default: this PC's LAN IP)")
    ap.add_argument("--udp-port", type=int, default=4210)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--camera", type=int, default=None, help="use webcam N instead of a video")
    args = ap.parse_args()

    if args.camera is not None:
        try:
            player = LiveCamera(args.camera).start()
        except RuntimeError as exc:
            sys.exit(str(exc))
        files_desc = f"webcam {args.camera}"
    else:
        video = args.video if args.video.is_absolute() or args.video.exists() else EDGE_DIR / args.video
        files = sorted(video.glob("*.mp4")) if video.is_dir() else [video]
        if not files or not files[0].exists():
            sys.exit(f"No video found at {video}")
        player = VideoPlayer(files, loop=True, speed=args.speed).start()
        files_desc = ", ".join(f.name for f in files)

    ip = args.ip or lan_ip()
    parts = ip.split(".")
    targets = ["255.255.255.255", "127.0.0.1"]
    if len(parts) == 4 and ip != "127.0.0.1":
        targets.insert(0, ".".join(parts[:3] + ["255"]))
    stop = threading.Event()
    threading.Thread(target=announce, args=(ip, args.udp_port, targets, stop), daemon=True).start()

    server = ThreadingHTTPServer(("0.0.0.0", args.port), make_handler(player))
    server.daemon_threads = True
    print("Fake ESP32-CAM is running (Ctrl+C to stop)")
    print(f"  source   : {files_desc}")
    print(f"  stream   : http://127.0.0.1:{args.port}/stream   (this PC)")
    print(f"             http://{ip}:{args.port}/stream   (other devices on the LAN)")
    print(f"  UDP      : [wifi-status] ip={ip} -> {', '.join(targets)} :{args.udp_port} every 5 s")
    print(f"  Website  : Live monitor -> manual IP {ip} (or 127.0.0.1 on this PC)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        player.stop()
        server.server_close()


if __name__ == "__main__":
    main()
