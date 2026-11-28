# Firmware ESP32-CAM

`IOTProject.ino` dùng board AI Thinker ESP32-CAM (`board_config.h`).
API cấu hình Wi-Fi ở cổng 8080; camera ở cổng 80. Wi-Fi lưu trong Preferences/NVS.

## Bản sửa thông báo IP

Trước đây IP chỉ xuất hiện trong log lúc khởi động. Heartbeat mỗi 10 giây chỉ có uptime,
nên máy nhận vừa chuyển Wi-Fi sẽ bỏ lỡ IP. Nay firmware thông báo ngay sau khởi động
và mỗi 5 giây, ví dụ:

```text
[wifi-status] mode=STA ip=192.168.1.88 device_id=AABBCCDDEEFF ssid=Home rssi=-55 api_port=8080 uptime=120 seconds
```

Ở chế độ dự phòng, dòng thông báo dùng `mode=AP` và IP của AP thiết lập.
UDP broadcast được khởi tạo lại ở mỗi lần thông báo, cập nhật đích theo subnet STA hiện tại.
Mật khẩu không xuất hiện trong thông báo. Các gói đã mất không được phát lại;
thông báo định kỳ giúp máy nhận biết trạng thái mới nhất khi vào mạng muộn.

`device_id` được tạo từ eFuse của chip, giữ nguyên khi đổi IP và chuyển STA/AP.
Trang Giám sát trực tiếp dùng thông báo này để tự tìm camera và cập nhật địa chỉ,
không cần nhập IP. Cần nạp lại firmware để có trường ID; bản cũ đã có `[wifi-status]`
vẫn được tìm theo IP. Xem [hướng dẫn tự tìm camera](../docs/esp32-camera.md).

## Nạp lại và kiểm tra

1. **Phải nạp lại firmware**: thay đổi trên máy tính không tự cập nhật chương trình trong ESP32.
   Mở sketch trong Arduino IDE. Sketch cần nằm trong thư mục `IOTProject`, cùng tên với
   `IOTProject.ino`; nếu IDE yêu cầu chuyển thư mục, chuyển cả các file `.h`, `.cpp` và
   `partitions.csv` đi kèm vào thư mục sketch đó.
2. Chọn board **AI Thinker ESP32-CAM**, cổng COM đúng và partition đủ chỗ cho camera
   (Huge APP hoặc cấu hình custom tương ứng). Kiểm tra `CONFIG_PASSWORD`, `AP_SSID`,
   `AP_PASSWORD` trong sketch trước khi nạp; giữ cấu hình giống mạch hiện tại nếu muốn dùng tiếp.
3. Với mạch nạp UART/Arduino UNO: đưa GPIO0 xuống GND, reset để vào bootloader và Upload.
   Sau khi nạp thành công, bỏ nối GPIO0–GND rồi reset để chạy chương trình.
   Nếu không chọn xóa toàn bộ flash và không thay layout NVS, Wi-Fi đã lưu thường được giữ lại.
4. Gửi Wi-Fi mới từ web, cố tình chờ khoảng 20 giây rồi mới chuyển máy backend sang mạng mới.
   Mở khung log web, tìm `[wifi-status]` có IP mới, được lặp lại mỗi 5 giây.
   Nhập IP này vào ô IP thiết bị khi cần cấu hình lần tiếp theo.
5. Nếu mạng mới sai mật khẩu/không khả dụng, chờ hết thời gian kết nối 15 giây rồi kết nối
   AP `ESP32CAM-Setup` để cấu hình lại qua `192.168.4.1:8080`.

Không cần nạp lại ESP32 cho những lần đổi SSID/mật khẩu tiếp theo trên web.
Máy backend vẫn phải truy cập được mạng ESP32 và nhận UDP broadcast cổng 4210.

## Điều khiển pan/tilt từ Thiết bị của tôi

1. Nạp bản firmware mới cho **AI Thinker ESP32-CAM** theo các bước ở trên.
2. Đặt `ESP32_API_PASSWORD` trong file `.env` của backend bằng giá trị `CONFIG_PASSWORD` trong [Config.h](Config.h), rồi khởi động lại backend. Docker Compose dùng `.env` ở thư mục gốc. Backend chạy trực tiếp dùng `backend/.env` khi khởi động từ thư mục `backend`.
3. Chạy edge worker với `--source http://<IP-ESP32-CAM>:81/stream` và cấu hình gửi trạng thái về backend như hiện tại. Máy chạy backend cần truy cập được ESP32-CAM qua cổng 8080.
4. Vào **Thiết bị của tôi**, gắn thiết bị vào tài khoản rồi dùng bốn nút ở ô **Servo Pan / Tilt**. Mỗi lần bấm thay đổi góc đặt 5° theo chiều ngang hoặc 3° theo chiều dọc. Firmware giới hạn pan trong 30–150° và tilt trong 0–50°.
