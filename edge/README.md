# Edge & AI

## Cài đặt

```powershell
cd edge
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Quay dữ liệu tư thế — `scripts/dataset/record_session.py`

Script đọc camera, nhắc người ngồi đổi tư thế theo `scripts/dataset/record_script.yaml` (chữ trên preview + bíp + giọng nói),
ghi video sạch và **nhãn tư thế theo thời gian** — không cần gán nhãn tư thế bằng tay.

```powershell
# chạy thử nhanh bằng webcam laptop (mỗi đoạn còn 10% thời lượng)
python scripts/dataset/record_session.py --person p99 --session s01 --angle 45 --light bright --source 0 --scale 0.1

# quay thật từ ESP32-CAM (servo để mode FIXED)
python scripts/dataset/record_session.py --person p01 --session s01 --angle 45 --light bright `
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

## Trích frame — `scripts/dataset/extract_frames.py`

```powershell
python scripts/dataset/extract_frames.py                       # trích mọi video mới trong datasets/raw
python scripts/dataset/extract_frames.py --videos "p01_*.mp4" --rate 1 --overwrite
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

## Nhận diện tư thế bằng MediaPipe — `posture/`, `scripts/dataset/extract_features.py`, `scripts/dataset/analyze.py`

Nhấp đúp `run_analysis.bat` (tự tìm Python 3.10–3.12, tạo `.venv`, cài thư viện, chạy test, rồi chạy 2 bước dưới).
Log ở `runs/run_log.txt`.

| Bước | Lệnh | Kết quả |
|---|---|---|
| Trích đặc trưng | `python scripts/dataset/extract_features.py [--model full] [--overwrite]` | `datasets/features/<video>__lite.csv` (mỗi khung hình 1 dòng, nhãn theo `_frames.csv`), ảnh mẫu `runs/samples/` |
| Phân tích, chọn ngưỡng | `python scripts/dataset/analyze.py` | `runs/analysis_lite/report.md`, biểu đồ, `thresholds.json` |
| Edge AI worker | `python scripts/live_posture.py` (có cửa sổ xem) / `--headless` (như `start_dev.bat`) | Tự tìm ESP32-CAM, gửi kết quả lên backend, phát lại ảnh cho web; phím `C` hiệu chỉnh 5 s, `R` ghi CSV |
| Test logic cảnh báo và relay | `python -m pytest tests -q` | |

### Edge AI worker với ESP32-CAM

Chỉ cần ESP32-CAM và máy chạy hệ thống ở cùng mạng Wi-Fi; không phải nhập IP ở đâu cả.

```bat
cd edge
.venv\Scripts\python scripts\live_posture.py
```

Mặc định (`--source auto`), worker:
1. Hỏi backend `GET /api/v1/edge/cameras` xem ESP32-CAM nào vừa báo `[wifi-status]` qua UDP 4210
   (backend giữ cổng UDP này nên worker không tự nghe), rồi mở `http://<IP ESP32>:81/stream`.
   Nếu 10 giây không nghe thấy gói UDP nào (router lọc broadcast, tường lửa), worker tự dò mạng /24
   của máy: thiết bị mở cổng 81 và trả 401 Basic auth ở `:8080/status` (API của firmware) là ESP32-CAM.
2. Tự mở lại luồng khi mất hình quá 3 giây (ESP32 khởi động lại, rớt Wi-Fi) hoặc khi ESP32 đổi IP.
3. Đọc `EDGE_TOKEN` trong `backend/.env`, gửi kết quả tới `http://127.0.0.1:8000/api/v1/edge/state`.
4. Phát lại ảnh ở `http://<máy này>:81/stream` (`posture/mjpeg_relay.py`). Server stream của firmware
   (dựa trên ví dụ CameraWebServer) chỉ phục vụ **một** kết nối mỗi lúc, nên chỉ worker nối vào ESP32;
   trang Giám sát trực tiếp tự mở relay này nhờ trường `relay_port` trong bản tin của worker.

Lưu ý: không mở `http://<IP ESP32>:81/stream` ở tab khác khi worker đang chạy (sẽ tranh kết nối duy nhất).
Windows Firewall: cho Python nhận UDP 4210 (backend) và TCP 81 (relay) trên mạng Private.
Nguồn khác để thử nghiệm: `--source <URL | file.mp4 | thư mục | số webcam>`; `--no-post` để chỉ xem trên cửa sổ.

Đường video và đường AI tách riêng:
- `posture/mjpeg_reader.py` đọc thẳng luồng MJPEG của ESP32 (không qua OpenCV/FFmpeg). Mỗi JPEG được
  chuyển **nguyên byte** sang relay, nên web nhận đúng ảnh của board, đủ FPS camera và không bị nén lại.
  AI chỉ giải mã frame mới nhất khi cần.
- `--ai-fps 15` (mặc định): AI phân tích tối đa 15 frame/giây, video web vẫn giữ FPS camera. `--ai-fps 0` = mọi frame.
- Mất tín hiệu 2 giây (board reset do sụt áp, rớt Wi-Fi) → tự nối lại sau 0,2 / 0,5 / 1 giây.
- `--reader opencv` quay về cách đọc cũ (cv2.VideoCapture).

Đo hiệu năng không cần board: `python scripts/bench/bench_stream.py --person <ảnh có người> --size vga --quality 12`
(giả lập ESP32-CAM, chạy worker thật, đo latency, FPS, độ giật, chất lượng ảnh, CPU, thời gian phục hồi).

Đặc trưng dùng để phân loại (`posture/features.py`):
- **Mũi so với vai** (`nose_rel`, theo bề rộng vai): đặc trưng chính, vẫn dùng được khi đỉnh đầu ra ngoài khung hình.
- **Góc cổ** tai–vai: chỉ dùng khi tai nằm trong ảnh (MediaPipe vẫn "đoán" điểm ngoài ảnh với độ tin cậy cao).
- Sau khi hiệu chỉnh (ngồi thẳng 5 giây) cả hai được so với giá trị chuẩn của người dùng.
- Camera đặt ngang (90°): hai vai gần trùng nhau, nên mẫu số của `nose_rel` có sàn là 15% chiều cao ảnh
  (`side_view = true`). Thiếu sàn này, chỉ hơi cúi cũng bị đọc thành gục.
- Phòng tối (độ sáng < 45/255): ảnh đưa vào model được nâng gamma. `brightness` vẫn đo trên ảnh gốc.
- Trễ (hysteresis): đã BAD thì phải xuống dưới ngưỡng 2° (cổ) / 0,02 (mũi) mới về GOOD, nên trạng thái không nhấp nháy khi ngồi sát ngưỡng.
- Mọi ngưỡng ở trên nằm trong `config/monitoring.toml` ở thư mục gốc, sửa file đó thay vì sửa code.
