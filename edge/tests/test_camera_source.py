# Kiểm thử tìm ESP32-CAM, kết nối lại, điều khiển LED và còi, không cần board thật.
from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture import backend_client, board_output, camera_finder as cf, video_source  # noqa: E402

BOUNDARY = "123456789000000000000987654321"
TOKEN = "test-token"


# Server MJPEG một người xem giống board, bật tắt được như khởi động lại.
class Board:
    # Khởi tạo chưa chạy.
    def __init__(self) -> None:
        self.server: HTTPServer | None = None
        self.port = 0

    # Chạy server.
    def start(self) -> None:
        stop = self

        # Phát MJPEG liên tục.
        class H(BaseHTTPRequestHandler):
            # Tắt log mặc định.
            def log_message(self, *a) -> None:
                pass

            # Gửi khung hình liên tục.
            def do_GET(self) -> None:  # noqa: N802
                self.send_response(200)
                self.send_header("Content-Type", f"multipart/x-mixed-replace;boundary={BOUNDARY}")
                self.end_headers()
                jpeg = cv2.imencode(".jpg", np.full((240, 320, 3), 128, np.uint8))[1].tobytes()
                try:
                    while stop.server is not None:
                        self.wfile.write(f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                                         f"Content-Length: {len(jpeg)}\r\n\r\n".encode() + jpeg + b"\r\n")
                        time.sleep(0.05)
                except OSError:
                    pass

        self.server = HTTPServer(("127.0.0.1", self.port), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    # Tắt server.
    def stop(self) -> None:
        server, self.server = self.server, None
        if server:
            server.shutdown()
            server.server_close()


# Backend giả trả danh sách camera.
def backend(cameras: list[dict]) -> ThreadingHTTPServer:
    # Trả danh sách camera giả của backend.
    class H(BaseHTTPRequestHandler):
        # Tắt log mặc định.
        def log_message(self, *a) -> None:
            pass

        # Trả danh sách camera nếu đúng token.
        def do_GET(self) -> None:  # noqa: N802
            ok = self.path == "/api/v1/edge/cameras" and self.headers.get("X-Edge-Token") == TOKEN
            body = json.dumps({"listening": True, "port": 4210, "error": None, "cameras": cameras}).encode()
            self.send_response(200 if ok else 401)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# Chờ điều kiện đúng hoặc hết giờ.
def wait_for(cond, timeout: float) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


# Fixture board giả.
@pytest.fixture()
def board():
    b = Board()
    b.start()
    yield b
    b.stop()


# Chọn camera chế độ STA, bỏ camera AP.
def test_finder_picks_the_sta_camera(board, monkeypatch):
    monkeypatch.setattr(cf, "ESP32_STREAM_PORT", board.port)
    monkeypatch.setattr(cf, "FIND_EVERY_S", 0.2)
    api = backend([{"id": "esp32-aaaaaaaaaaaa", "ip": "192.168.4.1", "mode": "AP", "last_seen": "x"},
                   {"id": "esp32-bbbbbbbbbbbb", "ip": "127.0.0.1", "mode": "STA", "last_seen": "x"}])
    try:
        finder = cf.CameraFinder(f"http://127.0.0.1:{api.server_address[1]}/api/v1/edge/cameras", TOKEN)
        assert wait_for(lambda: finder() is not None, 5)
        assert finder() == f"http://127.0.0.1:{board.port}/stream"
        assert finder.camera_id == "esp32-bbbbbbbbbbbb"
    finally:
        api.shutdown()


# Đọc lại được sau khi board khởi động lại.
def test_reader_reconnects_after_the_board_restarts(board, monkeypatch):
    monkeypatch.setattr(video_source, "STALL_S", 1.0)
    url = f"http://127.0.0.1:{board.port}/stream"
    reader = video_source.LatestFrame(lambda: url)
    try:
        assert wait_for(lambda: reader.get()[1] is not None, 10)
        assert reader.current == url
        board.stop()
        time.sleep(1.5)
        board.start()
        seq = reader.get()[0]
        assert wait_for(lambda: reader.get()[0] > seq + 5, 15)
    finally:
        reader.stop()


# Lấy token từ biến môi trường.
def test_token_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("EDGE_TOKEN", "from-env")
    assert backend_client.read_edge_token() == "from-env"


# API cổng 8080 giả của firmware.
def esp32_api() -> ThreadingHTTPServer:
    # Cổng 8080 giả luôn đòi Basic auth.
    class H(BaseHTTPRequestHandler):
        # Tắt log mặc định.
        def log_message(self, *a) -> None:
            pass

        # Trả 401 kèm yêu cầu Basic auth.
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Login Required"')
            self.send_header("Content-Length", "0")
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# Quét LAN tìm đúng board theo cổng.
def test_lan_scan_finds_the_board_by_its_ports(board, monkeypatch):
    api = esp32_api()
    try:
        monkeypatch.setattr(cf, "ESP32_STREAM_PORT", board.port)
        monkeypatch.setattr(cf, "ESP32_API_PORT", api.server_address[1])
        assert cf.scan_for_esp32(prefix="127.0.0", timeout=0.2) == ["127.0.0.1"]
        monkeypatch.setattr(cf, "ESP32_API_PORT", board.port)
        assert cf.scan_for_esp32(prefix="127.0.0", timeout=0.2) == []
    finally:
        api.shutdown()


# Không nghe UDP thì quét LAN.
def test_finder_scans_the_lan_when_udp_is_silent(board, monkeypatch):
    monkeypatch.setattr(cf, "ESP32_STREAM_PORT", board.port)
    monkeypatch.setattr(cf, "FIND_EVERY_S", 0.1)
    monkeypatch.setattr(cf, "SCAN_AFTER_S", 0.3)
    monkeypatch.setattr(cf, "scan_for_esp32", lambda: ["127.0.0.1"])
    api = backend([])
    try:
        finder = cf.CameraFinder(f"http://127.0.0.1:{api.server_address[1]}/api/v1/edge/cameras", TOKEN)
        assert wait_for(lambda: finder() is not None, 5)
        assert finder() == f"http://127.0.0.1:{board.port}/stream"
        assert finder.via_scan
    finally:
        api.shutdown()


# Cổng 8080 giả ghi lệnh và trả khoảng cách.
def board_api(password: str, status: int = 200):
    import base64
    import urllib.parse
    got: list[dict] = []
    expected = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()

    # Cổng 8080 giả ghi lại lệnh output.
    class H(BaseHTTPRequestHandler):
        # Tắt log mặc định.
        def log_message(self, *a) -> None:
            pass

        # Ghi lệnh nếu đúng mật khẩu.
        def do_POST(self) -> None:  # noqa: N802
            form = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers["Content-Length"])).decode()))
            if self.headers.get("Authorization") != expected:
                code, body = 401, b""
            else:
                got.append(form)
                code, body = status, b'{"distance_cm":63.5}'
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, got


# LED và còi theo AI, đọc được khoảng cách.
def test_board_output_follows_the_ai_and_reads_the_distance(monkeypatch):
    server, got = board_api("pw")
    try:
        monkeypatch.setattr(cf, "ESP32_API_PORT", server.server_address[1])
        monkeypatch.setattr(board_output.BoardOutput, "KEEPALIVE_S", 0.3)
        out = board_output.BoardOutput("pw")
        out.set("127.0.0.1", "red", "beep")
        assert wait_for(lambda: got and got[-1] == {"led": "red", "buzzer": "beep"}, 5)
        assert wait_for(lambda: out.fresh_distance() == 63.5, 5)
        n = len(got)
        assert wait_for(lambda: len(got) > n, 3)
        out.set("127.0.0.1", "green", "off")
        assert wait_for(lambda: got[-1] == {"led": "green", "buzzer": "off"}, 5)
    finally:
        server.shutdown()


# Sai mật khẩu thì không gửi gì.
def test_board_output_with_a_wrong_password_sends_nothing(monkeypatch):
    server, got = board_api("right")
    try:
        monkeypatch.setattr(cf, "ESP32_API_PORT", server.server_address[1])
        out = board_output.BoardOutput("wrong")
        out.set("127.0.0.1", "red", "off")
        time.sleep(1.2)
        assert got == [] and out.fresh_distance() is None
    finally:
        server.shutdown()


# Chỉ lấy IP khi là stream của board.
def test_board_ip_only_for_a_board_stream():
    assert cf.board_ip("http://192.168.1.5:81/stream") == "192.168.1.5"
    assert cf.board_ip("http://127.0.0.1:81/stream") is None
    assert cf.board_ip("datasets/raw/a.mp4") is None and cf.board_ip(0) is None and cf.board_ip(None) is None
