# Bản đồ mã nguồn

Tra nhanh: tính năng nào nằm ở file nào. Mỗi file có một dòng mô tả ở đầu, mỗi hàm có một câu mô tả ngay phía trên.

## Luồng dữ liệu

1. **ESP32-CAM** (`firmware/`) phát video MJPEG ở cổng 81 và mỗi 5 giây gửi gói UDP báo danh.
2. **Backend** (`backend/`) nghe gói UDP đó để biết camera đang ở đâu.
3. **Edge worker** (`edge/scripts/live_posture.py`) hỏi backend địa chỉ camera rồi đọc video. Nó chạy MediaPipe để chấm tư thế và quyết định màu LED, còi.
4. Edge worker gửi lệnh LED, còi xuống board, gửi kết quả lên backend, và phát lại video cho trang web.
5. **Backend** lưu một bản ghi mỗi 5 giây và lưu các cảnh báo. Khi có SOS thì gửi Telegram, ntfy, MQTT và email. Trạng thái tư thế và cảnh báo được đẩy lên MQTT broker để điện thoại theo dõi. Mỗi lần nhận kết quả, backend trả lại cài đặt của người dùng cho edge worker.
6. **Frontend** (`frontend/`) đọc trạng thái trực tiếp, dashboard, lịch sử, cảnh báo và cài đặt.

## Thứ tự đọc trong 30 phút

| Phút | Đọc | Để hiểu |
|---|---|---|
| 0 đến 5 | `README.md`, file này | Toàn cảnh, cách chạy |
| 5 đến 10 | `edge/scripts/live_posture.py` hàm `main` | Vòng lặp chính của AI |
| 10 đến 15 | `edge/posture/features.py`, `edge/posture/alert_engine.py` | Chấm tư thế và ra cảnh báo |
| 15 đến 20 | `backend/app/services/monitoring.py` hàm `ingest` | Backend lưu dữ liệu ra sao |
| 20 đến 25 | `frontend/src/composables/useLiveStream.ts`, `frontend/src/views/app/LiveMonitorView.vue` | Trang Giám sát trực tiếp lấy dữ liệu |
| 25 đến 30 | `firmware/IOTProject.ino`, `firmware/WifiControl.cpp` | Board làm gì |

## Phần cứng ESP32-CAM

| Tính năng | File |
|---|---|
| Khởi động, vòng lặp chính | `firmware/IOTProject.ino` |
| Camera, web server stream cổng 80 và 81 | `firmware/CameraControl.cpp`, `firmware/app_httpd.cpp` |
| Chọn loại board, sơ đồ chân | `firmware/board_config.h`, `firmware/camera_pins.h` |
| Wi-Fi, điểm phát cài đặt, báo danh UDP, API cổng 8080 | `firmware/WifiControl.cpp`, `firmware/Config.h` |
| LED xanh, vàng, đỏ qua 74HC595 | `firmware/LEDControl.cpp` |
| Còi | `firmware/BuzzerControl.cpp` |
| Nhận lệnh LED và còi, tự tắt khi mất lệnh | `firmware/OutputControl.cpp` |
| Cảm biến khoảng cách HC-SR04 | `firmware/UltrasonicControl.cpp` |
| Hai servo xoay camera | `firmware/ServoControl.cpp` |
| Log qua UDP | `firmware/WirelessSerial.h` |

## Ngưỡng và tham số chỉnh được

Mọi con số dùng để chấm tư thế và ra cảnh báo nằm trong `config/monitoring.toml`. Sửa file rồi khởi động lại backend và edge worker, không cần sửa code.

| Nhóm | Mục trong file | Ai đọc |
|---|---|---|
| Ngưỡng người dùng chỉnh trên web: mặc định, min, max, step | `[user]`, `[user_flags]` | Backend (tạo cài đặt, kiểm tra giới hạn, gửi cho web và edge), edge (khi thiết bị chưa gắn tài khoản) |
| Phân loại tư thế, tăng sáng ảnh tối | `[posture]`, `[low_light]` | Edge |
| Bộ quyết định cảnh báo | `[alerts]` | Edge |
| Pomodoro: thời lượng, preset, tỉ lệ hoàn thành, nhóm phút khi xét mỏi | `[pomodoro]` | Backend (chấm phiên, thống kê, gửi cho web) |
| Hệ số tua đồng hồ Pomodoro khi bật chế độ demo | `[demo]` | Backend gửi cho web |
| Gục mặt mất người, gật gù buồn ngủ | `[hidden_slump]`, `[drowsy]` | Edge |
| Ngưỡng chỉ để tô màu số đo | `[display]` | Backend gửi cho web |

Đọc file: `edge/posture/config.py` và `backend/app/core/monitoring_config.py`. Đổi đường dẫn bằng biến `MONITORING_CONFIG`; Docker gắn thư mục `config/` vào backend ở `/config`. Frontend không giữ số mặc định nào, nó lấy `limits` và `display` từ `GET /settings/monitoring`.

## Edge worker (AI chạy trên máy tính)

| Tính năng | File |
|---|---|
| Vòng lặp chính, tham số dòng lệnh, lệnh từ web, ghi CSV | `edge/scripts/live_posture.py` |
| Tìm ESP32-CAM qua backend hoặc quét LAN | `edge/posture/camera_finder.py` |
| Đọc video ESP32 nhanh, tự kết nối lại | `edge/posture/mjpeg_reader.py` |
| Nguồn webcam, URL qua OpenCV, video đã quay | `edge/posture/video_source.py` |
| Phát lại video cho trang web ở cổng 81 | `edge/posture/mjpeg_relay.py` |
| Đọc file ngưỡng dùng chung | `edge/posture/config.py` |
| Chấm tư thế bằng MediaPipe, tăng sáng phòng tối, trễ ngưỡng | `edge/posture/features.py` |
| Quyết định LED, còi, cảnh báo, SOS | `edge/posture/alert_engine.py` |
| Gục mặt xuống bàn, chồm sát camera, gật gù buồn ngủ | `edge/posture/drowsiness.py` |
| Hiệu chỉnh tư thế chuẩn 5 giây | `edge/posture/calibration.py` |
| Gửi lệnh LED và còi xuống board, đọc khoảng cách | `edge/posture/board_output.py` |
| Gửi kết quả lên backend, áp cài đặt người dùng | `edge/posture/backend_client.py` |
| Cửa sổ xem trước | `edge/posture/preview.py` |
| Quay video dataset có hướng dẫn | `edge/scripts/dataset/record_session.py`, `edge/scripts/dataset/record_script.yaml` |
| Trích ảnh, trích đặc trưng, chọn ngưỡng | `edge/scripts/dataset/extract_frames.py`, `extract_features.py`, `analyze.py` |
| Đo hiệu năng stream và độ bền model | `edge/scripts/bench/bench_stream.py`, `edge/scripts/bench/bench_model.py` |
| Kiểm thử | `edge/tests/` |

## Backend (FastAPI)

| Tính năng | Endpoint | Nghiệp vụ | Dữ liệu |
|---|---|---|---|
| Đăng ký, đăng nhập, token | `api/v1/endpoints/auth.py` | `services/auth.py`, `core/security.py`, `core/rate_limit.py` | `models/user.py` |
| Quên, đặt lại, đổi mật khẩu | `api/v1/endpoints/auth.py`, `users.py` | `services/password.py`, `services/email.py` | `models/password_reset.py` |
| Nhận kết quả từ edge, trả cài đặt | `api/v1/endpoints/live.py` | `services/monitoring.py` hàm `ingest`, `services/live_state.py` | `schemas/live.py` |
| Trạng thái trực tiếp cho trang Live | `api/v1/endpoints/live.py` | `services/live_state.py` | |
| Thiết bị, servo | `api/v1/endpoints/monitoring.py` | `services/monitoring.py`, `services/servo.py` | `models/monitoring.py` |
| Lịch sử, cảnh báo theo ngày, lịch cảnh báo | `api/v1/endpoints/monitoring.py` | `services/monitoring.py` | `models/monitoring.py` |
| Nhận xét thói quen, chi tiết một ngày theo giờ | `api/v1/endpoints/monitoring.py` | `services/analytics.py` | `schemas/analytics.py` |
| Phiên Pomodoro: ghi phiên, điểm trong phiên, thống kê, mỏi theo phút | `api/v1/endpoints/monitoring.py` | `services/focus.py` | `models/monitoring.py` (`FocusSession`) |
| Dữ liệu gốc một ngày: bản ghi 5 giây có phân trang, CSV, cảnh báo đủ cột | `api/v1/endpoints/monitoring.py` | `services/raw_data.py` | `schemas/raw_data.py` |
| Cài đặt ngưỡng, demo, hiệu chỉnh, thử còi | `api/v1/endpoints/monitoring.py` | `services/monitoring.py`, `core/monitoring_config.py` | `models/monitoring.py` |
| SOS qua Telegram, ntfy, MQTT và email | | `services/notify.py` | |
| Đẩy trạng thái, cảnh báo lên MQTT broker | | `services/mqtt.py` | |
| Wi-Fi cho board, nghe UDP, dò camera | `api/v1/endpoints/wifi.py` | `services/wifi.py` | `schemas/wifi.py` |
| Cấu hình, kết nối database | | `core/config.py`, `db/session.py` | |
| Migration | | `alembic/versions/` | `database/schema.sql` để tham khảo |
| Dữ liệu mẫu cho demo | | `app/scripts/seed_demo.py` | |

Tất cả đường dẫn trong bảng này nằm dưới `backend/app/`, trừ `alembic/` nằm dưới `backend/`.

## Frontend (Vue)

| Trang hoặc tính năng | View | Thành phần, dữ liệu |
|---|---|---|
| Đăng nhập, đăng ký, quên mật khẩu | `views/auth/` | `stores/auth.ts`, `api/auth.ts`, `api/http.ts` |
| Giám sát trực tiếp: camera, khung xương, kết luận, servo | `views/app/LiveMonitorView.vue` | `composables/useLiveStream.ts`, `components/iot/CameraFeed.vue`, `components/iot/DeviceServoControl.vue` |
| Pomodoro, ghi phiên lên backend, nhắc khi mỏi, chế độ demo tua nhanh | trong trang Giám sát | `components/iot/PomodoroTimer.vue`, `composables/useFatigueMonitor.ts`, `utils/chime.ts`, `utils/demo.ts` |
| Lịch sử: tổng quan, lịch điểm, chi tiết ngày, nhận xét thói quen | `views/app/HistoryView.vue` | `components/charts/CalendarHeatmap.vue`, `components/history/DayDetail.vue`, `components/charts/HourlyChart.vue`, `components/analytics/AnalyticsPanel.vue` |
| Dữ liệu gốc từ thiết bị, công tắc ẩn hiện ở cuối trang | trong trang Lịch sử | `components/history/RawDataPanel.vue` |
| Cảnh báo theo ngày, lịch chọn ngày, lọc theo loại | trong trang Lịch sử | `components/alerts/AlertList.vue`, `components/ui/DatePicker.vue`, `components/ui/SelectMenu.vue` |
| Thông báo cảnh báo mới, nút chuông | `layouts/AppLayout.vue` | `stores/alertFeed.ts` |
| Cài đặt, tab Thiết bị | `views/app/SettingsView.vue` | `components/settings/DeviceSettings.vue`, `components/settings/device/` (thẻ thiết bị, MQTT), `components/iot/WifiSetup.vue`, `api/wifi.ts` |
| Cài đặt, tab Cảnh báo | `views/app/SettingsView.vue` | `components/settings/MonitorSettings.vue`, `components/settings/monitor/` (hiệu chỉnh, ngưỡng, còi, SOS, thanh lưu), `stores/monitorSettings.ts`, `constants/settings.ts` |
| Cài đặt, tab Tài khoản | `views/app/SettingsView.vue` | `components/settings/AccountSettings.vue`, `stores/auth.ts` |
| Trang chủ và mô hình 3D thiết bị | `views/LandingView.vue` | `components/landing/HeroRobot.vue`, `components/landing/robotScene.ts` |
| Menu, phím tắt demo | `layouts/AppLayout.vue` | `router/index.ts`, `utils/demo.ts` |
| Khung giao diện dùng chung | | `components/ui/` (InsightCard, KpiCell, SettingRow, DatePicker, CrownBadge) |
| Kiểu dữ liệu, định dạng ngày giờ | | `types/iot.ts`, `types/auth.ts`, `utils/format.ts` |

Tất cả đường dẫn trong bảng này nằm dưới `frontend/src/`.

## Chạy và triển khai

| Việc | File |
|---|---|
| Chạy toàn bộ hệ thống dev trên Windows | `start_dev.bat`, `stop_dev.bat`, `tools/make_dev_env.py` |
| Triển khai bằng Docker | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf` |
| Database riêng, SSL, sao lưu | `database/` |
