"""Device WebSocket endpoint (draft) - Smart Posture Monitor, Nhom 06.

ws(s)://<host>/api/v1/devices/ws   Header: Authorization: Bearer <device token>
Device -> server, binary: [uint32 seq][uint16 distance_mm][JPEG]  (big-endian)
Device -> server, text  : {"type": "telemetry", "rssi": ..., "distance_cm": ...}
Server -> device, text  : {"type": "cmd", "led": ..., "buzzer": ..., "pan": ...}
Module names under app.* follow the MVP repo; services marked "planned" in
database/schema.sql (readings, alerts, thresholds) still have to be written.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import struct
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.edge.alert_engine import AlertEngine
from app.edge.edge_inference import PoseEstimator
from app.models import Device
from app.realtime import device_hub, live_hub
from app.services import alerts as alert_service, notify, readings
from app.services.thresholds import load_thresholds

router = APIRouter()
HEADER = struct.Struct(">IH")        # seq, distance_mm
SAVE_EVERY_S = 5.0                   # store one reading per 5 s, not every frame


async def authenticate(ws: WebSocket) -> Device | None:
    auth = ws.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    token_hash = hashlib.sha256(auth[7:].strip().encode()).hexdigest()
    async with AsyncSessionLocal() as db:
        return await db.scalar(select(Device).where(Device.token_hash == token_hash))


@router.websocket("/devices/ws")
async def device_ws(ws: WebSocket) -> None:
    device = await authenticate(ws)
    if device is None:                          # unknown or revoked token
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await ws.accept()
    device_hub.register(device.id, ws)          # web can now send manual commands

    th = await load_thresholds(device.owner_id) # defaults + this user's overrides
    estimator = PoseEstimator(th.neck_max_deg, th.min_confidence)
    engine = AlertEngine(th)
    loop = asyncio.get_running_loop()
    last_cmd: dict | None = None
    last_save = 0.0

    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("text"):
                data = json.loads(msg["text"])
                if data.get("type") == "telemetry":
                    await readings.update_device_status(device.id, data)
                continue

            raw = msg.get("bytes")
            if not raw or len(raw) <= HEADER.size:
                continue
            _seq, distance_mm = HEADER.unpack_from(raw)
            distance_cm = None if distance_mm == 0xFFFF else distance_mm / 10
            jpeg = raw[HEADER.size:]
            now = time.monotonic()

            # CPU-bound model call runs in a worker thread: event loop stays free
            frame = await loop.run_in_executor(
                None, estimator.process, jpeg, int(now * 1000))
            decision = engine.update(now, frame, distance_cm)

            cmd = {"type": "cmd", "led": decision.led, "buzzer": decision.buzzer}
            if cmd != last_cmd:                 # send only when something changes
                await ws.send_text(json.dumps(cmd))
                last_cmd = cmd

            # live view: frame + skeleton + state to the owner's open browser tabs
            await live_hub.publish(device.owner_id, device.id, jpeg,
                                   frame, decision, distance_cm)
            for kind in decision.new_alerts:
                await alert_service.create(device.id, kind, frame, distance_cm)
            if decision.sos:
                asyncio.create_task(notify.send_sos(device.owner_id, device.id, jpeg))
            if now - last_save >= SAVE_EVERY_S:
                await readings.save(device.id, frame, distance_cm, decision)
                last_save = now
    except WebSocketDisconnect:
        pass
    finally:
        device_hub.unregister(device.id, ws)
        estimator.close()
        # real version: raise "device_offline" only after a grace period
        await alert_service.create(device.id, "device_offline", None, None)
