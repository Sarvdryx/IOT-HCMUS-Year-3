"""Tests for the MJPEG relay of the edge worker (no camera, no MediaPipe).

    cd edge
    python -m pytest tests -q
"""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from posture.mjpeg_relay import BOUNDARY, FrameRelay, start_relay  # noqa: E402


@pytest.fixture()
def relay_server():
    relay = FrameRelay()
    server = start_relay(relay, 0, "http://192.168.1.88:81/stream", host="127.0.0.1")
    base = f"http://127.0.0.1:{server.server_address[1]}"
    stop = threading.Event()

    def feed() -> None:                      # the worker publishing camera frames
        i = 0
        while not stop.is_set():
            frame = np.full((240, 320, 3), i % 256, dtype=np.uint8)
            relay.publish(frame)
            i += 1
            time.sleep(0.02)

    threading.Thread(target=feed, daemon=True).start()
    yield relay, base
    stop.set()
    relay.stop()
    server.shutdown()


def read_jpeg_parts(url: str, n: int) -> list[bytes]:
    """Read `n` JPEG parts from a multipart/x-mixed-replace stream."""
    parts: list[bytes] = []
    with urllib.request.urlopen(url, timeout=5) as resp:
        assert resp.headers["Content-Type"] == f"multipart/x-mixed-replace;boundary={BOUNDARY}"
        while len(parts) < n:
            line = resp.readline()
            if line.startswith(b"Content-Length:"):
                length = int(line.split(b":")[1])
                resp.readline()                  # blank line before the JPEG
                parts.append(resp.read(length))
    return parts


def test_two_viewers_get_frames_at_the_same_time(relay_server):
    relay, base = relay_server
    results: dict[int, list[bytes]] = {}

    def viewer(k: int) -> None:
        results[k] = read_jpeg_parts(f"{base}/stream", 3)

    threads = [threading.Thread(target=viewer, args=(k,)) for k in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert sorted(results) == [0, 1]
    for parts in results.values():
        assert len(parts) == 3
        assert all(p.startswith(b"\xff\xd8") and p.endswith(b"\xff\xd9") for p in parts)   # whole JPEGs


def test_capture_and_status(relay_server):
    relay, base = relay_server
    time.sleep(0.1)
    with urllib.request.urlopen(f"{base}/capture", timeout=5) as resp:
        assert resp.headers["Content-Type"] == "image/jpeg"
        assert resp.read().startswith(b"\xff\xd8")
    with urllib.request.urlopen(f"{base}/status", timeout=5) as resp:
        info = json.loads(resp.read())
    assert info["relay"] is True and info["frames"] > 0
    assert "fake" not in info                    # live_posture.py must not treat it as fake_esp32


def test_viewer_count_goes_back_to_zero(relay_server):
    relay, base = relay_server
    read_jpeg_parts(f"{base}/stream", 1)
    for _ in range(50):
        if relay.viewers == 0:
            break
        time.sleep(0.05)
    assert relay.viewers == 0


def test_no_encoding_without_viewers():
    relay = FrameRelay()
    relay.publish(np.zeros((10, 10, 3), dtype=np.uint8))
    assert relay._jpeg is None                   # nobody watching: no JPEG work
    assert relay.snapshot() is not None          # /capture still works
