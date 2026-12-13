# Điều khiển LED và còi trên ESP32-CAM theo kết quả AI, đồng thời đọc khoảng cách HC-SR04 board trả về.
from __future__ import annotations

import base64
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from posture import camera_finder
from posture.camera_finder import Logger


# Luồng nền gửi POST /output tới board khi trạng thái đổi và gửi lại định kỳ để giữ kết nối.
class BoardOutput:
    KEEPALIVE_S = 3.0

    # Tạo header Basic auth và chạy luồng gửi lệnh.
    def __init__(self, password: str):
        self._auth = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()
        self._want: tuple[str | None, str, str] = (None, "off", "off")
        self._sent: tuple | None = None
        self._sent_at = 0.0
        self._cond = threading.Condition()
        self._log = Logger()
        self._pause_until = 0.0
        self.distance: float | None = None
        self.distance_at = 0.0
        self.ok_at = 0.0
        threading.Thread(target=self._run, daemon=True).start()

    # Đặt trạng thái LED và còi mong muốn cho board ở địa chỉ ip.
    def set(self, ip: str | None, led: str, buzzer: str) -> None:
        with self._cond:
            if (ip, led, buzzer) != self._want:
                self._want = (ip, led, buzzer)
                self._cond.notify()

    # Board có nhận lệnh trong khoảng max_age giây gần đây không.
    def reachable(self, max_age: float = 10.0) -> bool:
        return time.monotonic() - self.ok_at < max_age

    # Khoảng cách đo được gần đây, None nếu số liệu cũ hơn hai chu kỳ gửi lệnh.
    def fresh_distance(self, max_age: float = 2 * KEEPALIVE_S) -> float | None:
        return self.distance if time.monotonic() - self.distance_at < max_age else None

    # Vòng lặp nền gửi lệnh và xử lý lỗi 401, 404, mất mạng.
    def _run(self) -> None:
        while True:
            with self._cond:
                self._cond.wait(0.5)
                want = self._want
            ip, led, buzzer = want
            now = time.monotonic()
            if ip is None or now < self._pause_until:
                continue
            if want == self._sent and now - self._sent_at < self.KEEPALIVE_S:
                continue
            port = camera_finder.ESP32_API_PORT
            body = urllib.parse.urlencode({"led": led, "buzzer": buzzer}).encode()
            req = urllib.request.Request(f"http://{ip}:{port}/output", data=body, method="POST",
                                         headers={"Authorization": self._auth})
            try:
                with camera_finder.DIRECT.open(req, timeout=2) as resp:
                    info = json.loads(resp.read() or b"{}")
                self._sent, self._sent_at = want, now
                self.ok_at = now
                dist = info.get("distance_cm")
                self.distance = float(dist) if isinstance(dist, (int, float)) else None
                self.distance_at = now
                self._log.say(f"Board LED {led}, buzzer {buzzer}")
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    self._log.say("The ESP32-CAM firmware has no /output yet: flash firmware/ to drive its LED "
                                  "and buzzer (retry in 30 s)")
                    self._pause_until = now + 30
                elif exc.code == 401:
                    self._log.say("ESP32-CAM refused ESP32_API_PASSWORD (backend/.env must equal "
                                  "CONFIG_PASSWORD in firmware/Config.h); retry in 30 s")
                    self._pause_until = now + 30
                else:
                    self._log.say(f"POST /output on the ESP32-CAM failed: HTTP {exc.code}")
            except (urllib.error.URLError, OSError, ValueError) as exc:
                self._log.say(f"Cannot reach the ESP32-CAM API at {ip}:{port} ({exc})")
