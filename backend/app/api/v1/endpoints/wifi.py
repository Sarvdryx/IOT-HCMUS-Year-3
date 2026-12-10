# Endpoint cấu hình Wi-Fi cho ESP32-CAM và dò camera trong mạng.
import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from app.api.deps import CurrentUser
from app.schemas.wifi import CameraDiscovery, WifiChange, WifiLogs, WifiResult
from app.services.wifi import change_wifi, monitor


# Route ẩn mật khẩu Wi-Fi khỏi thông báo lỗi validate.
class SecretSafeRoute(APIRoute):
    # Bọc handler gốc để lọc dữ liệu nhạy cảm.
    def get_route_handler(self):
        handler = super().get_route_handler()

        # Gọi handler gốc, bỏ giá trị đầu vào khỏi lỗi 422.
        async def safe_handler(request: Request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
                raise HTTPException(422, detail=errors) from None

        return safe_handler


router = APIRouter(prefix="/esp32", tags=["esp32-wifi"], route_class=SecretSafeRoute)


# Gửi SSID và mật khẩu Wi-Fi mới xuống ESP32-CAM.
@router.post("/wifi", response_model=WifiResult)
async def update_wifi(payload: WifiChange, user: CurrentUser) -> WifiResult:
    async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
        return await change_wifi(payload, client)


# Nhật ký UDP mà ESP32-CAM gửi về.
@router.get("/wifi/logs", response_model=WifiLogs)
async def wifi_logs(user: CurrentUser, after: int = Query(0, ge=0)) -> WifiLogs:
    return monitor.snapshot(after)


# Danh sách ESP32-CAM đã tự báo danh qua UDP.
@router.get("/cameras", response_model=CameraDiscovery)
async def discover_cameras(user: CurrentUser) -> CameraDiscovery:
    return monitor.camera_snapshot()
