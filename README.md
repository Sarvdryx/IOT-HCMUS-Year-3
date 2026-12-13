# Smart Posture & Health Monitoring System — MVP

**FastAPI + PostgreSQL** (async SQLAlchemy, Alembic, JWT, RBAC) · **Vue 3 + Vite + Pinia + Tailwind v4** · **Docker Compose**.
Database được **host riêng** (VPS riêng hoặc Supabase/Neon) — xem [`database/README.md`](database/README.md).
Quy tắc giao diện: [`CLAUDE.md`](CLAUDE.md).
Thông báo khẩn cấp (Mail, ntfy, MQTT) cho cả nhóm: [`docs/HUONG_DAN_THONG_BAO.md`](docs/HUONG_DAN_THONG_BAO.md).

## Chạy ở máy local

```bash
# 1) Database (chạy một lần, dữ liệu nằm trong volume smart-posture_pgdata)
cd database && cp .env.example .env && docker compose up -d && cd ..

# 2) Ứng dụng
cp .env.example .env
#   ENVIRONMENT=development   (tắt kiểm tra secret mẫu, bật Swagger)
#   POSTGRES_HOST=host.docker.internal, POSTGRES_PASSWORD giống database/.env
docker compose up --build
```
Mở http://localhost (hoặc `HTTP_PORT` bạn đặt). Swagger: http://localhost/api/v1/docs.

**Test quên mật khẩu khi chưa có SMTP:** bấm "Quên mật khẩu?", rồi xem link trong log:
```bash
docker compose logs backend | grep -A6 "EMAIL NOT SENT"
```

## Triển khai VPS

```bash
# VPS ứng dụng
git clone <repo> && cd smart-posture
cp .env.example .env && nano .env   # DATABASE_URL hoặc POSTGRES_*, JWT_SECRET_KEY, SMTP_*, PUBLIC_APP_URL
docker compose up --build -d
```
Database: làm theo `database/README.md` (managed, VPS riêng, hoặc cùng máy). Backend tự chờ DB sẵn sàng → chạy migration → tạo admin đầu tiên → khởi động.

## Chạy dev trên Windows với ESP32-CAM thật

`start_dev.bat` chạy cả hệ thống: PostgreSQL (Docker, cổng 5434), backend FastAPI (:8000, nghe UDP 4210 để tự tìm ESP32-CAM),
frontend Vite (:5173) và edge AI worker (MediaPipe). Lần đầu nó tự tạo `database/.env` và `backend/.env`
(`tools/make_dev_env.py`). Log nằm ở `.devlogs/`, dừng bằng `stop_dev.bat`.

## Cấu trúc

Tra nhanh tính năng nào nằm ở file nào: [CODEMAP.md](CODEMAP.md).

```
backend/
├── alembic/versions/           # 0001 users · 0002 token_version + password_reset_tokens · 0003 monitoring
├── app/
│   ├── api/
│   │   ├── deps.py             # get_current_user (kiểm tra role + token_version), require_roles(), client_ip
│   │   ├── cookies.py          # refresh cookie HttpOnly
│   │   └── v1/endpoints/       # auth · users · wifi · live (edge worker) · monitoring
│   ├── core/                   # config.py (DB ngoài, SSL, SMTP, Telegram) · monitoring_config.py · security.py · rate_limit.py
│   ├── crud/                   # user.py · password_reset.py
│   ├── models/                 # User, PasswordResetToken, Device, MonitorSettings, PostureReading, Alert
│   ├── services/               # auth · password · email · notify (SOS) · monitoring · analytics · live_state · servo · wifi
│   └── scripts/                # wait_for_db · bootstrap · create_admin · seed_demo
└── tests/
config/monitoring.toml          # mọi ngưỡng tư thế và cảnh báo, dùng chung cho edge, backend, frontend
database/                       # stack Postgres riêng, SSL overlay, backup.sh, schema.sql (tham khảo)
edge/                           # edge AI worker, xem edge/README.md
├── posture/                    # thư viện AI: config, features, alert_engine, drowsiness, calibration, camera_finder,
│                               # board_output, backend_client, mjpeg_reader, mjpeg_relay, video_source, preview
├── scripts/live_posture.py     # edge worker chạy thật (start_dev.bat gọi file này)
├── scripts/dataset/            # quay video, trích ảnh, trích đặc trưng, phân tích chọn ngưỡng
├── scripts/bench/              # đo hiệu năng stream và độ bền model
└── tests/
firmware/                       # ESP32-CAM (Arduino), xem firmware/README.md
frontend/src/
├── api/                        # http (auto refresh) · auth · iot · live · wifi · errors (VN)
├── components/
│   ├── ui/                     # AppIcon, PageHeader, BentoCell, StatTile, StatusBadge, FormField, Toast…
│   ├── charts/                 # ColumnChart, LineChart, HeatmapGrid, TimelineStrip (SVG, có tooltip)
│   ├── analytics/              # AnalyticsPanel (trang Lịch sử)
│   └── iot/                    # CameraFeed (khung xương), DeviceServoControl, WifiSetup, LedIndicator, MetricBar
├── composables/                # useLiveStream (dữ liệu edge AI), useAsync, useElementWidth
├── constants/iot.ts            # nhãn cảnh báo
├── types/iot.ts                # hợp đồng dữ liệu IoT
└── views/
    ├── auth/                   # Login, Register, ForgotPassword, ResetPassword
    └── app/                    # Dashboard, LiveMonitor, History, Alerts, Devices, MonitorSettings, Settings
tools/make_dev_env.py           # tạo .env dev cho start_dev.bat
```

## API

| Method | Path | Quyền | Mô tả |
|---|---|---|---|
| POST | `/api/v1/auth/register` | public | Tạo tài khoản (role luôn `user`) |
| POST | `/api/v1/auth/login` | public | OAuth2 form, `username` = username **hoặc** email. Giới hạn 10 lần / 5 phút |
| POST | `/api/v1/auth/refresh` | cookie | Access token mới + xoay vòng refresh cookie |
| POST | `/api/v1/auth/logout` | public | Xóa refresh cookie |
| POST | `/api/v1/auth/forgot-password` | public | Luôn trả 202 cùng một thông điệp (chống dò email) |
| GET | `/api/v1/auth/reset-password/verify?token=` | public | Kiểm tra link còn hiệu lực, trả email đã che |
| POST | `/api/v1/auth/reset-password` | public | Đặt mật khẩu mới bằng token một lần |
| GET / PATCH | `/api/v1/users/me` | user | Xem / sửa họ tên |
| POST | `/api/v1/users/me/password` | user | Đổi mật khẩu, đăng xuất mọi phiên khác |
| GET | `/api/v1/devices` | user | Thiết bị của tôi và thiết bị chưa có chủ |
| POST | `/api/v1/devices/{uuid}/claim` · `/release` | user | Nhận / trả thiết bị |
| PATCH | `/api/v1/devices/{uuid}` | user | Đổi tên thiết bị |
| GET / POST | `/api/v1/devices/{uuid}/servo` | user | Đọc / chỉnh góc pan-tilt |
| POST | `/api/v1/wifi` · GET `/wifi/logs` · GET `/cameras` | user | Đổi Wi-Fi ESP32-CAM, log UDP, tìm camera trong mạng |
| GET | `/api/v1/live/state` | user | Trạng thái trực tiếp từ edge AI |
| GET | `/api/v1/posture/dashboard` · `/history` · `/analytics` | user | Tổng quan, lịch sử theo ngày, phân tích |
| GET / POST | `/api/v1/focus-sessions` | user | Phiên Pomodoro của một ngày (`?date=`), ghi phiên vừa kết thúc |
| GET | `/api/v1/raw/readings` · `/raw/readings.csv` · `/raw/alerts` | user | Dữ liệu gốc một ngày (`?date=`): bản ghi 5 giây có phân trang và lọc, CSV, cảnh báo đủ cột |
| GET | `/api/v1/alerts` · POST `/alerts/{uuid}/ack` · POST `/alerts/ack-all` | user | Cảnh báo, đánh dấu đã xem |
| GET / PUT | `/api/v1/settings/monitoring` | user | Ngưỡng, còi, người nhận SOS |
| POST | `/api/v1/settings/monitoring/reset` · PUT `/demo` | user | Về mặc định, bật/tắt chế độ demo |
| POST | `/api/v1/settings/monitoring/calibrate` · `/buzzer-test` · `/sos-test` | user | Hiệu chỉnh tư thế, thử còi, thử gửi SOS |
| POST | `/api/v1/edge/state` · GET `/edge/cameras` | header `X-Edge-Token` | Edge worker đẩy trạng thái, nhận cấu hình, tìm camera |
| GET | `/api/v1/health` | public | Health check (có kiểm tra DB) |

## Bảo mật mật khẩu

- **Đổi mật khẩu**: phải nhập đúng mật khẩu hiện tại; mật khẩu mới phải khác mật khẩu cũ. Sau khi đổi, `token_version` tăng lên nên mọi JWT cũ bị từ chối (tức các thiết bị khác bị đăng xuất), phiên hiện tại được cấp token mới, và người dùng nhận email thông báo.
- **Quên mật khẩu**: phản hồi giống hệt nhau dù email có tồn tại hay không. Tài khoản bị khóa không nhận được email. Mỗi tài khoản tối đa 3 yêu cầu/giờ, mỗi IP tối đa 5 yêu cầu/giờ. Yêu cầu mới làm vô hiệu link cũ.
- **Token đặt lại**: chuỗi ngẫu nhiên 256-bit, database chỉ lưu SHA-256. Token dùng một lần, hết hạn sau 30 phút, và được khóa dòng (`SELECT … FOR UPDATE`) để chống gửi trùng. Đặt lại xong thì mọi phiên đăng nhập bị thu hồi.
- Rate limit hiện lưu trong bộ nhớ, tính riêng cho từng worker. Khi chạy nhiều máy cần chuyển sang Redis.
