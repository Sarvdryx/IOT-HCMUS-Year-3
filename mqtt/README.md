# MQTT

Backend đẩy dữ liệu lên broker, điện thoại subscribe để theo dõi và nhận cảnh báo khẩn cấp (SOS).
Hướng dẫn cài cho cả nhóm: [`docs/HUONG_DAN_THONG_BAO.md`](../docs/HUONG_DAN_THONG_BAO.md).

| Topic | Nội dung |
|---|---|
| `postureai/<khóa người dùng>/state` | Trạng thái hiện tại dạng JSON (retain) |
| `postureai/<khóa người dùng>/status` | `good`, `bad`, `slumped`, `no_person` (retain) |
| `postureai/<khóa người dùng>/alert` | Cảnh báo bắt đầu / kết thúc |
| `postureai/<khóa người dùng>/sos` | Cảnh báo khẩn cấp gục xuống bàn (QoS 1) |
| `postureai/backend/online` | `1` khi backend chạy, `0` khi tắt (retain, LWT) |

Khóa người dùng và địa chỉ broker hiện ở **Cài đặt → Thiết bị → MQTT** trên web.

## Chọn broker

| Cách | Cấu hình | Điện thoại nhận được khi |
|---|---|---|
| Broker công cộng (mặc định khi dev) | `MQTT_HOST=broker.hivemq.com` | Có Internet, ở mạng nào cũng được. Ai cũng đọc được: chỉ để demo |
| Mosquitto trên laptop | `MQTT_HOST=127.0.0.1` + `cd mqtt && docker compose up -d` | Cùng Wi-Fi với laptop, firewall mở TCP 1883 |
| Mosquitto trong Docker / VPS | `docker compose up -d` ở thư mục gốc (service `mosquitto`), đặt `MQTT_PUBLIC_HOST` | Truy cập được IP/tên miền của máy chủ |

## Nhận thông báo trên điện thoại

1. Cài **IoT MQTT Panel** (Android) hoặc **MQTTool** (iOS).
2. Thêm broker: host và port như trên web, không cần username/password.
3. Subscribe `<topic>/sos`, bật thông báo cho topic đó và cho app chạy nền.
4. Trên web bấm **Gửi thử** ở thẻ liên hệ khẩn cấp: điện thoại nhận một tin có `"test": true`.

Kiểm tra từ máy tính khi dùng Mosquitto cục bộ: `docker exec aiot-dev-mqtt-mosquitto-1 mosquitto_sub -t "postureai/#" -v`

## Bảo mật

`mosquitto.conf` cho phép kết nối ẩn danh, chỉ dùng trong mạng LAN để demo. Topic mỗi người là khóa HMAC
khó đoán, nhưng ai trong cùng mạng vẫn subscribe được `#`. Khi đưa broker ra Internet:

```
# mosquitto.conf
allow_anonymous false
password_file /mosquitto/config/passwd
```
Tạo file bằng `docker run --rm -it -v ${PWD}/mqtt:/m eclipse-mosquitto:2 mosquitto_passwd -c /m/passwd postureai`,
mount thêm file đó vào container, rồi đặt `MQTT_USER` / `MQTT_PASSWORD` cho backend. Nên bật TLS (port 8883).
