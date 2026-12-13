# Hướng dẫn chạy thông báo khẩn cấp (Mail · ntfy · MQTT)

Khi phát hiện người dùng gục xuống bàn quá thời gian cài đặt (mặc định 30 giây), backend gửi SOS qua mọi kênh đã cấu hình:

| Kênh | Đến đâu | Cấu hình ở |
|---|---|---|
| **Mail** | Hộp thư người nhận | `backend/.env` (SMTP) + email người nhận trên web |
| **ntfy** | Thông báo đẩy trên app ntfy của điện thoại | Topic trên web, không cần `.env` |
| **MQTT** | Topic `postureai/<khóa>/sos` trên broker, xem bằng app IoT MQTT Panel | `backend/.env` (MQTT) |

Không cần ESP32 để thử: nút **Gửi tin kiểm tra** đi đúng đường gửi của SOS thật.

---

## 1. Lấy code

```
cd C:\work\AIOT
git checkout feat/posture-ai
git pull
```

## 2. Lấy file `.env` từ Drive

Nhóm trưởng / Huy chia sẻ riêng 2 file trên Drive (không có trong git vì chứa mật khẩu):
`database/.env` và `backend/.env`.

**Máy chưa từng chạy `start_dev.bat`** (chưa có `backend/.env`): chép cả 2 file vào đúng thư mục trong repo.

**Máy đã từng chạy `start_dev.bat`**: **đừng** ghi đè `database/.env`. Database dev đã được tạo với mật khẩu cũ của máy bạn,
đổi file thì backend sẽ không đăng nhập được PostgreSQL. Chỉ mở `backend/.env` của bạn và chép thêm 2 khối sau từ file trên Drive
(nếu đã có dòng cùng tên thì sửa dòng đó, đừng để trùng):

```
# Mail
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...
SMTP_FROM=PostureAI <...>
SMTP_STARTTLS=true
SMTP_SSL=false

# MQTT
MQTT_HOST=broker.hivemq.com
MQTT_PORT=1883
MQTT_TLS=false
```

Các biến còn lại (mật khẩu DB, `JWT_SECRET_KEY`, mật khẩu admin, `EDGE_TOKEN`) do `tools/make_dev_env.py` tự sinh, không cần sửa.

> Muốn dùng Gmail của riêng mình: bật Xác minh 2 bước, tạo App Password ở https://myaccount.google.com/apppasswords
> rồi điền `SMTP_USER`, `SMTP_PASSWORD` (16 ký tự, bỏ dấu cách), `SMTP_FROM`.

## 3. Chạy

1. Mở Docker Desktop.
2. Chạy `stop_dev.bat` (nếu đang chạy) rồi `start_dev.bat`. Script tự cài thư viện Python và `npm install`.
3. Mở http://localhost:5173, đăng nhập `admin` với `FIRST_ADMIN_PASSWORD` trong `backend/.env`.

Mỗi máy có database riêng, nên cài đặt trên web (email người nhận, topic ntfy) mỗi người tự làm ở bước 4.

## 4. Cài từng kênh

Vào **Cài đặt → tab Cảnh báo → thẻ Báo khẩn cấp**.

### Mail
- Ô **Email**: nhập địa chỉ sẽ nhận SOS, bấm **Lưu**.

### ntfy (thông báo đẩy về điện thoại)
1. Bấm **Tạo ngẫu nhiên** để có topic dạng `postureai-xxxx`, bấm **Lưu**. Đừng tự đặt tên dễ đoán, ai biết topic cũng đọc được.
2. Điện thoại: cài app **ntfy** (Google Play / App Store), bấm **+**, dán đúng topic đó, server để mặc định `ntfy.sh`.
3. Android: tắt tối ưu pin cho ntfy (Cài đặt → Ứng dụng → ntfy → Pin → Không hạn chế) để nhận ngay.

### MQTT
1. Web: **Cài đặt → tab Thiết bị → thẻ MQTT**. Thẻ hiện broker `broker.hivemq.com:1883` và các topic. Bấm **Chép** ở dòng `sos`.
2. Điện thoại: cài **IoT MQTT Panel** (Android) hoặc **MQTTool** (iOS). Tạo kết nối mới:

   | Ô | Điền |
   |---|---|
   | Connection name | `PostureAI` |
   | Client ID | Tên riêng của bạn, ví dụ `phone-nhat` (mỗi máy một tên, trùng sẽ bị đá ra) |
   | Broker Web/IP address | `broker.hivemq.com` |
   | Port | `1883` |
   | Network protocol | `TCP` |
   | Username / Password, SSL | Để trống / tắt |

3. **Add dashboard** (đặt tên `SOS`), mở dashboard, đợi biểu tượng đám mây hết gạch chéo.
4. **ADD A PANEL → Text Log**, dán topic `.../sos` vừa chép, bật thông báo cho panel nếu app có, **Create**.

## 5. Thử

Trên web bấm **Gửi tin kiểm tra** (góc phải thẻ Báo khẩn cấp). Kết quả đúng:

- Web báo `Đã gửi tin kiểm tra qua: ntfy, mqtt, email`
- Gmail nhận mail "PostureAI: xác nhận kênh cảnh báo khẩn cấp" (xem cả Spam)
- App ntfy hiện thông báo
- Panel MQTT hiện một dòng JSON có `"test": true`

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân / cách sửa |
|---|---|
| Danh sách kênh thiếu `email` | Xem `.devlogs\backend.log`, tìm `Failed to send e-mail`. `535 Username and Password not accepted` = sai App Password |
| Thiếu `mqtt`, thẻ MQTT ghi "chưa cấu hình" | `backend/.env` chưa có `MQTT_HOST`, hoặc chưa chạy lại `start_dev.bat` |
| App MQTT không kết nối (đám mây gạch chéo) | Sai host/port, hoặc điện thoại không có Internet. Không bật SSL với port 1883 |
| Thiếu `ntfy` | Chưa bấm **Lưu** sau khi tạo topic, hoặc laptop không có Internet |
| ntfy báo trễ | Tắt tối ưu pin cho app ntfy |
| Backend không chạy sau khi chép `.env` | Đã ghi đè `database/.env` trên máy cũ. Lấy lại file cũ, hoặc xóa database dev: `docker compose -p aiot-dev -f database/docker-compose.yml -f database/docker-compose.dev.yml down -v` (mất dữ liệu dev) |
| Lỗi thiếu module `three` khi mở web | Chạy `npm install` trong `frontend/` |

## Bảo mật

- `.env` chứa App Password Gmail: chỉ chia sẻ trên Drive cho từng thành viên, không bật "ai có link cũng xem", không commit lên git.
- `broker.hivemq.com` là broker công cộng: ai subscribe `postureai/#` cũng thấy tin. Đủ cho demo; khi demo nói rõ kênh SOS chính là Mail và ntfy.
- Muốn broker riêng tư: xem [`mqtt/README.md`](../mqtt/README.md) (Mosquitto có mật khẩu, hoặc HiveMQ Cloud).
- Nộp đồ án xong: xóa App Password ở trang Google.
