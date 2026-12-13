# Đọc file config/monitoring.toml dùng chung: ngưỡng người dùng, quy tắc Pomodoro, ngưỡng hiển thị.
import os
import tomllib
from pathlib import Path

CONFIG_PATH = Path(os.environ.get("MONITORING_CONFIG")
                   or Path(__file__).resolve().parents[3] / "config" / "monitoring.toml")


# Đọc toàn bộ file cấu hình, báo lỗi rõ ràng nếu thiếu file.
def _load() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing monitoring config: {CONFIG_PATH} (set MONITORING_CONFIG)")
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)


CFG = _load()
USER_LIMITS: dict[str, dict[str, float]] = {
    k: {"default": float(v["default"]), "min": float(v["min"]), "max": float(v["max"]), "step": float(v["step"])}
    for k, v in CFG["user"].items()
}
USER_FLAGS: dict[str, bool] = {k: bool(v) for k, v in CFG["user_flags"].items()}
USER_DEFAULTS: dict[str, float | bool] = {**{k: v["default"] for k, v in USER_LIMITS.items()}, **USER_FLAGS}
DEMO_SPEED = float(CFG["demo"]["speed"])
POMODORO: dict = CFG["pomodoro"]
DISPLAY: dict[str, float] = {**{k: float(v) for k, v in CFG["display"].items()}, "demo_speed": DEMO_SPEED}
