"""Tests for the direct MJPEG reader and the JPEG pass-through relay (no camera, no MediaPipe).

    cd edge
    python -m pytest tests -q
"""

from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture import mjpeg_reader  # noqa: E402
from posture.mjpeg_reader import MjpegReader, MultipartParser  # noqa: E402
from posture.mjpeg_relay import FrameRelay, start_relay  # noqa: E402

BOUNDARY = "123456789000000000000987654321"


def jpeg(value: int, size=(320, 240)) -> bytes:
    img = np.full((size[1], size[0], 3), value % 256, np.uint8)
    return cv2.imencode(".jpg", img)[1].tobytes()


def part(data: bytes, length: bool = True) -> bytes:
    head = f"\r\n--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
    if length:
        head += f"Content-Length: {len(data)}\r\n"
    return (head + "\r\n").encode() + data


# ---------------------------------------------------------------- parser
@pytest.mark.parametrize("step", [1, 7, 100, 10_000])
def test_parser_any_split(step):
    """TCP can cut the stream anywhere: same JPEGs whatever the read size."""
    frames = [jpeg(i * 40) for i in range(5)]
    stream = b"".join(part(f) for f in frames)
    p = MultipartParser(BOUNDARY)
    out = []
    for i in range(0, len(stream), step):
        out += p.feed(stream[i:i + step])
    out += p.feed(f"\r\n--{BOUNDARY}\r\n".encode())
    assert out == frames


def test_parser_without_content_length():
    frames = [jpeg(10), jpeg(200)]
    stream = b"".join(part(f, length=False) for f in frames) + f"\r\n--{BOUNDARY}\r\n".encode()
    assert MultipartParser(BOUNDARY).feed(stream) == frames


def test_parser_drops_truncated_and_junk_parts():
    good1, good2 = jpeg(30), jpeg(90)
    bad = good1[: len(good1) // 2]                          # Wi-Fi lost the end of the frame
    stream = (b"garbage before the first boundary" + part(good1)
              + f"\r\n--{BOUNDARY}\r\nContent-Length: {len(good1)}\r\n\r\n".encode() + bad
              + b"\x00" * (len(good1) - len(bad))          # padding so the length matches
              + part(b"not a jpeg at all") + part(good2))
    p = MultipartParser(BOUNDARY)
    assert p.feed(stream) == [good1, good2]
    assert p.dropped == 2


def test_parser_boundary_with_quotes_and_dashes():
    f = jpeg(1)
    assert MultipartParser(f'"--{BOUNDARY}"').feed(part(f)) == [f]


# ---------------------------------------------------------------- fake ESP32-CAM
class Board:
    """Speaks like firmware/app_httpd.cpp: chunked encoding, 3 chunks per frame."""

    def __init__(self, fps: float = 50):
        self.period = 1 / fps
        self.mode = "ok"                  # ok | close | hang
        self.sent: list[bytes] = []
        self.n = 0
        board = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def chunk(self, data: bytes) -> None:
                self.wfile.write(f"{len(data):X}\r\n".encode() + data + b"\r\n")

            def do_GET(self):
                if board.mode != "ok":                     # rebooting: refuse
                    self.close_connection = True
                    self.send_error(503)
                    return
                self.send_response(200)
                self.send_header("Content-Type", f"multipart/x-mixed-replace;boundary={BOUNDARY}")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                try:
                    while True:
                        if board.mode == "close":          # stream handler fails -> httpd closes
                            self.close_connection = True
                            return
                        if board.mode == "hang":           # reset without FIN: silence forever
                            time.sleep(30)
                            return
                        board.n += 1
                        data = jpeg(board.n * 7)
                        board.sent.append(data)
                        self.chunk(f"\r\n--{BOUNDARY}\r\n".encode())
                        self.chunk(f"Content-Type: image/jpeg\r\nContent-Length: {len(data)}\r\n\r\n".encode())
                        self.chunk(data)
                        self.wfile.flush()
                        time.sleep(board.period)
                except OSError:
                    pass

        class S(ThreadingHTTPServer):
            daemon_threads = True

        self.server = S(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/stream"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


def wait_for(cond, timeout=5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def board():
    b = Board()
    yield b
    b.close()


def test_reader_forwards_the_boards_bytes(board):
    got: list[bytes] = []
    r = MjpegReader(board.url, on_jpeg=got.append)
    try:
        assert wait_for(lambda: len(got) >= 10)
        assert all(g in board.sent for g in got)          # byte-identical, no re-encoding
        seq, frame = r.get()
        assert seq > 0 and frame is not None and frame.shape == (240, 320, 3)
    finally:
        r.stop()


def test_reader_decodes_only_on_demand(board, monkeypatch):
    calls = []
    real = mjpeg_reader.decode_jpeg
    monkeypatch.setattr(mjpeg_reader, "decode_jpeg", lambda b: calls.append(1) or real(b))
    r = MjpegReader(board.url)
    try:
        assert wait_for(lambda: r.frames >= 20)
        r.get()
        r.get()                                            # same frame: not decoded again
        assert len(calls) == 1
    finally:
        r.stop()


def test_reader_reconnects_after_the_board_closes(board):
    r = MjpegReader(board.url)
    try:
        assert wait_for(lambda: r.frames >= 5)
        board.mode = "close"
        time.sleep(0.5)
        board.mode = "ok"
        back = time.monotonic()
        before = r.frames
        assert wait_for(lambda: r.frames > before + 3, timeout=3)
        assert time.monotonic() - back < 1.5
    finally:
        r.stop()


def test_reader_reconnects_after_a_silent_hang(board, monkeypatch):
    """Board reset by a brown-out: the old link never closes; the reader must notice by itself."""
    r = MjpegReader(board.url, stall_s=1.0)
    try:
        assert wait_for(lambda: r.frames >= 5)
        board.mode = "hang"
        time.sleep(0.2)
        board.mode = "ok"                                  # board is back, old link still silent
        before = r.frames
        t0 = time.monotonic()
        assert wait_for(lambda: r.frames > before + 3, timeout=4)
        assert time.monotonic() - t0 < 2.5                 # stall_s + backoff, not FFmpeg's 5 s + 3 s
    finally:
        r.stop()


def test_reader_rejects_a_non_mjpeg_url():
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = b"<html>camera index</html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = MjpegReader(f"http://127.0.0.1:{srv.server_address[1]}/")
    try:
        time.sleep(0.8)
        assert r.frames == 0 and r.get() == (0, None)
        assert r.reconnects >= 1
    finally:
        r.stop()
        srv.shutdown()


# ---------------------------------------------------------------- relay pass-through
def read_parts(url: str, n: int, timeout: float = 5) -> list[bytes]:
    parts = []
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        while len(parts) < n:
            line = resp.readline()
            if line.startswith(b"Content-Length:"):
                length = int(line.split(b":")[1])
                resp.readline()
                parts.append(resp.read(length))
    return parts


def test_relay_forwards_jpeg_unchanged_and_sends_the_first_frame_at_once():
    relay = FrameRelay()
    server = start_relay(relay, 0, "test", host="127.0.0.1")
    try:
        frame = jpeg(123)
        relay.publish_jpeg(frame)                          # camera silent after this one frame
        t0 = time.monotonic()
        parts = read_parts(f"http://127.0.0.1:{server.server_address[1]}/stream", 1)
        assert parts == [frame]
        assert time.monotonic() - t0 < 1.0                 # not after the next camera frame
    finally:
        relay.stop()
        server.shutdown()


def test_relay_keepalive_while_the_camera_is_silent(monkeypatch):
    from posture import mjpeg_relay
    monkeypatch.setattr(mjpeg_relay, "STREAM_WAIT_S", 0.2)
    relay = FrameRelay()
    server = start_relay(relay, 0, "test", host="127.0.0.1")
    try:
        relay.publish_jpeg(jpeg(5))
        parts = read_parts(f"http://127.0.0.1:{server.server_address[1]}/stream", 3, timeout=3)
        assert len(parts) == 3 and len(set(parts)) == 1
    finally:
        relay.stop()
        server.shutdown()


def test_relay_drops_a_viewer_that_stops_reading(monkeypatch):
    """A tab on a phone that lost Wi-Fi: the viewer thread must not hang forever."""
    from posture import mjpeg_relay
    monkeypatch.setattr(mjpeg_relay, "SEND_TIMEOUT_S", 0.5)
    relay = FrameRelay()
    server = start_relay(relay, 0, "test", host="127.0.0.1")
    stop = threading.Event()

    def feed():
        big = jpeg(77, size=(1280, 960)) + b"\x00" * 200_000
        while not stop.is_set():
            relay.publish_jpeg(big)
            time.sleep(0.01)

    threading.Thread(target=feed, daemon=True).start()
    s = socket.create_connection(("127.0.0.1", server.server_address[1]))
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    s.sendall(b"GET /stream HTTP/1.1\r\nHost: x\r\n\r\n")      # ... and never read
    try:
        assert wait_for(lambda: relay.viewers == 1, 2)
        assert wait_for(lambda: relay.viewers == 0, 6)
    finally:
        stop.set()
        s.close()
        relay.stop()
        server.shutdown()
