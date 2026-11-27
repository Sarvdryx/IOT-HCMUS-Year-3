"""Aggregates every v1 router. Add future modules here (devices, posture, ai_logs, settings...)."""

from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, live, users, wifi

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin.router)
api_router.include_router(wifi.router)
api_router.include_router(live.router)
