"""Latest posture state from the edge worker, kept in memory (one API worker only).

MVP: one camera for the whole installation. Per-device / per-user state and the
database history (posture_readings, alerts) come with device ownership.
"""

import time
from datetime import datetime, timezone

from app.schemas.live import EdgeState, LiveState


class LiveStore:
    def __init__(self) -> None:
        self._state: EdgeState | None = None
        self._at: datetime | None = None
        self._mono = 0.0

    def put(self, state: EdgeState) -> None:
        self._state = state
        self._at = datetime.now(timezone.utc)
        self._mono = time.monotonic()

    def get(self) -> LiveState:
        if self._state is None:
            return LiveState(state=None, received_at=None, age_s=None)
        return LiveState(state=self._state, received_at=self._at, age_s=round(time.monotonic() - self._mono, 2))


live_store = LiveStore()
