"""Re-serve the frames the edge worker already reads, so many viewers share one camera link.

The ESP32-CAM stream server (firmware/app_httpd.cpp, CameraWebServer example) handles one
/stream client at a time: its handler loops forever inside the server's only task, so a
second viewer waits until the first one leaves. The worker therefore keeps the single link
to the board and publishes every frame it processes here; the website's <img> and any other
viewer read this relay instead of the board:

    http://<this PC>:<port>/stream    MJPEG (multipart/x-mixed-replace), same format as the board
    http://<this PC>:<port>/capture   newest JPEG
    http://<this PC>:<port>/status    {"relay": true, "source": ..., "viewers": n, "frames": n}

Frames are JPEG-encoded only while someone is watching, so the relay costs nothing otherwise.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

BOUNDARY = "123456789000000000000987654321"     # same boundary as the ESP32 camera example
STREAM_WAIT_S = 2.0                             # a viewer re-checks the server state this often


class FrameRelay:
    """Newest frame as JPEG, shared by any number of viewer threads."""

    def __init__(self, quality: int = 80):
        self.quality = quality
        self._cond = threading.Condition()
        self._jpeg: bytes | None = None
        self._frame: np.ndarray | None = None
        self._seq = 0
        self.viewers = 0
        self.running = True

    def publish(self, frame: np.ndarray) -> None:
        """Called by the worker for each new frame (only keeps a reference when nobody watches)."""
        jpeg = self._encode(frame) if self.viewers > 0 else None
        with self._cond:
            self._frame, self._jpeg, self._seq = frame, jpeg, self._seq + 1
            self._cond.notify_all()

    def _encode(self, frame: np.ndarray) -> bytes | None:
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        return buf.tobytes() if ok else None

    def snapshot(self) -> bytes | None:
        """Newest frame as JPEG, encoded now (for /capture)."""
        with self._cond:
            frame = self._frame
        return None if frame is None else self._encode(frame)

    def frames(self) -> int:
        with self._cond:
            return self._seq

    def wait_newer(self, seq: int, timeout: float = STREAM_WAIT_S) -> tuple[int, bytes | None]:
        """Block until a frame newer than `seq` exists (or timeout / stop)."""
        with self._cond:
            self._cond.wait_for(lambda: self._seq != seq or not self.running, timeout)
            return self._seq, self._jpeg

    def stop(self) -> None:
        with self._cond:
            self.running = False
            self._cond.notify_all()


def make_handler(relay: FrameRelay, source: str):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args) -> None:       # quiet, except viewers joining/leaving
            pass

        def _headers(self, content_type: str, length: int | None = None) -> None:
            self.send_header("Content-Type", content_type)
            if length is not None:
                self.send_header("Content-Length", str(length))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?")[0]
            if path == "/stream":
                return self._stream()
            if path == "/capture":
                jpeg = relay.snapshot()
                if jpeg is None:
                    return self.send_error(503, "no frame yet")
                self.send_response(200)
                self._headers("image/jpeg", len(jpeg))
                self.end_headers()
                self.wfile.write(jpeg)
                return
            if path in ("/", "/status"):
                body = json.dumps({"relay": True, "source": source, "viewers": relay.viewers,
                                   "frames": relay.frames()}).encode()
                self.send_response(200)
                self._headers("application/json", len(body))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_error(404)

        def _stream(self) -> None:
            with relay._cond:
                relay.viewers += 1
            print(f"[relay] viewer connected from {self.client_address[0]} ({relay.viewers} watching)")
            self.send_response(200)
            self._headers(f"multipart/x-mixed-replace;boundary={BOUNDARY}")
            self.send_header("Connection", "close")
            self.end_headers()
            seq = -1
            try:
                while relay.running:
                    new_seq, jpeg = relay.wait_newer(seq)
                    if new_seq == seq:
                        continue                  # timeout: no new frame, check running again
                    seq = new_seq
                    if jpeg is None:
                        continue                  # frame published before this viewer was counted
                    self.wfile.write(
                        f"\r\n--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                        f"Content-Length: {len(jpeg)}\r\n\r\n".encode() + jpeg)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                with relay._cond:
                    relay.viewers -= 1
            print(f"[relay] viewer {self.client_address[0]} left ({relay.viewers} watching)")

    return Handler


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


class _RelayServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second program bind a port that is already in use
    # (e.g. a second worker on 81) without any error; keep it only where it means "reuse after close".
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def start_relay(relay: FrameRelay, port: int, source: str, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    """Serve `relay` on host:port in a daemon thread. Raises OSError if the port is taken."""
    server = _RelayServer((host, port), make_handler(relay, source))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
