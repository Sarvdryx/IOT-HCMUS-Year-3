# Gửi lệnh xoay servo tới ESP32-CAM.
from ipaddress import IPv4Address
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.monitoring import Device
from app.schemas.monitoring import ServoAngles, ServoMove
from app.schemas.wifi import LAN_NETWORKS
from app.services.live_state import live_store
from app.services.monitoring import ONLINE_S


# Lấy IP board từ trạng thái trực tiếp của thiết bị.
def _stream_ip(source: str) -> IPv4Address | None:
    try:
        url = urlsplit(source)
        if url.scheme not in ("http", "https") or url.path.rstrip("/") != "/stream" or url.username is not None:
            return None
        ip = IPv4Address(url.hostname or "")
    except ValueError:
        return None
    return ip if any(ip in network for network in LAN_NETWORKS) else None


# Gửi POST /servo tới board và trả về góc mới.
async def control(
    db: AsyncSession, user_id: int, device_uuid: str, move: ServoMove | None = None,
) -> ServoAngles:
    edge_key = await db.scalar(select(Device.edge_key).where(Device.uuid == device_uuid, Device.owner_id == user_id))
    if edge_key is None:
        raise HTTPException(404, "Không tìm thấy thiết bị của bạn.")

    runtime = live_store.devices.get(edge_key)
    if runtime is None or runtime.state is None or (live_store.age(runtime) or 0) >= ONLINE_S:
        raise HTTPException(409, "Đang chờ edge worker của thiết bị trực tuyến.")
    ip = _stream_ip(runtime.state.source)
    if ip is None:
        raise HTTPException(409, "Thiết bị cần dùng luồng /stream từ IP nội mạng của ESP32-CAM.")

    password = settings.ESP32_API_PASSWORD
    if not password or not password.get_secret_value():
        raise HTTPException(503, "Backend chưa cấu hình ESP32_API_PASSWORD.")

    url = f"http://{ip}:8080/servo"
    auth = httpx.BasicAuth("admin", password.get_secret_value())
    try:
        async with httpx.AsyncClient(timeout=2, trust_env=False, follow_redirects=False, auth=auth) as client:
            if move is None:
                response = await client.get(url)
            else:
                response = await client.post(url, data=move.form())
    except httpx.RequestError:
        raise HTTPException(502, "Không kết nối được API servo của ESP32-CAM qua cổng 8080.") from None

    if response.status_code == 404:
        raise HTTPException(502, "ESP32-CAM chưa có API servo. Hãy nạp firmware đã cập nhật.")
    if response.status_code in (401, 403):
        raise HTTPException(502, "ESP32-CAM từ chối mật khẩu API của backend.")
    if response.status_code == 400 and move is not None and move.direction is None:
        raise HTTPException(502, "ESP32-CAM chưa hỗ trợ đặt góc trực tiếp. Hãy nạp firmware mới.")
    if response.status_code == 503:
        raise HTTPException(502, "Servo trên ESP32-CAM chưa khởi tạo được.")
    if not response.is_success:
        raise HTTPException(502, "ESP32-CAM không nhận được lệnh servo.")
    try:
        return ServoAngles.model_validate_json(response.content)
    except ValueError:
        raise HTTPException(502, "ESP32-CAM trả về góc servo không hợp lệ.") from None
