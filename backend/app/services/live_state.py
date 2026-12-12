# Lưu trạng thái trực tiếp của từng thiết bị trong bộ nhớ.
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.schemas.live import EdgeState


# Trạng thái trực tiếp và yêu cầu đang chờ của một thiết bị.
@dataclass
class DeviceRuntime:
    device_id: int
    device_uuid: str
    name: str
    owner_id: int | None
    state: EdgeState | None = None
    received_at: datetime | None = None
    mono: float = 0.0
    active_alerts: set[str] = field(default_factory=set)
    open_alert_ids: dict[str, int] = field(default_factory=dict)
    last_saved: float = 0.0
    last_seen_written: float = 0.0
    last_mqtt: float = 0.0
    last_mqtt_status: str = ""


# Kho trạng thái trực tiếp của mọi thiết bị.
class LiveStore:
    # Khởi tạo kho rỗng.
    def __init__(self) -> None:
        self.devices: dict[str, DeviceRuntime] = {}
        self.calibrate_req: dict[int, int] = {}
        self.buzzer_test_req: dict[int, int] = {}
        self._req_counter = int(time.time() * 1000)

    # Tạo id tăng dần cho yêu cầu mới.
    def _next_id(self) -> int:
        self._req_counter += 1
        return self._req_counter

    # Ghi yêu cầu hiệu chỉnh cho thiết bị.
    def request_calibration(self, user_id: int) -> int:
        self.calibrate_req[user_id] = req_id = self._next_id()
        return req_id

    # Ghi yêu cầu thử còi cho thiết bị.
    def request_buzzer_test(self, user_id: int) -> int:
        self.buzzer_test_req[user_id] = req_id = self._next_id()
        return req_id

    # Lưu trạng thái mới nhất của thiết bị.
    def put(self, rt: DeviceRuntime, state: EdgeState) -> None:
        rt.state = state
        rt.received_at = datetime.now(timezone.utc)
        rt.mono = time.monotonic()

    # Số giây từ lần cập nhật cuối của thiết bị.
    def age(self, rt: DeviceRuntime) -> float | None:
        return None if rt.state is None else round(time.monotonic() - rt.mono, 2)

    # Thiết bị trực tiếp của người dùng, không có thì lấy thiết bị chưa có chủ.
    def for_user(self, user_id: int) -> DeviceRuntime | None:
        mine = [d for d in self.devices.values() if d.owner_id == user_id]
        if mine:
            return max(mine, key=lambda d: d.mono)
        free = [d for d in self.devices.values() if d.owner_id is None and d.state is not None]
        return max(free, key=lambda d: d.mono) if free else None


live_store = LiveStore()
