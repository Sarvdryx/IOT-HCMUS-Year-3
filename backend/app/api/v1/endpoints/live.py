"""Live posture: the edge worker pushes, the website reads.

  POST /edge/state   edge worker, header X-Edge-Token: <EDGE_TOKEN from .env>
                     -> replies with the owner's settings (EdgeConfig) for the worker to apply
  GET  /edge/cameras edge worker: ESP32-CAMs heard on UDP (the backend owns that port)
  GET  /live/state   signed-in user: their device, or an unclaimed one (to claim it)
"""

import secrets
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.schemas.live import EdgeState, LiveState
from app.schemas.monitoring import EdgeConfig
from app.schemas.wifi import CameraDiscovery
from app.services import monitoring
from app.services.live_state import live_store
from app.services.wifi import monitor

router = APIRouter(tags=["live"])


def _check_edge_token(token: str | None) -> None:
    expected = settings.EDGE_TOKEN
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "EDGE_TOKEN is not configured on the server")
    if not token or not secrets.compare_digest(token.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid edge token")


@router.post("/edge/state", response_model=EdgeConfig)
async def push_state(state: EdgeState, db: DbSession,
                     x_edge_token: Annotated[str | None, Header()] = None) -> EdgeConfig:
    _check_edge_token(x_edge_token)
    return await monitoring.ingest(db, state)


@router.get("/edge/cameras", response_model=CameraDiscovery)
async def edge_cameras(x_edge_token: Annotated[str | None, Header()] = None) -> CameraDiscovery:
    """Lets the worker find the ESP32-CAM by itself (live_posture.py --source auto)."""
    _check_edge_token(x_edge_token)
    return monitor.camera_snapshot()


@router.get("/live/state", response_model=LiveState)
async def get_state(user: CurrentUser) -> LiveState:
    rt = live_store.for_user(user.id)
    if rt is None:
        return LiveState(state=None, received_at=None, age_s=None)
    return LiveState(device_id=rt.device_uuid, device_name=rt.name, owned_by_me=rt.owner_id == user.id,
                     state=rt.state, received_at=rt.received_at, age_s=live_store.age(rt))
