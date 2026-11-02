# Các chỗ còn trống trong báo cáo đề xuất – Nhóm 06

> Trong file `.tex`, chỗ trống được đánh dấu bằng `\tbd{...}` (chữ đỏ `[Cần bổ sung: ...]`) hoặc `\thieu` (chữ đỏ `[?]` trong ô bảng).
> Điền xong chỗ nào thì xóa macro ở chỗ đó. Trước khi nộp, tìm `\tbd` và `\thieu` để chắc chắn không còn sót (hiện còn **0** chỗ).
>
> **Nộp 05/11 gồm cả PDF và slide `.pptx`** (Bảng 5.1, GĐ0).
>
> Hạn nộp: **22:00, 05/11/2026**. Tên file: `24127298_24127398_24127095.pdf`
>
> Cập nhật 02/11/2026: đã điền Phần 1, 2, 4, 5; thêm mục **2.5 Kiến trúc Edge AI** (chỉ mô tả, **không có mã nguồn** trong báo cáo vì đây là đề xuất – bản nháp mã nằm riêng ở `report/code/`, không được `\input` vào báo cáo). Chương 3 vẫn là chuẩn (ground truth) về phần cứng.

---

## 1. Các quyết định đã chốt (để tham khảo, không cần làm gì thêm)

- [x] **LED:** dùng 3 LED đơn. **Xanh** là ngồi đúng; **Vàng** là môi trường kém (độ sáng ảnh < 40/255 hoặc độ tin cậy AI < 0,5, kéo dài 10 giây); **Đỏ** là ngồi sai, ngồi quá gần hoặc ngồi quá lâu.
- [x] **Thiếu chân GPIO:** IC 74HC595 (GPIO 12/14/15) cho 3 LED và còi. Servo GPIO 13/2. HC-SR04 GPIO 1/3 (UART0), tháo dây khi nạp code, firmware không dùng Serial.
- [x] **Input khoảng cách:** HC-SR04.
- [x] **Autotracking:** đã bỏ.
- [x] **Triển khai:** mục tiêu VPS, demo chạy LAN (máy chủ trên laptop, thiết bị và laptop cùng vào điểm phát Wi-Fi của nhóm).
- [x] **Chi phí:** khoảng 635.000đ (Bảng 3.1, tổng 634.349đ).
- [x] **Phân vai:** SV1 = Nguyễn Nhựt Huy, SV2 = Vũ Duy Nhất (**nhóm trưởng**), SV3 = Lương Hưng Phát. Đã điền ở Ch1 (Bảng 1.1) và Ch4.
- [x] **Giao thức thiết bị ↔ máy chủ:** WebSocket `/api/v1/devices/ws`; ảnh JPEG gửi dạng nhị phân (6 byte đầu: số thứ tự + khoảng cách mm), trạng thái và lệnh dạng JSON.
- [x] **Mô hình AI:** MediaPipe Pose Landmarker bản lite, không huấn luyện lại, chỉ chọn ngưỡng trên ảnh mẫu; YOLOv8-pose là phương án dự phòng.
- [x] **Xác thực thiết bị:** mã ghép nối 6 ký tự (10 phút, dùng một lần) → máy chủ cấp device token 256-bit một lần, DB chỉ lưu SHA-256; thiết bị gửi token trong header `Authorization: Bearer` mỗi lần kết nối. Viết ở Ch2 mục 2.4.2, Ch5 đầu mục 9 tham chiếu tới đó.
- [x] **Lịch:** bám theo lịch HK1 2026–2027 (28/09–19/12/2026, 12 tuần, thi từ 21/12). Đề xuất nộp tuần 6; sản phẩm làm trong 6 tuần T7–T12. Cột "Tuần HK" ở Bảng 5.2 dùng số tuần học kỳ.
- [x] **Mô tả web viết vắn tắt** (mục 2.4): bỏ chi tiết kỹ thuật (JWT, bcrypt, giới hạn đăng nhập…) ở Ch2, Ch4 đầu mục 9, Ch5 đầu mục 9. Mục 2.4.2 "Ghép nối thiết bị" chỉ còn 1 đoạn.
- [x] **Bỏ toàn bộ đoạn mã** khỏi báo cáo (mục 2.4.2 và 2.5); Hình 2.3 vẽ lại cho không đè chữ.
- [x] **Thêm đầu mục 17 "Tích hợp và kiểm thử"** (SV2, 5%) ở Ch4 và Ch5. Để giữ SV2 = 33%: lắp ráp 6→5%, lưu trữ 6→5%, thống kê 7→5%, báo cáo 4→3%.
- [x] **Bỏ tính năng quản trị viên (admin)** (02/11): không còn vai trò `admin`, trang quản trị, quản lý người dùng, nhật ký AI. Mỗi tài khoản chỉ truy cập dữ liệu và thiết bị của mình. Ngưỡng cảnh báo chuyển sang cho **người dùng tự chỉnh** trong trang Cài đặt (Bảng 2.1 chức năng 22). Đã sửa Ch2, Ch4 (đầu mục 8, 9, 13), Ch5 (đầu mục 8, 9) và chú thích trong `code/`. Backend MVP vẫn còn RBAC `user/admin` và các trang `/admin` – nếu muốn đồng bộ code thì gỡ sau.
- [x] **Đã xóa:** số liệu thời gian ngồi máy tính của SV Việt Nam (Ch1), dòng ảnh chụp màn hình website (Ch2).
- [x] **Đặt thiết bị chéo ~45°** (02/11): lý do chọn thiết bị riêng thay vì webcam laptop viết ở cuối mục 1.3.1. Ch2 (đo khoảng cách, bảng ngưỡng) và Ch3 (vị trí đặt) đã sửa theo; ngưỡng khoảng cách là tới thiết bị, không phải tới màn hình.
- [x] **Hiệu chỉnh tư thế chuẩn** (02/11): ngồi thẳng 5 giây, bấm nút trên web → lưu góc cổ chuẩn; cảnh báo khi vượt chuẩn 15° (chưa hiệu chỉnh: 30° tuyệt đối). Đã sửa Ch2 (2.3.2, 2.5, Bảng 2.1 chức năng 22, bảng ngưỡng, trang Cài đặt), Ch4 đầu mục 13. **Code `report/code/alert_engine.py` chưa có** – thêm khi lập trình.
- [x] **LED dùng điện trở 220 Ω** (02/11): ~4 mA/LED ở 3,3V (1 kΩ chỉ ~0,9 mA, rất mờ). Bảng 3.1 tách dòng 1 kΩ (còn 1 cái cho chân B transistor) + dòng 220 Ω × 3; tổng tiền không đổi. Bảng nối chân đã sửa.
- [x] **Nguồn servo** (02/11): worst case ~1,7 A < 2 A; đã mở rộng dòng rủi ro "sụt áp khi servo quay" ở Ch5 (dây nguồn servo ngắn, giới hạn góc, không quay 2 servo cùng lúc).
- [x] **Phân vai và tỷ lệ 33/33/34%** giữ nguyên (02/11). **Lịch** giữ nguyên.
- [x] **Mục 2.5** đã đối chiếu với `report/code/`: các con số khớp. Firmware vẫn chưa nạp thử.
- [x] **Ch3:** cáp nạp đổi link sang cáp USB-B (UNO SMD CH340 dùng cổng Type-B, không kèm cáp; giá 27.000đ như cũ); link HC-SR04 đã kiểm tra đúng; LED có đủ link xanh/vàng/đỏ (cùng 285đ, Vf 2,2V). `ref.bib`: đã xóa các mục `shop_*` không dùng.

### Ngưỡng mặc định (ước lượng, Bảng 2.x `tab:nguong`)

| Ngưỡng | Giá trị |
|---|---|
| Tốc độ gửi ảnh | 2 khung/giây, JPEG 640×480 (ghế trống: 1 ảnh/5 giây) |
| Góc cổ vượt góc chuẩn (chưa hiệu chỉnh: góc cổ tối đa) | 15° (30°) |
| Tư thế sai / ngồi quá gần liên tục trước khi cảnh báo | 10 giây |
| Khoảng cách tối thiểu tới thiết bị | 50 cm |
| Thời gian ngồi liên tục tối đa | 45 phút (demo: 30 giây, hệ số tua 90) |
| Rời ghế bao lâu thì tính lại thời gian ngồi | 2 phút |
| LED đỏ sáng bao lâu thì bật còi bíp | 15 giây |
| Gục xuống bàn bao lâu thì còi liên tục + SOS | 30 giây |
| Độ sáng / độ tin cậy tối thiểu | 40/255 / 0,5 (kéo dài 10 giây → LED vàng) |

---

## 2. Việc cần nhóm làm

### Trước 22:00 ngày 05/11
- [ ] **Chú thích bản vẽ** (yêu cầu đề: chú thích rõ từng bộ phận) – dùng cùng công cụ đã làm `front.png`/`back.png`:
  - `right.png`, `left.png`: ESP32-CAM, HC-SR04, servo Pan, servo Tilt, khung Pan-Tilt, đế, buzzer, LED (bộ phận nào thấy được)
  - `top.png`: HC-SR04, ESP32-CAM, khung Pan-Tilt, servo, 3 LED, buzzer, đế
  - `in.png`: đã có Breadboard; thêm 3 LED, buzzer, lỗ luồn dây
- [ ] **Sơ đồ mạch `sodomach.png`** (Cirkit Designer): đổi 3 điện trở LED từ 1 kΩ thành 220 Ω cho khớp Bảng 3.1 và bảng nối chân.
- [ ] **Slide `.pptx`** – nộp cùng PDF.
- [ ] Đổi tên file PDF: `24127298_24127398_24127095.pdf`.

### Sau khi có phần cứng
- [ ] **Hiệu chỉnh các ngưỡng mặc định** ở bảng trên sau khi thử thực tế (Ch2 mục 2.3.2–2.3.4, Bảng `tab:canhbao`, `tab:nguong`, `tab:dotre`). Báo cáo đề xuất đã ghi rõ là "ước lượng ban đầu".
- [ ] Thêm hiệu chỉnh tư thế chuẩn vào `report/code/alert_engine.py` / `edge_inference.py`; nạp thử firmware.

---

## 2b. Chỗ chưa khớp cần nhóm xem xét (rà soát 02/11)

Đã sửa: Hình 2.2 (lưu đồ) thêm nhánh LED vàng và SOS; bỏ chữ "(nhóm tự vẽ)" ở Hình 2.2 và 2.3.

- [x] Đã sửa theo hướng an toàn (ghi ít cam kết chi tiết): đoạn giao thức ở 2.1 rút gọn, chỉ ghi "dự kiến dùng WebSocket"; GĐ2 ghi "các luồng căn bản" thay cho "3 luồng"; bỏ chế độ dự phòng mất mạng khỏi mục 2.5 (Hình 2.3, Bảng 2.4); Bảng 2.1 dòng 4 (còi), dòng 7 (phân loại "ví dụ"), dòng 13 (bỏ "đăng xuất các phiên khác"); Ch1 mục tiêu thêm "môi trường thiếu sáng"; Ch5 đầu mục 17 dời về tuần 11 cho khớp GĐ4 (tuần 12 vẫn là tuần dự phòng).
- [x] **Độ sáng LED** và **Nguồn servo**: đã xử lý (xem mục 1).
- [x] Ch3: cáp nạp, link HC-SR04, link LED – đã xử lý (xem mục 1).

---

## 3. Phần 3 – Phần cứng và bản vẽ (`Chapter3.tex`)

- [x] Cáp nạp, link HC-SR04, link LED, `ref.bib` – đã xử lý (xem mục 1).
- [x] `images/top.png` đúng góc nhìn từ trên xuống.
- [ ] Chú thích bản vẽ và sơ đồ mạch – xem mục 2 "Trước 22:00 ngày 05/11".

---

## 4. Ngoài file `.tex` (yêu cầu chung của checklist)

- [ ] Trang bìa, mục lục, tài liệu tham khảo – đã có sẵn trong template.
- [x] Build PDF trên máy (MiKTeX + biber, `latexmk -pdf main.tex`): font tiếng Việt và tài liệu tham khảo hiển thị đúng.
- [x] Tài liệu tham khảo in thô chữ **urlseen** (biblatex không hỗ trợ tiếng Việt) – đã sửa trong `main.tex`, giờ hiện "(truy cập ngày …)".
- [ ] Slide `.pptx` – nộp cùng PDF ngày 05/11.
- [ ] Cả nhóm có mặt đúng giờ vấn đáp.
