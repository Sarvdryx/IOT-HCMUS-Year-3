# Đọc file config/monitoring.toml dùng chung, đường dẫn đổi được bằng biến MONITORING_CONFIG.
from __future__ import annotations

import os
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

CONFIG_PATH = Path(os.environ.get("MONITORING_CONFIG")
                   or Path(__file__).resolve().parents[2] / "config" / "monitoring.toml")


# Đọc toàn bộ file cấu hình, báo lỗi rõ ràng nếu thiếu file.
def _load() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing monitoring config: {CONFIG_PATH} (set MONITORING_CONFIG)")
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)


CFG = _load()
USER_DEFAULTS: dict[str, float] = {k: float(v["default"]) for k, v in CFG["user"].items()}
POSTURE: dict = CFG["posture"]
LOW_LIGHT: dict = CFG["low_light"]
ALERTS: dict = CFG["alerts"]
HIDDEN_SLUMP: dict = CFG["hidden_slump"]
DROWSY: dict = CFG["drowsy"]
