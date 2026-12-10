# Giới hạn số lần thử theo cửa sổ thời gian trượt, dùng cho đăng nhập và quên mật khẩu.
import time
from collections import defaultdict, deque
from threading import Lock


# Bộ đếm số lần thử theo khóa trong một cửa sổ thời gian.
class SlidingWindowLimiter:
    # Khởi tạo giới hạn số lần và độ dài cửa sổ.
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    # Bỏ các lần thử đã ra khỏi cửa sổ.
    def _prune(self, q: deque[float], now: float) -> None:
        while q and now - q[0] > self.window:
            q.popleft()

    # Ghi một lần thử, trả False nếu khóa đã vượt giới hạn.
    def hit(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            self._prune(q, now)
            if len(q) >= self.limit:
                return False
            q.append(now)
            if len(self._hits) > 10_000:
                for k in [k for k, v in self._hits.items() if not v][:5_000]:
                    del self._hits[k]
            return True

    # Số giây phải chờ trước khi được thử lại.
    def retry_after(self, key: str) -> int:
        with self._lock:
            q = self._hits.get(key)
            if not q:
                return 0
            return max(1, int(self.window - (time.monotonic() - q[0])))

    # Xóa bộ đếm của một khóa.
    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)
