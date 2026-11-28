"""--source auto of the edge worker: find the ESP32-CAM via the backend, reconnect after a restart.

A local one-task MJPEG server plays the ESP32-CAM (one viewer at a time, like app_httpd.cpp)
and a tiny HTTP server plays GET /edge/cameras. No MediaPipe, no real board.

    cd edge
    python -m pytest tests -q
"""

from __future__ import annotations

import importlib.util
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
import pytest

EDGE = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("live_posture", EDGE / "scripts" / "live_posture.py")
lp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lp)

BOUNDARY = "123456789000000000000987654321"
TOKEN = "test-token"


class Board:
    """One-task MJPEG server on 127.0.0.1:<port>, startable/stoppable like a board that reboots."""

    def __init__(self) -> None:
        self.server: HTTPServer | None = None
        self.port = 0

    def start(self) -> None:
        stop = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a) -> None:
                pass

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

    def stop(self) -> None:
        server, self.server = self.server, None
        if server:
            server.shutdown()
            server.server_close()


def backend(cameras: list[dict]) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a) -> None:
            pass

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


def wait_for(cond, timeout: float) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture()
def board():
    b = Board()
    b.start()
    yield b
    b.stop()


def test_finder_picks_the_sta_camera(board, monkeypatch):
    monkeypatch.setattr(lp, "ESP32_STREAM_PORT", board.port)
    monkeypatch.setattr(lp, "FIND_EVERY_S", 0.2)
    api = backend([{"id": "esp32-aaaaaaaaaaaa", "ip": "192.168.4.1", "mode": "AP", "last_seen": "x"},
                   {"id": "esp32-bbbbbbbbbbbb", "ip": "127.0.0.1", "mode": "STA", "last_seen": "x"}])
    try:
        finder = lp.CameraFinder(f"http://127.0.0.1:{api.server_address[1]}/api/v1/edge/cameras", TOKEN)
        assert wait_for(lambda: finder() is not None, 5)
        assert finder() == f"http://127.0.0.1:{board.port}/stream"      # the AP (setup mode) one is skipped
        assert finder.camera_id == "esp32-bbbbbbbbbbbb"
    finally:
        api.shutdown()


def test_reader_reconnects_after_the_board_restarts(board, monkeypatch):
    monkeypatch.setattr(lp, "STALL_S", 1.0)
    url = f"http://127.0.0.1:{board.port}/stream"
    reader = lp.LatestFrame(lambda: url)
    try:
        assert wait_for(lambda: reader.get()[1] is not None, 10)
        assert reader.current == url
        board.stop()                                    # board reboots ...
        time.sleep(1.5)
        board.start()                                   # ... and comes back on the same address
        seq = reader.get()[0]
        assert wait_for(lambda: reader.get()[0] > seq + 5, 15)
    finally:
        reader.stop()


def test_token_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("EDGE_TOKEN", "from-env")
    assert lp.read_edge_token() == "from-env"


def esp32_api() -> ThreadingHTTPServer:
    """:8080 of the firmware: every route needs Basic auth (WebServer.requestAuthentication)."""
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a) -> None:
            pass

        def do_GET(self) -> None:  # noqa: N802
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Login Required"')
            self.send_header("Content-Length", "0")
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_lan_scan_finds_the_board_by_its_ports(board, monkeypatch):
    api = esp32_api()
    try:
        monkeypatch.setattr(lp, "ESP32_STREAM_PORT", board.port)
        monkeypatch.setattr(lp, "ESP32_API_PORT", api.server_address[1])
        assert lp.scan_for_esp32(prefix="127.0.0", timeout=0.2) == ["127.0.0.1"]
        monkeypatch.setattr(lp, "ESP32_API_PORT", board.port)      # stream open but no firmware API
        assert lp.scan_for_esp32(prefix="127.0.0", timeout=0.2) == []
    finally:
        api.shutdown()


def test_finder_scans_the_lan_when_udp_is_silent(board, monkeypatch):
    monkeypatch.setattr(lp, "ESP32_STREAM_PORT", board.port)
    monkeypatch.setattr(lp, "FIND_EVERY_S", 0.1)
    monkeypatch.setattr(lp, "SCAN_AFTER_S", 0.3)
    monkeypatch.setattr(lp, "scan_for_esp32", lambda: ["127.0.0.1"])
    api = backend([])                                          # the backend heard nothing on UDP
    try:
        finder = lp.CameraFinder(f"http://127.0.0.1:{api.server_address[1]}/api/v1/edge/cameras", TOKEN)
        assert wait_for(lambda: finder() is not None, 5)
        assert finder() == f"http://127.0.0.1:{board.port}/stream"
        assert finder.via_scan
    finally:
        api.shutdown()


def board_api(password: str, status: int = 200):
    """:8080/output of the firmware: records the commands, answers with a distance."""
    import base64
    import urllib.parse
    got: list[dict] = []
    expected = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a) -> None:
            pass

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


def test_board_output_follows_the_ai_and_reads_the_distance(monkeypatch):
    server, got = board_api("pw")
    try:
        monkeypatch.setattr(lp, "ESP32_API_PORT", server.server_address[1])
        monkeypatch.setattr(lp.BoardOutput, "KEEPALIVE_S", 0.3)
        out = lp.BoardOutput("pw")
        out.set("127.0.0.1", "red", "beep")
        assert wait_for(lambda: got and got[-1] == {"led": "red", "buzzer": "beep"}, 5)
        assert wait_for(lambda: out.fresh_distance() == 63.5, 5)
        n = len(got)
        assert wait_for(lambda: len(got) > n, 3)               # keep-alive, board would turn off after 10 s
        out.set("127.0.0.1", "green", "off")
        assert wait_for(lambda: got[-1] == {"led": "green", "buzzer": "off"}, 5)
    finally:
        server.shutdown()


def test_board_output_with_a_wrong_password_sends_nothing(monkeypatch):
    server, got = board_api("right")
    try:
        monkeypatch.setattr(lp, "ESP32_API_PORT", server.server_address[1])
        out = lp.BoardOutput("wrong")
        out.set("127.0.0.1", "red", "off")
        time.sleep(1.2)
        assert got == [] and out.fresh_distance() is None
    finally:
        server.shutdown()


def test_board_ip_only_for_a_board_stream():
    assert lp.board_ip("http://192.168.1.5:81/stream") == "192.168.1.5"
    assert lp.board_ip("http://127.0.0.1:81/stream") is None          # a local relay, not the board
    assert lp.board_ip("datasets/raw/a.mp4") is None and lp.board_ip(0) is None and lp.board_ip(None) is None
