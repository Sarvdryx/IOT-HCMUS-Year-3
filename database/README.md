# Database — host riêng

Từ bản này, PostgreSQL **không còn chạy chung** với API/web. Ứng dụng (`../docker-compose.yml`)
kết nối tới database qua mạng, nên bạn có thể đặt database ở bất kỳ đâu:

| Cách | Khi nào dùng | Cấu hình trong `../.env` |
|---|---|---|
| **A. Managed** (Supabase, Neon, RDS…) | Không muốn tự lo backup/bảo trì | `DATABASE_URL=<chuỗi kết nối của nhà cung cấp>` |
| **B. VPS database riêng** | Muốn tự kiểm soát, rẻ | `POSTGRES_HOST=<IP VPS db>` + `DB_SSL_MODE=require` |
| **C. Cùng máy** (dev / VPS nhỏ) | Chạy thử local | `POSTGRES_HOST=host.docker.internal` |

Bảng và cột luôn do **migration của backend** tạo (`alembic upgrade head` chạy mỗi lần backend khởi động).
Bạn chỉ cần một database **trống** + tài khoản có quyền tạo bảng. `schema.sql` chỉ để tham khảo.

---

## A. Managed database (Supabase / Neon)

1. Tạo project, lấy **connection string**.
   - **Supabase**: *Connect → Session pooler* (cổng **5432**). Nếu dùng *Transaction pooler* (cổng **6543**) thì thêm `DB_USE_PGBOUNCER=true`.
   - **Neon**: dùng chuỗi có `?sslmode=require`.
2. Dán vào `../.env`:
   ```env
   DATABASE_URL=postgresql://postgres.xxxx:MAT_KHAU@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require
   ```
   `sslmode` trong URL được tự nhận diện. Mật khẩu có ký tự đặc biệt (`@ : / #`) phải được URL-encode (`@` → `%40`).
3. Giới hạn kết nối: mỗi worker uvicorn mở tối đa `DB_POOL_SIZE + DB_MAX_OVERFLOW`. Gói free thường cho ~60 kết nối → giữ mặc định `5 + 5` với `UVICORN_WORKERS=2`.

## B. VPS database riêng (dùng thư mục này)

Trên **VPS database**:
```bash
git clone <repo> && cd smart-posture/database
cp .env.example .env && nano .env        # mật khẩu mạnh: openssl rand -base64 24
# cho phép kết nối từ mạng:
#   DB_BIND_ADDRESS=0.0.0.0
docker compose up -d

# Firewall: CHỈ cho VPS ứng dụng vào cổng 5432
sudo ufw allow OpenSSH
sudo ufw allow from <IP_VPS_UNG_DUNG> to any port 5432 proto tcp
sudo ufw enable
```
> Lưu ý: Docker có thể bỏ qua ufw với cổng đã publish. Kiểm tra từ một máy khác: `nc -zv <IP_DB> 5432` phải **bị từ chối**. Cách chắc chắn hơn: dùng mạng private của nhà cung cấp VPS (cùng region) và đặt `DB_BIND_ADDRESS=<IP private>`.

Trên **VPS ứng dụng**, trong `../.env`:
```env
POSTGRES_HOST=<IP hoặc domain VPS database>
POSTGRES_USER=posture
POSTGRES_PASSWORD=<giống database/.env>
POSTGRES_DB=posture
DB_SSL_MODE=require          # sau khi bật SSL bên dưới
```

### Bật SSL (khuyến nghị khi đi qua internet)
```bash
cd database && mkdir -p certs
openssl req -new -x509 -days 3650 -nodes -subj "/CN=<domain-hoặc-IP-db>" \
  -keyout certs/server.key -out certs/server.crt
sudo chown 70:70 certs/server.key certs/server.crt   # uid của user postgres trong image alpine
sudo chmod 600 certs/server.key
docker compose -f docker-compose.yml -f docker-compose.ssl.yml up -d
```
Với chứng chỉ tự ký, dùng `DB_SSL_MODE=require` (mã hóa, không xác thực CA). Muốn `verify-full`, copy `server.crt` sang VPS ứng dụng và đặt `DB_SSL_ROOT_CERT=/path/server.crt` (mount vào container backend).

## C. Cùng máy (phát triển local)

```bash
cd database && cp .env.example .env     # giữ DB_BIND_ADDRESS=127.0.0.1
docker compose up -d
cd .. && docker compose up --build      # ../.env: POSTGRES_HOST=host.docker.internal
```
- **Windows/macOS (Docker Desktop)**: chạy ngay.
- **Linux** (VPS chạy cả hai): container không vào được `127.0.0.1` của host → đặt `DB_BIND_ADDRESS=172.17.0.1` trong `database/.env`.
- Volume tên `smart-posture_pgdata` → **dữ liệu của bản all-in-one cũ được giữ nguyên**.

---

## Backup & khôi phục

```bash
./backup.sh                                   # -> backups/posture_YYYYmmdd_HHMMSS.sql.gz, giữ 7 bản
# tự động lúc 3h sáng:
crontab -e   # 0 3 * * * /duong/dan/smart-posture/database/backup.sh >> /var/log/posture-backup.log 2>&1

# khôi phục vào database TRỐNG:
gunzip -c backups/<file>.sql.gz | docker compose exec -T db psql -U posture -d posture
```
Nhớ copy file backup **ra khỏi** VPS (rclone/S3/Google Drive). Managed DB (Supabase/Neon) có backup sẵn theo gói.

## Cập nhật schema khi đang chạy

Không đổi so với trước: sửa model → `alembic revision --autogenerate` → commit migration → trên VPS ứng dụng
**backup database** rồi `git pull && docker compose up --build -d`. Backend tự chạy migration lên database ở xa.
