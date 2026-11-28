# Edge & AI

## Cài đặt

```powershell
cd edge
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Quay dữ liệu tư thế — `scripts/record_session.py`

Script đọc camera, nhắc người ngồi đổi tư thế theo `scripts/record_script.yaml` (chữ trên preview + bíp + giọng nói),
ghi video sạch và **nhãn tư thế theo thời gian** — không cần gán nhãn tư thế bằng tay.

```powershell
# chạy thử nhanh bằng webcam laptop (mỗi đoạn còn 10% thời lượng)
python scripts/record_session.py --person p99 --session s01 --angle 45 --light bright --source 0 --scale 0.1

# quay thật từ ESP32-CAM (servo để mode FIXED)
python scripts/record_session.py --person p01 --session s01 --angle 45 --light bright `
    --glasses no --clothes dark --source http://192.168.1.50:81/stream
```

| Phím | Tác dụng |
|---|---|
| `SPACE` | Bắt đầu / tạm dừng. Tiếp tục sau khi dừng → **quay lại đoạn đó từ đầu** (đoạn bị ngắt được đánh dấu hỏng) |
| `X` | Đánh dấu đoạn hiện tại hỏng (người ngồi làm sai). Bấm trong 3 s đầu của đoạn mới → đánh dấu đoạn **trước** |
| `Q` / `ESC` | Dừng và lưu phần đã quay |

Kết quả trong `edge/datasets/raw/` (không đưa lên git):

| File | Nội dung |
|---|---|
| `p01_s01_45_bright.mp4` | Video gốc, không overlay |
| `..._frames.csv` | `frame_idx, t_s, segment_id` — timestamp thật của từng frame (FPS ESP32-CAM dao động) |
| `..._segments.csv` | `segment_id, label, start_s, end_s, usable_from_s, bad, note` — chỉ dùng frame có `t_s ∈ [usable_from_s, end_s]` và `bad = 0` |

Mỗi phiên thêm 1 dòng vào `edge/datasets/manifest.csv` (file này **được** commit).

**Quy ước:** chỉ dùng mã người (`p01`…), không ghi tên thật; xin phép người được quay trước.
Mỗi người 3 phiên: `s01` 45° sáng, `s02` 45° tối/đèn bàn, `s03` 90° hoặc 0° sáng.

Giọng nhắc tạo bằng edge-tts lần đầu (cần Internet), lưu ở `edge/.cache/tts/`; không có mạng → chỉ bíp.
Tắt giọng: `--tts off`.

## Trích frame — `scripts/extract_frames.py`

```powershell
python scripts/extract_frames.py                       # trích mọi video mới trong datasets/raw
python scripts/extract_frames.py --videos "p01_*.mp4" --rate 1 --overwrite
```

Mỗi video chỉ giữ frame thỏa cả 4 điều kiện:

1. Nằm trong đoạn hợp lệ: `bad = 0` và `usable_from_s ≤ t_s ≤ end_s` (đã bỏ lúc chuyển tư thế).
2. Cách frame giữ trước ≥ `1 / --rate` giây (mặc định 2 ảnh/giây, tính theo timestamp thật).
3. Khác frame giữ trước đủ nhiều: `--min-diff` (mặc định 2.5, thang xám 0–255) → loại ảnh trùng khi ngồi yên.
4. Không bị mờ: phương sai Laplacian ≥ `--min-sharpness` (mặc định 25).

Kết quả: `datasets/frames/<person>/<video>_<frame_idx>.jpg` + `datasets/frames/index.csv`
(nhãn tư thế, người, góc, ánh sáng, độ nét của từng ảnh). Video đã có trong `index.csv` được bỏ qua → quay thêm
xong chỉ cần chạy lại. Script in số frame bị loại theo từng lý do và bảng số ảnh theo người × nhãn để kiểm tra
cân bằng dữ liệu.

Chỉnh ngưỡng: quá ít ảnh → giảm `--min-diff` / `--min-sharpness`; nhiều ảnh gần giống nhau → tăng `--min-diff`.

## Nhận diện tư thế bằng MediaPipe — `posture/`, `scripts/extract_features.py`, `scripts/analyze.py`

Nhấp đúp `run_analysis.bat` (tự tìm Python 3.10–3.12, tạo `.venv`, cài thư viện, chạy test, rồi chạy 2 bước dưới).
Log ở `runs/run_log.txt`.

| Bước | Lệnh | Kết quả |
|---|---|---|
| Trích đặc trưng | `python scripts/extract_features.py [--model full] [--overwrite]` | `datasets/features/<video>__lite.csv` (mỗi khung hình 1 dòng, nhãn theo `_frames.csv`), ảnh mẫu `runs/samples/` |
| Phân tích, chọn ngưỡng | `python scripts/analyze.py` | `runs/analysis_lite/report.md`, biểu đồ, `thresholds.json` |
| Xem trực tiếp | `live_webcam.bat` (webcam) / `live_video.bat` (video đã quay, có hiện nhãn thật) / `python scripts/live_posture.py --source <0 \| URL \| file.mp4 \| thư mục>` | Khung xương, trạng thái, LED ảo; phím `C` hiệu chỉnh 5 s, `D` demo ×90, `R` ghi CSV |
| ESP32-CAM giả | `fake_esp32.bat` hoặc `python scripts/fake_esp32.py [--video file.mp4]` | Phát video ra `http://<ip>:81/stream`, `/capture` và UDP `[wifi-status]` cổng 4210 — trang Giám sát trực tiếp dùng được khi chưa có thiết bị |
| Test logic cảnh báo và relay | `python -m pytest tests -q` | |

### Chạy với ESP32-CAM thật

Server stream của firmware (`firmware/app_httpd.cpp`, dựa trên ví dụ CameraWebServer) chỉ phục vụ
**một** kết nối `/stream` mỗi lúc: kết nối thứ hai chờ mãi cho tới khi kết nối đầu đóng. Vì vậy worker
giữ kết nối duy nhất tới ESP32 và phát lại ảnh trên máy tính bằng `--serve` (`posture/mjpeg_relay.py`):

```bat
cd edge
.venv\Scripts\python scripts\live_posture.py --source http://<IP ESP32>:81/stream --serve 81 ^
    --post http://127.0.0.1:8000/api/v1/edge/state --token <EDGE_TOKEN>
```

- Không chạy `fake_esp32.py` cùng lúc (cùng cổng 81; worker sẽ báo lỗi và thoát).
- Trang Giám sát trực tiếp: nhập IP **máy chạy worker** (`127.0.0.1` trên chính máy đó), không nhập IP ESP32,
  và không mở `http://<IP ESP32>:81/stream` ở tab khác khi worker đang chạy.
- `--source` vẫn là IP ESP32 nên backend biết IP thật để điều khiển servo (cổng 8080).
- Windows Firewall: cho phép Python nhận kết nối cổng 81 nếu máy khác trong LAN cần xem.

Đặc trưng dùng để phân loại (`posture/features.py`):
- **Mũi so với vai** (`nose_rel`, theo bề rộng vai): đặc trưng chính, vẫn dùng được khi đỉnh đầu ra ngoài khung hình.
- **Góc cổ** tai–vai: chỉ dùng khi tai nằm trong ảnh (MediaPipe vẫn "đoán" điểm ngoài ảnh với độ tin cậy cao).
- Sau khi hiệu chỉnh (ngồi thẳng 5 giây) cả hai được so với giá trị chuẩn của người dùng.
