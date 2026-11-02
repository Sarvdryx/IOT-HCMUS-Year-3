# Các chỗ còn trống trong báo cáo đề xuất – Nhóm 06

> Trong file `.tex`, chỗ trống được đánh dấu bằng `\tbd{...}` (chữ đỏ `[Cần bổ sung: ...]`) hoặc `\thieu` (chữ đỏ `[?]` trong ô bảng).
> Điền xong chỗ nào thì xóa macro ở chỗ đó. Trước khi nộp, tìm `\tbd` và `\thieu` để chắc chắn không còn sót (hiện còn **1** chỗ: cáp nạp ở Ch3).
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

### Ngưỡng mặc định (ước lượng, Bảng 2.x `tab:nguong`)

| Ngưỡng | Giá trị |
|---|---|
| Tốc độ gửi ảnh | 2 khung/giây, JPEG 640×480 (ghế trống: 1 ảnh/5 giây) |
| Góc nghiêng cổ tối đa | 30° |
| Tư thế sai / ngồi quá gần liên tục trước khi cảnh báo | 10 giây |
| Khoảng cách tối thiểu tới màn hình | 50 cm |
| Thời gian ngồi liên tục tối đa | 45 phút (demo: 30 giây, hệ số tua 90) |
| Rời ghế bao lâu thì tính lại thời gian ngồi | 2 phút |
| LED đỏ sáng bao lâu thì bật còi bíp | 15 giây |
| Gục xuống bàn bao lâu thì còi liên tục + SOS | 30 giây |
| Độ sáng / độ tin cậy tối thiểu | 40/255 / 0,5 (kéo dài 10 giây → LED vàng) |

---

## 2. Việc cần nhóm làm

- [ ] **SV3 (Phát) review mục 2.5 Kiến trúc Edge AI** (nội dung mô tả) và bản nháp mã trong `report/code/` (không nằm trong báo cáo, dùng khi lập trình):
  - `device_firmware.ino`, `edge_inference.py`, `alert_engine.py` (đã chạy thử logic), `device_ws.py`, `device_pairing.py`
  - Lưu ý: góc cổ tính từ tai–vai chính xác nhất khi camera nhìn nghiêng; tên module `app.*` và các bảng `posture_readings`, `alerts`, `alert_thresholds` là dự kiến; firmware chưa nạp thử.
- [ ] **Hiệu chỉnh các ngưỡng mặc định** ở bảng trên sau khi thử thực tế (Ch2 mục 2.3.2–2.3.4, Bảng `tab:canhbao`, `tab:nguong`, `tab:dotre`).
- [ ] **Xem lại phân vai** SV1 = Huy, SV3 = Phát (gán theo việc Huy đang làm web). Đổi thì sửa Ch1 Bảng 1.1, Ch4 dòng 13–15 và bảng tổng hợp.
- [ ] **Tỷ lệ 33/33/34%** (17 đầu mục) là mức đề xuất, nhóm xem lại.
- [ ] **Lịch tuần** (Ch5 Bảng 5.1): GĐ0 T6 (02/11–08/11), GĐ1 T7 (09/11–15/11), GĐ2 T8 (16/11–22/11), GĐ3 T9–T10 (23/11–06/12), GĐ4 T11 (07/12–13/12), GĐ5 T12 (14/12–19/12). Lịch khá sát, cả nhóm xem lại.

---

## 2b. Chỗ chưa khớp cần nhóm xem xét (rà soát 02/11)

Đã sửa: Hình 2.2 (lưu đồ) thêm nhánh LED vàng và SOS; bỏ chữ "(nhóm tự vẽ)" ở Hình 2.2 và 2.3.

- [x] Đã sửa theo hướng an toàn (ghi ít cam kết chi tiết): đoạn giao thức ở 2.1 rút gọn, chỉ ghi "dự kiến dùng WebSocket"; GĐ2 ghi "các luồng căn bản" thay cho "3 luồng"; bỏ chế độ dự phòng mất mạng khỏi mục 2.5 (Hình 2.3, Bảng 2.4); Bảng 2.1 dòng 4 (còi), dòng 7 (phân loại "ví dụ"), dòng 13 (bỏ "đăng xuất các phiên khác"); Ch1 mục tiêu thêm "môi trường thiếu sáng"; Ch5 đầu mục 17 dời về tuần 11 cho khớp GĐ4 (tuần 12 vẫn là tuần dự phòng).
- [ ] **Độ sáng LED (kỹ thuật):** 74HC595 cấp 3,3V, LED qua 1 kΩ → dòng chỉ khoảng 1–1,5 mA, LED sẽ khá mờ. Cân nhắc 220–330 Ω (Bảng 3.1 dòng 10 và Bảng 3.2) và sửa số lượng/giá.
- [ ] **Nguồn (kỹ thuật):** 2 servo SG90 khi kẹt có thể kéo ~0,6 A mỗi con, cộng ESP32-CAM khi phát Wi-Fi ~0,3–0,5 A → gần 2 A của adapter. Đã có tụ 1000 µF; nên ghi thêm "giới hạn góc, không cho 2 servo quay cùng lúc" vào bảng rủi ro.
- [ ] Ch3 (đã biết): cáp nạp, link HC-SR04, link LED – xem mục 3.

---

## 3. Phần 3 – Phần cứng và bản vẽ (`Chapter3.tex`) – chưa làm

| Dòng | Vấn đề | Cần làm |
|---|---|---|
| 53 | **Cáp nạp** (đã có `\tbd`): tên ghi "Type A – Type B", nhưng link là cáp **Micro-USB** | Kiểm tra Arduino UNO SMD CH340 dùng cổng nào, rồi sửa tên hoặc link; xong thì xóa `\tbd` |
| 61 | Link HC-SR04 trỏ tới trang **"cam-bien-sieu-am-srf04"** | Kiểm tra sản phẩm trên trang đó có đúng HC-SR04 không; nếu không thì đổi link |
| 63 | Link LED trỏ tới **LED đỏ 5 mm**, nhưng cần đủ xanh, vàng, đỏ | Thêm link LED xanh và LED vàng, hoặc dùng link bộ LED nhiều màu; cập nhật giá nếu thay đổi |
| ~120 | Hình "Góc nhìn từ trên xuống" (`images/top.png`) | Kiểm tra lại ảnh có đúng góc nhìn không |
| 74–148 | Bản vẽ ngoài và bản vẽ trong | Kiểm tra ảnh có **chú thích rõ từng bộ phận** (yêu cầu đề: tự vẽ, không dùng ảnh có sẵn) |

> `ref.bib` vẫn còn các mục `shop_*`, nhưng Bảng 3.1 dùng `\href` nên các mục này không được trích ở đâu. Nên xóa đi, hoặc chuyển cột Link sang `\cite`.

---

## 4. Ngoài file `.tex` (yêu cầu chung của checklist)

- [ ] Trang bìa, mục lục, tài liệu tham khảo – đã có sẵn trong template.
- [ ] Build PDF trên máy, kiểm tra font tiếng Việt và danh mục tài liệu tham khảo (biber). Lần sửa 02/11 đã build thử bằng bản rút gọn (không có gói tiếng Việt/biblatex): phần mới không lỗi, báo cáo khoảng 35 trang. Cần build lại trên máy có đủ gói.
- [ ] Slide `.pptx` – làm sau.
- [ ] Cả nhóm có mặt đúng giờ vấn đáp.
