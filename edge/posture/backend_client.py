# Giao tiếp với backend: đọc token, gửi trạng thái tư thế lên POST /edge/state, áp cài đặt người dùng trả về.
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from posture.alert_engine import AlertEngine
from posture.features import PostureParams

EDGE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_POST = "http://127.0.0.1:8000/api/v1/edge/state"
KP_INDEX = {"nose": 0, "l_ear": 7, "r_ear": 8, "l_shoulder": 11, "r_shoulder": 12, "l_hip": 23, "r_hip": 24}
CONFIG_TO_PARAMS = ("neck_max_deg", "neck_delta_deg", "nose_rel_max", "nose_delta")
CONFIG_TO_ENGINE = ("bad_hold_s", "too_close_cm", "sit_max_min", "buzzer_after_s", "slump_sos_s", "dark_brightness")


# Đọc biến cấu hình từ môi trường, không có thì lấy trong backend/.env.
def read_backend_env(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    env = EDGE_DIR.parent / "backend" / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip().strip('"').strip("'")
    return None


# Lấy EDGE_TOKEN dùng để xác thực với backend.
def read_edge_token() -> str | None:
    return read_backend_env("EDGE_TOKEN")


# Luồng nền gửi trạng thái mới nhất lên backend, tối đa rate lần mỗi giây.
class StatePoster:
    # Khởi tạo hàng chờ và chạy luồng gửi.
    def __init__(self, url: str, token: str, rate: float = 5.0):
        self.url, self.token, self.period = url, token, 1.0 / rate
        self._payload: dict | None = None
        self._once: dict = {}
        self._cond = threading.Condition()
        self._last_error = ""
        self.sent = 0
        self.config: dict | None = None
        threading.Thread(target=self._run, daemon=True).start()

    # Đưa trạng thái mới vào hàng chờ, chỉ giữ bản mới nhất.
    def offer(self, payload: dict) -> None:
        with self._cond:
            self._payload = payload
            self._cond.notify()

    # Gắn một trường sự kiện vào lần gửi thành công kế tiếp, ví dụ sos hay kết quả hiệu chỉnh.
    def attach_once(self, key: str, value) -> None:
        with self._cond:
            self._once[key] = value

    # Vòng lặp nền gửi POST và lưu cài đặt backend trả về.
    def _run(self) -> None:
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._payload is not None)
                payload, self._payload = self._payload, None
                once = dict(self._once)
            req = urllib.request.Request(self.url, data=json.dumps({**payload, **once}).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "X-Edge-Token": self.token})
            try:
                with urllib.request.urlopen(req, timeout=2) as resp:
                    body = resp.read()
                with self._cond:
                    for k in once:
                        self._once.pop(k, None)
                try:
                    self.config = json.loads(body) if body else None
                except ValueError:
                    pass
                self.sent += 1
                if self._last_error:
                    print("Backend reachable again")
                    self._last_error = ""
            except (urllib.error.URLError, OSError) as exc:
                msg = str(exc)
                if isinstance(exc, urllib.error.HTTPError):
                    msg = f"HTTP {exc.code}: {exc.read()[:200]!r}"
                if msg != self._last_error:
                    print(f"POST {self.url} failed: {msg}")
                    self._last_error = msg
            time.sleep(self.period)


# Đóng gói kết quả một khung hình thành JSON gửi backend.
def state_payload(r, d, params: PostureParams, distance: float, fps: float, source: str, truth: str,
                  device: str = "edge-1", relay_port: int | None = None, board_ok: bool = False,
                  camera_fps: float = 0.0) -> dict:
    kps = {}
    if r.landmarks:
        for name, i in KP_INDEX.items():
            x, y, vis = r.landmarks[i]
            kps[name] = {"x": round(min(max(x, -1), 2), 4), "y": round(min(max(y, -1), 2), 4),
                         "v": round(min(max(vis, 0), 1), 3)}
    rnd = lambda v, n=2: None if v is None else round(v, n)  # noqa: E731
    return {
        "status": "slumped" if d.hidden_slump else "bad" if d.close_up else r.status.value,
        "close_up": d.close_up, "neck_angle_deg": rnd(r.neck_angle_deg, 1), "ear_in_frame": r.ear_in_frame,
        "shoulder_tilt_deg": rnd(r.shoulder_tilt_deg, 1), "nose_rel": rnd(r.nose_rel, 3),
        "shoulder_width": rnd(r.shoulder_width, 3), "brightness": round(min(max(r.brightness, 0), 255), 1),
        "confidence": round(min(max(r.confidence, 0), 1), 3), "distance_cm": distance or None,
        "led": d.led, "buzzer": d.buzzer, "active_alerts": d.active, "sitting_s": round(d.sitting_s, 1),
        "calibrated": params.calibrated, "neck_limit_deg": round(params.neck_limit(), 1),
        "nose_limit": round(params.nose_limit(), 3), "keypoints": kps,
        "inference_ms": round(r.inference_ms, 1), "fps": round(fps, 1), "camera_fps": round(camera_fps, 1),
        "source": source[:200],
        "truth_label": truth[:100], "device_key": device, "relay_port": relay_port,
        "board_output": board_ok,
    }


# Áp cài đặt người dùng chọn trên trang web vào ngưỡng tư thế và bộ cảnh báo.
def apply_config(cfg: dict, params: PostureParams, engine: AlertEngine, keep_baseline: bool) -> None:
    for k in CONFIG_TO_PARAMS:
        if k in cfg:
            setattr(params, k, float(cfg[k]))
    for k in CONFIG_TO_ENGINE:
        if k in cfg:
            setattr(engine.th, k, float(cfg[k]))
    engine.buzzer_enabled = bool(cfg.get("buzzer_enabled", True))
    engine.speed = 90.0 if cfg.get("demo_mode") else 1.0
    if not keep_baseline:
        params.baseline_neck_deg = cfg.get("baseline_neck_deg")
        params.baseline_nose_rel = cfg.get("baseline_nose_rel")
