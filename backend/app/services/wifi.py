# Nghe UDP từ ESP32-CAM để nhận nhật ký và tự dò camera, gửi cấu hình Wi-Fi xuống board.
import asyncio
import logging
import re
import socket
from collections import deque
from datetime import datetime, timezone
from ipaddress import IPv4Address
from time import monotonic

import httpx
from fastapi import HTTPException

from app.schemas.wifi import LAN_NETWORKS, CameraDiscovery, DiscoveredCamera, WifiChange, WifiLog, WifiLogs, WifiResult

logger = logging.getLogger(__name__)

CAMERA_TTL_SECONDS = 20
MAX_CAMERAS = 64
WIFI_STATUS = re.compile(r"^\[wifi-status\] mode=(STA|AP) ip=(\S+)(?: device_id=(\S+))? ")


# Dịch vụ nghe UDP cổng 4210.
class WifiMonitor(asyncio.DatagramProtocol):
    # Khởi tạo bộ đệm nhật ký và danh sách camera.
    def __init__(self) -> None:
        self.transport: asyncio.DatagramTransport | None = None
        self.entries: deque[WifiLog] = deque(maxlen=500)
        self.secrets: deque[str] = deque(maxlen=100)
        self.cursor = 0
        self.port = 4210
        self.error: str | None = None
        self.cameras: dict[str, tuple[DiscoveredCamera, float]] = {}

    # Mở socket UDP.
    async def start(self, port: int) -> None:
        self.port = port
        try:
            transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: self, local_addr=("0.0.0.0", port), family=socket.AF_INET,
            )
            self.transport = transport
            self.error = None
        except OSError:
            self.error = "Không mở được cổng UDP. Dừng wifi_log_monitor.py và chạy backend với 1 worker."
            logger.warning("Cannot bind Wi-Fi UDP monitor on port %s", port)

    # Đóng socket và xóa dữ liệu.
    def close(self) -> None:
        if self.transport:
            self.transport.close()
            self.transport = None
        self.entries.clear()
        self.secrets.clear()
        self.cameras.clear()

    # Che mật khẩu và secret trong một dòng nhật ký.
    def redact(self, message: str) -> str:
        for secret in sorted(self.secrets, key=len, reverse=True):
            message = message.replace(secret, "[hidden]")
        return re.sub(r'(?i)((?:password|passwd|pwd|psk)\s*[:=]\s*).*', r'\1[hidden]', message)

    # Ghi nhớ các secret và che chúng trong nhật ký đã lưu.
    def remember(self, *secrets: str) -> None:
        self.secrets.extend(secret for secret in secrets if secret)
        for entry in self.entries:
            entry.message = self.redact(entry.message)

    # Xử lý một gói UDP nhận được.
    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        message = data[:2048].decode("utf-8", errors="replace")
        timestamp = datetime.now(timezone.utc).isoformat()
        self.discover_camera(message, addr[0], timestamp)
        self.cursor += 1
        self.entries.append(WifiLog(
            id=self.cursor, timestamp=timestamp,
            source_ip=addr[0], message=self.redact(message),
        ))

    # Bỏ camera đã lâu không báo danh.
    def prune_cameras(self, now: float) -> None:
        self.cameras = {key: item for key, item in self.cameras.items() if now - item[1] < CAMERA_TTL_SECONDS}

    # Ghi nhận camera từ gói báo danh.
    def discover_camera(self, message: str, source_ip: str, timestamp: str) -> None:
        now = monotonic()
        self.prune_cameras(now)
        match = WIFI_STATUS.match(message)
        if not match:
            return
        mode, reported_ip, device_id = match.groups()
        try:
            ip = IPv4Address(reported_ip)
        except ValueError:
            return
        if str(ip) != source_ip or not any(ip in net for net in LAN_NETWORKS):
            return
        if device_id is not None and not re.fullmatch(r"[0-9a-fA-F]{12}", device_id):
            return
        key = f"esp32-{device_id.lower()}" if device_id else f"ip-{ip}"
        if key not in self.cameras and len(self.cameras) >= MAX_CAMERAS:
            oldest = min(self.cameras, key=lambda item: self.cameras[item][1])
            del self.cameras[oldest]
        self.cameras[key] = (DiscoveredCamera(id=key, ip=str(ip), mode=mode, last_seen=timestamp), now)

    # Danh sách camera hiện có.
    def camera_snapshot(self) -> CameraDiscovery:
        self.prune_cameras(monotonic())
        return CameraDiscovery(
            listening=self.transport is not None, port=self.port, error=self.error,
            cameras=sorted((item[0] for item in self.cameras.values()), key=lambda camera: camera.id),
        )

    # Nhật ký UDP hiện có.
    def snapshot(self, after: int) -> WifiLogs:
        if after > self.cursor:
            after = 0
        return WifiLogs(listening=self.transport is not None, port=self.port, error=self.error,
                        cursor=self.cursor, entries=[e for e in self.entries if e.id > after])


monitor = WifiMonitor()


# Gửi SSID và mật khẩu mới tới POST /wifi của board.
async def change_wifi(payload: WifiChange, client: httpx.AsyncClient) -> WifiResult:
    password = payload.password.get_secret_value()
    admin_password = payload.admin_password.get_secret_value()
    monitor.remember(password, admin_password)
    try:
        response = await client.post(
            f"http://{payload.ip}:8080/wifi",
            data={"ssid": payload.ssid, "password": password},
            auth=httpx.BasicAuth("admin", admin_password),
        )
    except (httpx.ReadTimeout, httpx.ReadError, httpx.RemoteProtocolError):
        return WifiResult(status="unconfirmed", message="Kết nối bị ngắt khi chờ phản hồi. ESP32 có thể đang đổi mạng; kiểm tra log UDP hoặc IP mới trước khi gửi lại.")
    except httpx.RequestError:
        raise HTTPException(502, "Không kết nối được ESP32-CAM. Kiểm tra IP, cổng 8080 và mạng của máy chạy backend.") from None
    if response.status_code in (401, 403):
        raise HTTPException(400, "Mật khẩu API ESP32-CAM không đúng hoặc thiết bị từ chối quyền truy cập.")
    if not response.is_success:
        raise HTTPException(502, f"ESP32-CAM từ chối yêu cầu (HTTP {response.status_code}).")
    return WifiResult(status="accepted", message="ESP32-CAM đã nhận cấu hình. Chờ log xác nhận kết nối Wi-Fi mới; IP có thể thay đổi.")
