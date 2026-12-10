# Gom các router endpoint vào tiền tố /api/v1.
from fastapi import APIRouter

from app.api.v1.endpoints import auth, live, monitoring, users, wifi

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(wifi.router)
api_router.include_router(live.router)
api_router.include_router(monitoring.router)
