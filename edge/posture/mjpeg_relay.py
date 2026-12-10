# Phát lại video camera trên máy này ở cổng 81 cho nhiều người xem cùng lúc.
from __future__ import annotations

import json
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

BOUNDARY = "123456789000000000000987654321"
STREAM_WAIT_S = 2.0
SEND_TIMEOUT_S = 5.0


# Giữ JPEG mới nhất và chia cho mọi luồng người xem.
class FrameRelay:
    # Khởi tạo bộ đệm và chất lượng nén.
    def __init__(self, quality: int = 85):
        self.quality = quality
        self._cond = threading.Condition()
        self._jpeg: bytes | None = None
        self._frame: np.ndarray | None = None
        self._seq = 0
        self.viewers = 0
        self.sent = 0
        self.running = True

    # Nhận khung hình thô mới từ worker.
    def publish(self, frame: np.ndarray) -> None:
        jpeg = self._encode(frame) if self.viewers > 0 else None
        with self._cond:
            self._frame, self._jpeg, self._seq = frame, jpeg, self._seq + 1
            self._cond.notify_all()

    # Nhận byte JPEG của camera, chuyển tiếp nguyên vẹn.
    def publish_jpeg(self, jpeg: bytes) -> None:
        with self._cond:
            self._frame, self._jpeg, self._seq = None, jpeg, self._seq + 1
            self._cond.notify_all()

    # Nén ảnh thành JPEG.
    def _encode(self, frame: np.ndarray) -> bytes | None:
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        return buf.tobytes() if ok else None

    # JPEG mới nhất, nén lúc cần nếu chỉ có ảnh thô.
    def _current(self) -> tuple[int, bytes | None]:
        with self._cond:
            seq, jpeg, frame = self._seq, self._jpeg, self._frame
        if jpeg is None and frame is not None:
            jpeg = self._encode(frame)
            with self._cond:
                if self._seq == seq:
                    self._jpeg = jpeg
        return seq, jpeg

    # Ảnh JPEG mới nhất cho đường dẫn capture.
    def snapshot(self) -> bytes | None:
        return self._current()[1]

    # Số khung hình đã nhận.
    def frames(self) -> int:
        with self._cond:
            return self._seq

    # Chờ có khung mới hơn seq hoặc hết thời gian.
    def wait_newer(self, seq: int, timeout: float = STREAM_WAIT_S) -> tuple[int, bytes | None]:
        with self._cond:
            self._cond.wait_for(lambda: self._seq != seq or not self.running, timeout)
            if self._seq == seq:
                return seq, self._jpeg
        return self._current()

    # Dừng relay và đánh thức người xem.
    def stop(self) -> None:
        with self._cond:
            self.running = False
            self._cond.notify_all()


# Tạo lớp xử lý HTTP gắn với relay.
def make_handler(relay: FrameRelay, source: str):
    # Xử lý các đường dẫn stream, capture, status.
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        # Tắt log mặc định của HTTP server.
        def log_message(self, fmt, *args) -> None:
            pass

        # Gửi header không cache và cho phép CORS.
        def _headers(self, content_type: str, length: int | None = None) -> None:
            self.send_header("Content-Type", content_type)
            if length is not None:
                self.send_header("Content-Length", str(length))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")

        # Định tuyến request GET.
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

        # Gửi một phần JPEG của luồng multipart.
        def _write_part(self, jpeg: bytes) -> None:
            self.wfile.write(f"\r\n--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                             f"Content-Length: {len(jpeg)}\r\n\r\n".encode() + jpeg)
            self.wfile.flush()
            relay.sent += 1

        # Gửi luồng MJPEG liên tục cho một người xem.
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
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                seq, jpeg = relay._current()
                if jpeg is not None:
                    self._write_part(jpeg)
                while relay.running:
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


# IP LAN của máy này.
def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# HTTP server đa luồng của relay.
class _RelayServer(ThreadingHTTPServer):
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


# Chạy relay ở cổng cho trước trong luồng nền.
def start_relay(relay: FrameRelay, port: int, source: str, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    server = _RelayServer((host, port), make_handler(relay, source))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
