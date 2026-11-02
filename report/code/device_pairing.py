"""Device pairing (draft) - Smart Posture Monitor, Nhom 06.

1. POST /devices/pairing-codes (logged-in user) -> 6-character code, ~10 min.
2. The user types the code on the device setup page; the device calls
   POST /devices/pair with the code + its MAC address.
3. The server returns a random device token ONCE; only its SHA-256 is stored.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models import Device, DevicePairingCode, User

router = APIRouter()
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O, 1/I: easy to type
CODE_TTL = timedelta(minutes=10)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class CodeRequest(BaseModel):
    device_name: str = Field(min_length=1, max_length=100)


class PairRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)
    hardware_id: str = Field(min_length=12, max_length=32)   # MAC address
    firmware: str | None = Field(default=None, max_length=50)


@router.post("/devices/pairing-codes", status_code=status.HTTP_201_CREATED)
async def create_pairing_code(body: CodeRequest,
                              user: User = Depends(get_current_user),
                              db: AsyncSession = Depends(get_db)) -> dict:
    code = "".join(secrets.choice(ALPHABET) for _ in range(6))
    expires = datetime.now(timezone.utc) + CODE_TTL
    db.add(DevicePairingCode(user_id=user.id, code_hash=sha256(code),
                             device_name=body.device_name, expires_at=expires))
    await db.commit()
    return {"code": code, "expires_at": expires}     # shown on the website only


@router.post("/devices/pair")                        # rate-limited per IP
async def pair_device(body: PairRequest,
                      db: AsyncSession = Depends(get_db)) -> dict:
    now = datetime.now(timezone.utc)
    pc = await db.scalar(
        select(DevicePairingCode)
        .where(DevicePairingCode.code_hash == sha256(body.code.strip().upper()))
        .with_for_update())                          # one use, even if sent twice
    if pc is None or pc.used_at is not None or pc.expires_at < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired code")

    hw = body.hardware_id.replace(":", "").upper()
    device = await db.scalar(select(Device).where(Device.hardware_id == hw))
    if device is not None and device.owner_id != pc.user_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Device belongs to another account")
    if device is None:
        device = Device(owner_id=pc.user_id, hardware_id=hw)
        db.add(device)

    token = secrets.token_urlsafe(32)                # 256-bit secret
    device.name = pc.device_name
    device.firmware = body.firmware
    device.token_hash = sha256(token)                # re-pairing revokes the old token
    await db.flush()
    pc.used_at = now
    pc.device_id = device.id
    await db.commit()
    return {"device_token": token}                   # returned once, never stored
