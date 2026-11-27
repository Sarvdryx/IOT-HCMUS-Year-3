"""In-memory runtime state of the edge workers (one API worker only).

Kept in memory on purpose: it changes several times per second. What must survive a
restart (history, alerts, settings, calibration) is written to PostgreSQL by
app.services.monitoring.
"""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.schemas.live import EdgeState


@dataclass
class DeviceRuntime:
    device_id: int
    device_uuid: str
    name: str
    owner_id: int | None
    state: EdgeState | None = None
    received_at: datetime | None = None
    mono: float = 0.0
    active_alerts: set[str] = field(default_factory=set)   # to detect alert start / end
    open_alert_ids: dict[str, int] = field(default_factory=dict)
    last_saved: float = 0.0
    last_seen_written: float = 0.0


class LiveStore:
    def __init__(self) -> None:
        self.devices: dict[str, DeviceRuntime] = {}          # by edge_key
        self.calibrate_req: dict[int, int] = {}              # user_id -> pending request id
        self._calib_counter = 0

    def request_calibration(self, user_id: int) -> int:
        self._calib_counter += 1
        self.calibrate_req[user_id] = self._calib_counter
        return self._calib_counter

    def put(self, rt: DeviceRuntime, state: EdgeState) -> None:
        rt.state = state
        rt.received_at = datetime.now(timezone.utc)
        rt.mono = time.monotonic()

    def age(self, rt: DeviceRuntime) -> float | None:
        return None if rt.state is None else round(time.monotonic() - rt.mono, 2)

    def for_user(self, user_id: int) -> DeviceRuntime | None:
        """The user's own device if it is live, else an unclaimed live device (so it can be claimed)."""
        mine = [d for d in self.devices.values() if d.owner_id == user_id]
        if mine:
            return max(mine, key=lambda d: d.mono)
        free = [d for d in self.devices.values() if d.owner_id is None and d.state is not None]
        return max(free, key=lambda d: d.mono) if free else None


live_store = LiveStore()
