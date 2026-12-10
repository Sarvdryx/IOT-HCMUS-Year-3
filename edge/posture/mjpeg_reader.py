"""Read the ESP32-CAM MJPEG stream directly, without OpenCV/FFmpeg.

Why not cv2.VideoCapture: it decodes every frame (also those the AI skips), the relay then had
to re-encode it for the website (quality loss, CPU), and a link that hangs without closing
(board reset by a brown-out, Wi-Fi gone) blocked read() for the whole FFmpeg timeout.

Here the reader thread only cuts the multipart stream into JPEG byte strings:
  * every complete JPEG goes to `on_jpeg` as is (the relay forwards the board's own bytes:
    full camera frame rate, original quality, no encoding);
  * the AI asks for the newest frame with `get()`, decoded once, on demand (frames the AI is
    too slow for are never decoded);
  * no byte for STALL_S -> the link is dropped and reopened, with a short backoff.

The firmware (firmware/app_httpd.cpp) sends HTTP/1.1 chunked encoding, each part with a
Content-Length; parts without Content-Length are cut at the next boundary (other cameras).
"""

from __future__ import annotations

import http.client
import re
import socket
import threading
import time
import urllib.parse
from collections.abc import Callable
from datetime import datetime

import cv2
import numpy as np

STALL_S = 2.0                     # no data for this long -> reconnect
CONNECT_TIMEOUT_S = 3.0
BACKOFF_S = (0.2, 0.5, 1.0)       # wait before reconnect attempt 1, 2, 3+ (a reboot takes ~3 s)
MAX_PART = 4 * 1024 * 1024        # a part bigger than this is garbage -> resync
SOI, EOI = b"\xff\xd8", b"\xff\xd9"


def _log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


class MultipartParser:
    """Incremental multipart/x-mixed-replace parser: feed bytes, get complete JPEGs back.

    Tolerates: missing Content-Length, extra CRLFs, a truncated or corrupted part (dropped,
    then resynchronised on the next boundary), and junk before the first boundary.
    """

    def __init__(self, boundary: str):
        b = boundary.strip().strip('"')
        self.delim = b"--" + (b[2:] if b.startswith("--") else b).encode()
        self.buf = bytearray()
        self.dropped = 0              # parts thrown away (not a complete JPEG)

    def feed(self, data: bytes) -> list[bytes]:
        self.buf += data
        out: list[bytes] = []
        while True:
            start = self.buf.find(self.delim)
            if start < 0:
                # keep only a tail that could hold the start of a boundary
                if len(self.buf) > len(self.delim):
                    del self.buf[:len(self.buf) - len(self.delim)]
                return out
            head_end = self.buf.find(b"\r\n\r\n", start)
            if head_end < 0:
                if len(self.buf) - start > 4096:          # no header end in 4 KB: not a header
                    del self.buf[:start + len(self.delim)]
                    continue
                if start:
                    del self.buf[:start]
                return out
            headers = bytes(self.buf[start + len(self.delim):head_end]).decode("latin-1").lower()
            body_at = head_end + 4
            length = None
            for line in headers.split("\r\n"):
                key, _, value = line.partition(":")
                if key.strip() == "content-length" and value.strip().isdigit():
                    length = int(value.strip())
            if length is not None and 0 < length <= MAX_PART:
                if len(self.buf) < body_at + length:
                    if start:
                        del self.buf[:start]
                    return out
                part = bytes(self.buf[body_at:body_at + length])
                del self.buf[:body_at + length]
            else:
                nxt = self.buf.find(self.delim, body_at)
                if nxt < 0:
                    if len(self.buf) - body_at > MAX_PART:
                        self.dropped += 1
                        del self.buf[:body_at]
                    elif start:
                        del self.buf[:start]
                    return out
                part = bytes(self.buf[body_at:nxt]).rstrip(b"\r\n")
                del self.buf[:nxt]
            if part.startswith(SOI) and part.rstrip(b"\r\n\x00").endswith(EOI):
                out.append(part)
            else:
                self.dropped += 1


def decode_jpeg(jpeg: bytes) -> np.ndarray | None:
    img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    return img if img is not None and img.size else None


class MjpegReader:
    """Same interface as live_posture.LatestFrame (get / current / last_frame_at / stop)."""

    def __init__(self, source: str | Callable[[], str | None],
                 on_jpeg: Callable[[bytes], None] | None = None, stall_s: float = STALL_S):
        self._source_fn = source if callable(source) else (lambda: source)
        self.on_jpeg = on_jpeg
        self.stall_s = stall_s
        self.current: str | None = None
        self.last_frame_at = 0.0
        self.running = True
        self._lock = threading.Lock()
        self._jpeg: bytes | None = None
        self._seq = 0
        self._decoded_seq = -1
        self._frame: np.ndarray | None = None
        self._frame_seq = 0
        # stats
        self.frames = 0
        self.bytes = 0
        self.reconnects = 0
        self.corrupt = 0              # JPEGs that did not decode
        self.parts_dropped = 0        # multipart parts that were not a complete JPEG
        self._got = False
        threading.Thread(target=self._run, daemon=True, name="mjpeg-reader").start()

    # ------------------------------------------------------------ consumers
    def get(self) -> tuple[int, np.ndarray | None]:
        """Newest frame, decoded once. A JPEG that does not decode is skipped (previous frame kept)."""
        with self._lock:
            seq, jpeg = self._seq, self._jpeg
        if seq != self._decoded_seq and jpeg is not None:
            img = decode_jpeg(jpeg)
            self._decoded_seq = seq
            if img is None:
                self.corrupt += 1
            else:
                self._frame, self._frame_seq = img, seq
        return self._frame_seq, self._frame

    def jpeg(self) -> tuple[int, bytes | None]:
        with self._lock:
            return self._seq, self._jpeg

    def label(self) -> str:
        return ""

    def stop(self) -> None:
        self.running = False

    # ------------------------------------------------------------ reader thread
    def _run(self) -> None:
        failures = 0
        said = ""
        while self.running:
            url = self._source_fn()
            if url is None:
                time.sleep(0.3)
                continue
            if url != self.current:
                if self.current is not None:
                    _log(f"Camera source changed -> {url}")
                self.current = url
            self._got = False
            try:
                self._session(url)
            except (OSError, http.client.HTTPException, ValueError) as exc:
                msg = f"{url}: {exc.__class__.__name__}: {exc}"
                if msg != said:
                    _log(f"Camera stream {msg}; reconnecting ...")
                    said = msg
            if self._got:                  # the link worked before it broke: retry fast again
                failures = 0
                said = ""
            if not self.running:
                break
            self.reconnects += 1
            time.sleep(BACKOFF_S[min(failures, len(BACKOFF_S) - 1)])
            failures += 1

    def _session(self, url: str) -> None:
        """One connection, until it breaks (exception) or the source changes. Sets self._got
        when at least one frame arrived."""
        u = urllib.parse.urlsplit(url)
        conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=CONNECT_TIMEOUT_S)
        parser: MultipartParser | None = None
        try:
            conn.request("GET", (u.path or "/") + (f"?{u.query}" if u.query else ""),
                         headers={"Connection": "keep-alive", "Cache-Control": "no-cache"})
            resp = conn.getresponse()
            if resp.status != 200:
                raise ValueError(f"HTTP {resp.status}")
            ctype = resp.getheader("Content-Type", "")
            m = re.search(r"boundary=([^;\s]+)", ctype, re.IGNORECASE)
            if "multipart" not in ctype.lower() or not m:
                raise ValueError(f"not an MJPEG stream (Content-Type {ctype!r})")
            boundary = m.group(1)
            parser = MultipartParser(boundary)
            sock = conn.sock
            if sock is not None:
                sock.settimeout(self.stall_s)              # no byte for stall_s -> socket.timeout
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 18)
            _log(f"Reading {url}")
            last_jpeg_at = time.monotonic()
            while self.running and self._source_fn() == url:
                data = resp.read1(65536)
                if not data:
                    raise ValueError("stream closed by the camera")
                self.bytes += len(data)
                for jpeg in parser.feed(data):
                    self._got = True
                    now = last_jpeg_at = time.monotonic()
                    with self._lock:
                        self._jpeg, self._seq = jpeg, self._seq + 1
                    self.last_frame_at = now
                    self.frames += 1
                    if self.on_jpeg is not None:
                        self.on_jpeg(jpeg)
                if time.monotonic() - last_jpeg_at > self.stall_s:
                    raise ValueError(f"no complete frame for {self.stall_s:.0f} s")   # bytes but no JPEG
        except socket.timeout as exc:
            raise ValueError(f"no data for {self.stall_s:.0f} s") from exc
        finally:
            conn.close()
            if parser is not None:
                self.parts_dropped += parser.dropped
