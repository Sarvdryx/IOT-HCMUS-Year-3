# Vẽ cửa sổ xem trước của edge worker: khung xương, chỉ số tư thế, LED và còi ảo.
from __future__ import annotations

import cv2
import numpy as np

from posture.features import PostureParams, draw_skeleton

LED_BGR = {"green": (105, 150, 5), "yellow": (0, 200, 250), "red": (38, 38, 220), "off": (90, 90, 90)}
STATUS_BGR = {"good": (105, 150, 5), "bad": (38, 38, 220), "slumped": (38, 38, 220)}
WINDOW = "Posture (C calibrate, D demo, R record, +/- distance, Q quit)"


# Viết một dòng chữ có viền đen để dễ đọc trên mọi nền.
def put(img: np.ndarray, text: str, y: int, color=(255, 255, 255), scale: float = 0.5) -> None:
    cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


# Dựng ảnh xem trước từ khung hình gốc và kết quả phân tích.
def draw_preview(frame: np.ndarray, width: int, r, d, params: PostureParams, *, fps: float, label: str,
                 dist: float, demo: bool, calib_left: float | None, recording: bool, now: float) -> np.ndarray:
    scale = width / frame.shape[1]
    img = cv2.resize(frame, (width, int(frame.shape[0] * scale)))
    draw_skeleton(img, r)
    h, w = img.shape[:2]
    neck = "-" if r.neck_angle_deg is None else f"{r.neck_angle_deg:.1f}"
    tilt = "-" if r.shoulder_tilt_deg is None else f"{r.shoulder_tilt_deg:.1f}"
    st_color = STATUS_BGR.get(r.status.value, (200, 200, 200))
    note = "  SLUMPED (face hidden)" if d.hidden_slump else "  TOO CLOSE" if d.close_up else ""
    put(img, f"{r.status.value.upper()}{note}", 24, (38, 38, 220) if note else st_color, 0.7)
    nose = "-" if r.nose_rel is None else f"{r.nose_rel:.2f}"
    put(img, f"neck {neck}{'' if r.ear_in_frame else ' (no ear)'} / {params.neck_limit():.0f}  "
             f"nose {nose} / {params.nose_limit():.2f}{'  CAL' if params.calibrated else ''}", 46)
    motion = "-" if r.motion is None else f"{r.motion:.3f}"
    put(img, f"tilt {tilt} deg  conf {r.confidence:.2f}  light {r.brightness:.0f}  "
             f"motion {motion}  nods/min {d.nods}", 66)
    dist_txt = f"  dist {dist:.0f} cm" if dist else "  dist -"
    put(img, f"sitting {d.sitting_s / 60:.1f} min{'  DEMO x90' if demo else ''}{dist_txt}", 86)
    put(img, f"{fps:.0f} fps  infer {r.inference_ms:.0f} ms  {label}", h - 12, (200, 200, 200), 0.45)
    if d.active:
        put(img, "alerts: " + ", ".join(d.active), 106, (80, 80, 255))
    if calib_left is not None:
        put(img, f"CALIBRATING... sit straight {calib_left:.1f}s", h // 2, (0, 255, 255), 0.7)
    if recording:
        cv2.circle(img, (w - 20, h - 20), 7, (0, 0, 255), -1)
    cv2.circle(img, (w - 30, 30), 18, LED_BGR[d.led], -1, cv2.LINE_AA)
    cv2.circle(img, (w - 30, 30), 18, (255, 255, 255), 1, cv2.LINE_AA)
    if d.buzzer != "off" and (d.buzzer == "continuous" or int(now * 4) % 2):
        cv2.putText(img, "BEEP" if d.buzzer == "beep" else "BEEP + SOS", (w - 150, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)
    return img
