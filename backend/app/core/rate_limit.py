"""Tiny in-memory sliding-window rate limiter.

Good enough for an MVP on one VPS. Limits are per uvicorn worker process, so the effective
limit is `limit x UVICORN_WORKERS`. Swap for Redis when scaling horizontally.
"""

import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, q: deque[float], now: float) -> None:
        while q and now - q[0] > self.window:
            q.popleft()

    def hit(self, key: str) -> bool:
        """Record an attempt. Returns False if the key is over its limit (attempt not recorded)."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            self._prune(q, now)
            if len(q) >= self.limit:
                return False
            q.append(now)
            if len(self._hits) > 10_000:  # bound memory under abuse
                for k in [k for k, v in self._hits.items() if not v][:5_000]:
                    del self._hits[k]
            return True

    def retry_after(self, key: str) -> int:
        with self._lock:
            q = self._hits.get(key)
            if not q:
                return 0
            return max(1, int(self.window - (time.monotonic() - q[0])))

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)
