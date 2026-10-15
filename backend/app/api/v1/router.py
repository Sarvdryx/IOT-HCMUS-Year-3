"""Aggregates every v1 router. Add future modules here (devices, posture, ai_logs, settings...)."""

from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin.router)
