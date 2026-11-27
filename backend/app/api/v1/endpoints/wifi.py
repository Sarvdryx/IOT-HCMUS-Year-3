"""ESP32-CAM Wi-Fi provisioning and LAN camera discovery, for any signed-in user."""

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from app.api.deps import CurrentUser
from app.schemas.wifi import CameraDiscovery, WifiChange, WifiLogs, WifiResult
from app.services.wifi import change_wifi, monitor

class SecretSafeRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def safe_handler(request: Request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # FastAPI normally echoes invalid input, including password fields.
                errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
                raise HTTPException(422, detail=errors) from None

        return safe_handler


router = APIRouter(prefix="/esp32", tags=["esp32-wifi"], route_class=SecretSafeRoute)


@router.post("/wifi", response_model=WifiResult)
async def update_wifi(payload: WifiChange, user: CurrentUser) -> WifiResult:
    # Never use environment proxies or follow device redirects with credentials.
    async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
        return await change_wifi(payload, client)


@router.get("/wifi/logs", response_model=WifiLogs)
async def wifi_logs(user: CurrentUser, after: int = Query(0, ge=0)) -> WifiLogs:
    return monitor.snapshot(after)


@router.get("/cameras", response_model=CameraDiscovery)
async def discover_cameras(user: CurrentUser) -> CameraDiscovery:
    return monitor.camera_snapshot()
