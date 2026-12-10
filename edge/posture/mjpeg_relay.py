"""Re-serve the frames the edge worker already reads, so many viewers share one camera link.

The ESP32-CAM stream server (firmware/app_httpd.cpp, CameraWebServer example) handles one
/stream client at a time: its handler loops forever inside the server's only task, so a
second viewer waits until the first one leaves. The worker therefore keeps the single link
to the board and publishes every frame it processes here; the website's <img> and any other
viewer read this relay instead of the board:

    http://<this PC>:<port>/stream    MJPEG (multipart/x-mixed-replace), same format as the board
    http://<this PC>:<port>/capture   newest JPEG
    http://<this PC>:<port>/status    {"relay": true, "source": ..., "viewers": n, "frames": n}

ESP32-CAM frames are forwarded as the board's own JPEG bytes (no re-encoding); webcam / video
frames are JPEG-encoded only while someone is watching, so the relay costs nothing otherwise.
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
STREAM_WAIT_S = 2.0       # no new frame for this long -> resend the last one (keeps the viewer,
                          # and a write to a vanished viewer fails instead of hanging forever)
SEND_TIMEOUT_S = 5.0      # a viewer that accepts no data for this long is dropped


class FrameRelay:
    """Newest frame as JPEG, shared by any number of viewer threads.

    Two producers:
      * publish_jpeg(bytes): the ESP32-CAM's own JPEG (posture.mjpeg_reader), forwarded as is:
        no decode / re-encode, original quality, the board's full frame rate;
      * publish(ndarray): frames from a webcam or a video file, encoded only while watched.
    """

    def __init__(self, quality: int = 85):
        self.quality = quality
        self._cond = threading.Condition()
        self._jpeg: bytes | None = None
        self._frame: np.ndarray | None = None
        self._seq = 0
        self.viewers = 0
        self.sent = 0                 # frames written to viewers (all viewers together)
        self.running = True

    def publish(self, frame: np.ndarray) -> None:
        """Called by the worker for each new frame (only keeps a reference when nobody watches)."""
        jpeg = self._encode(frame) if self.viewers > 0 else None
        with self._cond:
            self._frame, self._jpeg, self._seq = frame, jpeg, self._seq + 1
            self._cond.notify_all()

    def publish_jpeg(self, jpeg: bytes) -> None:
        """The camera's JPEG bytes, forwarded unchanged."""
        with self._cond:
            self._frame, self._jpeg, self._seq = None, jpeg, self._seq + 1
            self._cond.notify_all()

    def _encode(self, frame: np.ndarray) -> bytes | None:
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        return buf.tobytes() if ok else None

    def _current(self) -> tuple[int, bytes | None]:
        """Newest frame as JPEG; a raw frame published while nobody watched is encoded now, once."""
        with self._cond:
            seq, jpeg, frame = self._seq, self._jpeg, self._frame
        if jpeg is None and frame is not None:
            jpeg = self._encode(frame)
            with self._cond:
                if self._seq == seq:
                    self._jpeg = jpeg
        return seq, jpeg

    def snapshot(self) -> bytes | None:
        """Newest frame as JPEG (for /capture)."""
        return self._current()[1]

    def frames(self) -> int:
        with self._cond:
            return self._seq

    def wait_newer(self, seq: int, timeout: float = STREAM_WAIT_S) -> tuple[int, bytes | None]:
        """Block until a frame newer than `seq` exists (or timeout / stop)."""
        with self._cond:
            self._cond.wait_for(lambda: self._seq != seq or not self.running, timeout)
            if self._seq == seq:
                return seq, self._jpeg
        return self._current()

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
                                   "frames": relay.frames(), "sent": relay.sent}).encode()
                self.send_response(200)
                self._headers("application/json", len(body))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_error(404)

        def _write_part(self, jpeg: bytes) -> None:
            self.wfile.write(f"\r\n--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                             f"Content-Length: {len(jpeg)}\r\n\r\n".encode() + jpeg)
            self.wfile.flush()
            relay.sent += 1

        def _stream(self) -> None:
            with relay._cond:
                relay.viewers += 1
            print(f"[relay] viewer connected from {self.client_address[0]} ({relay.viewers} watching)")
            try:
                self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.connection.settimeout(SEND_TIMEOUT_S)
                self.send_response(200)
                self._headers(f"multipart/x-mixed-replace;boundary={BOUNDARY}")
                self.send_header("Connection", "close")
                self.send_header("X-Accel-Buffering", "no")       # no buffering by a reverse proxy
                self.end_headers()
                seq, jpeg = relay._current()
                if jpeg is not None:
                    self._write_part(jpeg)        # picture at once, not on the next camera frame
                while relay.running:
                    # a new frame, or after STREAM_WAIT_S of silence the last one again (keep-alive)
                    seq, jpeg = relay.wait_newer(seq)
                    if jpeg is not None:
                        self._write_part(jpeg)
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
