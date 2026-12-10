# Tìm ESP32-CAM trong mạng LAN: hỏi backend danh sách camera đã nghe qua UDP, không có thì quét LAN.
from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from posture.mjpeg_relay import lan_ip

ESP32_STREAM_PORT = 81
ESP32_API_PORT = 8080
FIND_EVERY_S = 3.0
SCAN_AFTER_S = 10.0
SCAN_EVERY_S = 30.0

DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# Ghi log có giờ, bỏ qua nếu trùng câu vừa in.
class Logger:
    # Khởi tạo câu log gần nhất.
    def __init__(self) -> None:
        self._said = ""

    # In thông báo một lần cho mỗi nội dung mới.
    def say(self, msg: str) -> None:
        if msg != self._said:
            print(f"[{datetime.now():%H:%M:%S}] {msg}")
            self._said = msg


# Kiểm tra cổng TCP trên máy ip có đang mở không.
def port_open(ip: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


# Xác nhận máy ip chạy firmware của nhóm: cổng 8080 trả 401 kèm Basic auth.
def is_esp32_api(ip: str, timeout: float = 1.5) -> bool:
    try:
        DIRECT.open(f"http://{ip}:{ESP32_API_PORT}/status", timeout=timeout)
    except urllib.error.HTTPError as exc:
        return exc.code == 401 and "basic" in (exc.headers.get("WWW-Authenticate") or "").lower()
    except (urllib.error.URLError, OSError):
        return False
    return False


# Quét dải /24 của máy này, trả về các IP vừa mở cổng stream vừa có API firmware.
def scan_for_esp32(prefix: str | None = None, timeout: float = 0.5) -> list[str]:
    skip = set()
    if prefix is None:
        me = lan_ip()
        if me.startswith("127."):
            return []
        prefix, skip = me.rsplit(".", 1)[0], {me}
    hosts = [f"{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" not in skip]
    with ThreadPoolExecutor(max_workers=64) as pool:
        opened = list(pool.map(lambda h: port_open(h, ESP32_STREAM_PORT, timeout), hosts))
    return [h for h, ok in zip(hosts, opened) if ok and is_esp32_api(h)]


# Lấy IP board từ URL stream dạng http://ip:81/stream, trả None nếu không phải board.
def board_ip(source) -> str | None:
    if isinstance(source, str) and source.startswith("http") and source.rstrip("/").endswith("/stream"):
        host = source.split("//", 1)[1].split("/", 1)[0].split(":")[0]
        return None if host in ("127.0.0.1", "localhost") else host
    return None


# Luồng nền giữ URL stream của ESP32-CAM hiện tại, gọi đối tượng sẽ trả về URL đó.
class CameraFinder:
    # Lưu URL backend, token và chạy luồng tìm camera.
    def __init__(self, cameras_url: str, token: str):
        self.url, self.token = cameras_url, token
        self.camera_id: str | None = None
        self.stream: str | None = None
        self.via_scan = False
        self.healthy = lambda: False
        self._log = Logger()
        threading.Thread(target=self._run, daemon=True).start()

    # Hỏi backend các camera chế độ STA đã tự báo danh qua UDP.
    def _announced(self) -> list[dict]:
        try:
            req = urllib.request.Request(self.url, headers={"X-Edge-Token": self.token})
            with urllib.request.urlopen(req, timeout=3) as resp:
                info = json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            self._log.say(f"GET {self.url} failed: HTTP {exc.code}" + (" (wrong EDGE_TOKEN?)" if exc.code == 401 else ""))
            return []
        except (urllib.error.URLError, OSError, ValueError) as exc:
            self._log.say(f"Backend not reachable at {self.url} ({exc}); is it running?")
            return []
        if not info.get("listening"):
            self._log.say(f"Backend is not listening on UDP {info.get('port')}: {info.get('error') or ''}")
        return [c for c in info.get("cameras", []) if c.get("mode") == "STA"]

    # Chọn camera có id và ip cho trước làm nguồn hiện tại.
    def _use(self, camera_id: str, ip: str, via_scan: bool, note: str = "") -> None:
        stream = f"http://{ip}:{ESP32_STREAM_PORT}/stream"
        if stream != self.stream:
            self._log.say(f"ESP32-CAM {camera_id} at {ip}{note}")
        self.camera_id, self.stream, self.via_scan = camera_id, stream, via_scan

    # Vòng lặp nền: ưu tiên camera backend báo, im lặng lâu thì quét LAN.
    def _run(self) -> None:
        silent_since = time.monotonic()
        next_scan = 0.0
        while True:
            cams = self._announced()
            now = time.monotonic()
            if cams:
                silent_since = now
                cam = next((c for c in cams if c["id"] == self.camera_id), cams[0])
                self._use(cam["id"], cam["ip"], False,
                          f" ({len(cams)} cameras, using the first)" if len(cams) > 1 else "")
            elif now - silent_since < SCAN_AFTER_S:
                if self.stream is None:
                    self._log.say("Waiting for an ESP32-CAM on the Wi-Fi (it announces itself every 5 s) ...")
            elif now >= next_scan:
                next_scan = now + SCAN_EVERY_S
                ip = self.stream.split("//")[1].split(":")[0] if self.stream else None
                if not (ip and (self.healthy() or port_open(ip, ESP32_STREAM_PORT, 2.0))):
                    self._log.say("No UDP announcement from an ESP32-CAM (router or firewall drops it); "
                                  "looking for it on the LAN ...")
                    found = scan_for_esp32()
                    if found:
                        self._use(f"ip-{found[0]}", found[0], True, " (found on the LAN, not via UDP)")
                    else:
                        self._log.say("No ESP32-CAM found on this network; is it on the same Wi-Fi? "
                                      f"Next try in {SCAN_EVERY_S:.0f} s")
            time.sleep(FIND_EVERY_S)

    # Trả về URL stream hiện tại hoặc None khi chưa tìm thấy.
    def __call__(self) -> str | None:
        return self.stream
