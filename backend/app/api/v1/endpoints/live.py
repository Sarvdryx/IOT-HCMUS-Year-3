"""Live posture: the edge worker pushes, the website reads.

  POST /edge/state   edge worker, header X-Edge-Token: <EDGE_TOKEN from .env>
  GET  /live/state   any signed-in user
"""

import secrets
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, status

from app.api.deps import CurrentUser
from app.core.config import settings
from app.schemas.live import EdgeState, LiveState
from app.services.live_state import live_store

router = APIRouter(tags=["live"])


def _check_edge_token(token: str | None) -> None:
    expected = settings.EDGE_TOKEN
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "EDGE_TOKEN is not configured on the server")
    if not token or not secrets.compare_digest(token.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid edge token")


@router.post("/edge/state", status_code=status.HTTP_204_NO_CONTENT)
async def push_state(state: EdgeState, x_edge_token: Annotated[str | None, Header()] = None) -> None:
    _check_edge_token(x_edge_token)
    live_store.put(state)


@router.get("/live/state", response_model=LiveState)
async def get_state(_: CurrentUser) -> LiveState:
    return live_store.get()
