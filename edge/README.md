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
