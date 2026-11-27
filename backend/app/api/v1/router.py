"""Aggregates every v1 router. No admin area: every account manages only its own device and data."""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, live, monitoring, users, wifi

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(wifi.router)
api_router.include_router(live.router)
api_router.include_router(monitoring.router)
