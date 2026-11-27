# Smart Posture & Health Monitoring System — MVP

**FastAPI + PostgreSQL** (async SQLAlchemy, Alembic, JWT, RBAC) · **Vue 3 + Vite + Pinia + Tailwind v4** · **Docker Compose**.
Database được **host riêng** (VPS riêng hoặc Supabase/Neon) — xem [`database/README.md`](database/README.md).
Quy tắc giao diện: [`CLAUDE.md`](CLAUDE.md).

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

## Cấu trúc

```
backend/
├── alembic/versions/           # 0001 users · 0002 token_version + password_reset_tokens
├── app/
│   ├── api/
│   │   ├── deps.py             # get_current_user (kiểm tra role + token_version), require_roles(), client_ip
│   │   ├── cookies.py          # refresh cookie HttpOnly
│   │   └── v1/endpoints/       # auth.py · users.py · admin.py
│   ├── core/                   # config.py (DB ngoài, SSL, SMTP) · security.py · rate_limit.py
│   ├── crud/                   # user.py · password_reset.py
│   ├── models/                 # User, UserRole, PasswordResetToken
│   ├── services/               # auth.py · password.py · email.py · user_admin.py
│   └── scripts/                # wait_for_db · bootstrap · create_admin
database/                       # stack Postgres riêng, SSL overlay, backup.sh, schema.sql (tham khảo)
frontend/src/
├── api/                        # http (auto refresh) · auth · admin · iot (mock) · errors (VN)
├── components/
│   ├── ui/                     # AppIcon, PageHeader, BentoCell, StatTile, StatusBadge, FormField, Toast…
│   ├── charts/                 # ColumnChart, LineChart, TimelineStrip (SVG, có tooltip)
│   └── iot/                    # CameraFeed (khung xương), PanTiltControl, LedIndicator, MetricBar
├── composables/                # useLiveStream (mô phỏng 1 Hz), useAsync, useElementWidth
├── mocks/iot.ts                # dữ liệu giả có seed — xóa khi có API thật
├── types/iot.ts                # hợp đồng dữ liệu IoT (theo danh sách phần cứng)
└── views/
    ├── auth/                   # Login, Register, ForgotPassword, ResetPassword
    ├── app/                    # Dashboard, LiveMonitor, History, Alerts, Devices, Settings
    └── admin/                  # Overview, Users, Devices, Thresholds, AiLogs
```

## API

Tính năng đổi Wi-Fi ESP32-CAM và theo dõi UDP trên web: xem [hướng dẫn chạy và test](docs/esp32-wifi.md).

Tự tìm ESP32-CAM và xem ảnh trên trang Giám sát trực tiếp, không cần nhập IP: xem [hướng dẫn camera](docs/esp32-camera.md).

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
| GET | `/api/v1/admin/stats` · `/admin/users` | admin | Thống kê, danh sách |
| PATCH | `/api/v1/admin/users/{uuid}` | admin | Đổi role / khóa |
| GET | `/api/v1/health` | public | Health check (có kiểm tra DB) |

Các trang thiết bị / giám sát / lịch sử / cảnh báo / ngưỡng / nhật ký AI hiện dùng **dữ liệu mô phỏng**
(`frontend/src/api/iot.ts`). Mỗi hàm ở đó đã ghi chú endpoint dự kiến.

## Bảo mật mật khẩu

- **Đổi mật khẩu**: phải nhập đúng mật khẩu hiện tại; mật khẩu mới phải khác mật khẩu cũ. Sau khi đổi, `token_version` tăng lên nên mọi JWT cũ bị từ chối (tức các thiết bị khác bị đăng xuất), phiên hiện tại được cấp token mới, và người dùng nhận email thông báo.
- **Quên mật khẩu**: phản hồi giống hệt nhau dù email có tồn tại hay không. Tài khoản bị khóa không nhận được email. Mỗi tài khoản tối đa 3 yêu cầu/giờ, mỗi IP tối đa 5 yêu cầu/giờ. Yêu cầu mới làm vô hiệu link cũ.
- **Token đặt lại**: chuỗi ngẫu nhiên 256-bit, database chỉ lưu SHA-256. Token dùng một lần, hết hạn sau 30 phút, và được khóa dòng (`SELECT … FOR UPDATE`) để chống gửi trùng. Đặt lại xong thì mọi phiên đăng nhập bị thu hồi.
- Rate limit hiện lưu trong bộ nhớ, tính riêng cho từng worker. Khi chạy nhiều máy cần chuyển sang Redis.
