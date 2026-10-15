# Smart Posture & Health Monitoring System — MVP

Full-stack MVP: **FastAPI + PostgreSQL** (async SQLAlchemy, Alembic, JWT, RBAC) · **Vue 3 + Vite + Pinia + Tailwind v4** · **Docker Compose** (Postgres, API, Nginx).

## Chạy trên VPS (1 lệnh)

```bash
cp .env.example .env
# Sửa .env: JWT_SECRET_KEY (openssl rand -hex 32), POSTGRES_PASSWORD, FIRST_ADMIN_*
docker compose up --build -d
```

Mở `http://<IP-VPS>/` → đăng ký / đăng nhập. Tài khoản admin đầu tiên được tạo tự động từ `FIRST_ADMIN_*`.
Ở chế độ `ENVIRONMENT=production`, backend **từ chối khởi động** nếu `.env` còn giá trị mẫu.

Swagger (`/api/v1/docs`) chỉ bật khi `ENVIRONMENT=development`.

## Chạy local khi phát triển

```bash
# Backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export JWT_SECRET_KEY=$(openssl rand -hex 32) POSTGRES_HOST=localhost
alembic upgrade head && python -m app.scripts.bootstrap
uvicorn app.main:app --reload

# Frontend (proxy /api -> localhost:8000)
cd frontend && npm install && npm run dev   # http://localhost:5173
```

## Cấu trúc

```
backend/
├── alembic/                    # migrations (async env) — 0001 tạo users + enum user_role
├── app/
│   ├── api/
│   │   ├── deps.py             # get_current_user, require_roles(), CurrentUser, AdminUser
│   │   └── v1/
│   │       ├── router.py       # gom router — thêm devices/posture/ai_logs tại đây
│   │       └── endpoints/      # auth.py · users.py · admin.py
│   ├── core/                   # config.py (pydantic-settings) · security.py (bcrypt, JWT)
│   ├── crud/                   # truy cập DB thuần
│   ├── db/                     # Base (naming convention, TimestampMixin) · async session
│   ├── models/                 # SQLAlchemy ORM (User, UserRole)
│   ├── schemas/                # Pydantic v2
│   ├── services/               # nghiệp vụ: auth.py, user_admin.py
│   ├── scripts/                # bootstrap.py, create_admin.py
│   └── main.py
├── entrypoint.sh               # migrate -> seed admin -> uvicorn
└── Dockerfile
frontend/
├── src/
│   ├── api/                    # axios instance (auto refresh), authApi, adminApi
│   ├── components/             # FormField, PasswordStrength, AppIcon, AppLogo, PostureIllustration
│   ├── layouts/                # AuthLayout (split-screen) · AppLayout (navbar)
│   ├── router/                 # route guards: requiresAuth / guestOnly / roles
│   ├── stores/auth.ts          # Pinia: session, login/register/logout
│   ├── types/
│   └── views/                  # Login, Register, Dashboard, admin/AdminUsers, 403, 404
├── nginx.conf                  # SPA + reverse proxy /api -> backend
└── Dockerfile                  # node build -> nginx
docker-compose.yml · .env.example
```

## API

| Method | Path | Quyền | Mô tả |
|---|---|---|---|
| POST | `/api/v1/auth/register` | public | Tạo tài khoản (role luôn là `user`) |
| POST | `/api/v1/auth/login` | public | OAuth2 form: `username` (username **hoặc** email) + `password` |
| POST | `/api/v1/auth/refresh` | cookie | Đổi refresh cookie lấy access token mới (xoay vòng cookie) |
| POST | `/api/v1/auth/logout` | public | Xóa refresh cookie |
| GET | `/api/v1/users/me` | user | Thông tin người dùng hiện tại |
| GET | `/api/v1/admin/stats` | admin | Thống kê người dùng |
| GET | `/api/v1/admin/users?skip&limit&search` | admin | Danh sách người dùng |
| PATCH | `/api/v1/admin/users/{uuid}` | admin | Đổi `role` / `is_active` / `full_name` |
| GET | `/api/v1/health` | public | Health check (kiểm tra DB) |

## Thiết kế bảo mật

- **Access token** (15 phút) chỉ nằm trong bộ nhớ Pinia, gửi qua `Authorization: Bearer`. Không lưu localStorage.
- **Refresh token** (7 ngày) trong cookie `HttpOnly; SameSite=Strict; Path=/api/v1/auth` — JS không đọc được. Bật `COOKIE_SECURE=true` khi có HTTPS.
- Mỗi token có claim `type` (access/refresh không dùng lẫn được) và `jti` (sẵn cho blacklist sau này).
- JWT `sub` là `uuid` công khai, không lộ `id` tuần tự.
- Role được **đọc lại từ DB mỗi request** → hạ quyền / khóa tài khoản có hiệu lực ngay.
- Đăng ký công khai không thể tự gán `admin`. Admin không thể tự hạ quyền/khóa mình, và luôn còn ≥ 1 admin hoạt động.
- Chống dò tài khoản bằng timing (verify hash giả khi user không tồn tại). Chặn open-redirect ở `?redirect=`.
- Postgres không publish port ra ngoài; container backend chạy user không phải root.

## Mở rộng

- Thêm bảng: tạo model trong `app/models/`, import trong `app/models/__init__.py`, rồi `alembic revision --autogenerate -m "..."`.
- Bảo vệ route mới: `user: CurrentUser`, `admin: AdminUser`, hoặc `dependencies=[Depends(require_roles(UserRole.ADMIN))]`.
- Tạo/nâng admin thủ công: `docker compose exec backend python -m app.scripts.create_admin --email ... --username ... --password ...`

## Ghi chú

- `passlib 1.7.4` không tương thích `bcrypt >= 4.1` → đã pin `bcrypt==4.0.1`. Mật khẩu giới hạn 72 byte (giới hạn của bcrypt).
- Hai index `idx_users_email` / `idx_users_username` được giữ đúng theo schema gốc, dù constraint `UNIQUE` đã tự tạo index — có thể bỏ sau để giảm chi phí ghi.
- Chưa có: rate-limit đăng nhập, thu hồi refresh token phía server, HTTPS (gợi ý: đặt Caddy/Traefik hoặc certbot trước Nginx).
