# Các chỗ còn trống trong báo cáo đề xuất – Nhóm 06

> Trong file `.tex`, chỗ trống được đánh dấu bằng `\tbd{...}` (chữ đỏ `[Cần bổ sung: ...]`) hoặc `\thieu` (chữ đỏ `[?]` trong ô bảng).
> Điền xong chỗ nào thì xóa macro ở chỗ đó. Trước khi nộp, tìm `\tbd` và `\thieu` để chắc chắn không còn sót (hiện còn **26** chỗ).
>
> Hạn nộp: **22:00, 05/11/2026**. Tên file: `24127298_24127398_24127095.pdf`
>
> Cập nhật 31/10/2026. Chương 3 là chuẩn (ground truth), các chương khác đã được đồng bộ theo.

---

## 1. Các quyết định đã chốt (để tham khảo, không cần làm gì thêm)

- [x] **LED:** dùng 3 LED đơn. **Xanh** là ngồi đúng; **Vàng** là môi trường kém (thiếu sáng, máy chủ nhận biết qua độ sáng ảnh và độ tin cậy của AI); **Đỏ** là ngồi sai, ngồi quá gần hoặc ngồi quá lâu. Đã đồng bộ ở Ch2 (Bảng 2.1, Bảng 2.2, lưu đồ, mục 2.3.2, danh sách cảnh báo) và ở Ch3.
- [x] **Thiếu chân GPIO:** dùng IC 74HC595 (GPIO 12/14/15) cho 3 LED và còi. Servo dùng GPIO 13/2. HC-SR04 dùng GPIO 1/3 (UART0), cần tháo dây khi nạp code. Đã sửa bảng rủi ro ở Ch5 cho khớp.
- [x] **Input khoảng cách:** giữ HC-SR04. Tên đã được thống nhất ở mọi chương.
- [x] **Autotracking:** đã bỏ (Ch2 chức năng 5, mục 2.3.5; tên vai trò SV3 ở Ch4 đổi thành "AI nhận diện, Logic cảnh báo và Triển khai").
- [x] **Triển khai:** mục tiêu là VPS, còn demo chạy LAN (máy chủ trên laptop, thiết bị và laptop cùng kết nối điểm phát Wi-Fi của nhóm). Đã cập nhật Ch2 (tổng quan, Hình 2.1, đoạn "Môi trường chạy"), Ch4 mục 15 và Ch5 (GĐ2, GĐ4, mục 15, rủi ro Wi-Fi).
- [x] **Chi phí:** Ch1 đã sửa thành "khoảng 635.000đ", tham chiếu tới Bảng 3.1 (tổng 634.349đ).

---

## 2. Việc cần nhóm chốt (ảnh hưởng nhiều chỗ)

- [ ] **Phân vai SV1 / SV2 / SV3 và nhóm trưởng.** Đã biết SV2 = Vũ Duy Nhất (Ch4 dòng 14). Còn thiếu ở Ch1 (dòng 26, 28, 30, 35) và Ch4 (dòng 13, 15, 87, 89, 91).
- [ ] **Hạn nộp sản phẩm cuối kỳ:** cần có để điền ngày cho kế hoạch ở Ch5.

---

## 3. Phần 1 – Giới thiệu (`Chapter1.tex`)

| Dòng | Chỗ trống | Gợi ý |
|---|---|---|
| 26, 28, 30 | `[?]` Vai trò (Phát, Huy, Nhất) | SV1/SV2/SV3, đánh dấu nhóm trưởng. Nhất là SV2 |
| 35 | Ghi chú vai trò | Điền xong cột vai trò thì xóa dòng này |
| 53 | *(Không bắt buộc)* Số liệu về thời gian ngồi máy tính của sinh viên VN | Phải có trích dẫn nguồn; không có thì xóa dòng |

---

## 4. Phần 2 – Chức năng (`Chapter2.tex`)

| Dòng | Chỗ trống | Gợi ý |
|---|---|---|
| 45 | Giao thức thiết bị ↔ máy chủ | Backend hiện dùng **WebSocket** (`/api/v1/devices/ws`), có thể điền luôn |
| 134 | Số khung hình/giây camera gửi lên | Ví dụ 2–5 fps |
| 169 | Tên mô hình AI và có tự huấn luyện không | YOLOv8-pose / MediaPipe Pose |
| 178 | Thời gian tư thế sai liên tục trước khi kết luận | Ví dụ 10 giây |
| 179 | Góc nghiêng cổ tối đa; thời gian ngồi liên tục tối đa | Số độ; ví dụ 45 phút |
| 188 | Ngưỡng ngồi quá gần màn hình | Ví dụ 50 cm |
| 211 | Số giây LED đỏ sáng trước khi còi kêu | Bảng 2.2 |
| 271 | *(Tùy chọn)* Ảnh chụp màn hình giao diện website | Không chèn thì xóa dòng |

**Cân nhắc thêm (không có macro):** LED vàng (môi trường kém) hiện chỉ mô tả theo định tính ("ảnh quá tối hoặc độ tin cậy thấp kéo dài", mục 2.3.2). Nếu muốn chặt chẽ, có thể thêm ngưỡng độ sáng hoặc độ tin cậy, và thêm vào danh sách ngưỡng admin cấu hình được (Bảng 2.1 dòng 26, mục 2.4.3).

---

## 5. Phần 3 – Phần cứng và bản vẽ (`Chapter3.tex`)

| Dòng | Vấn đề | Cần làm |
|---|---|---|
| 53 | **Cáp nạp** (đã có `\tbd`): tên ghi "Type A – Type B", nhưng link là cáp **Micro-USB** | Kiểm tra Arduino UNO SMD CH340 dùng cổng nào, rồi sửa tên hoặc link; xong thì xóa `\tbd` |
| 61 | Link HC-SR04 trỏ tới trang **"cam-bien-sieu-am-srf04"** | Kiểm tra sản phẩm trên trang đó có đúng HC-SR04 không; nếu không thì đổi link |
| 63 | Link LED trỏ tới **LED đỏ 5 mm**, nhưng cần đủ xanh, vàng, đỏ | Thêm link LED xanh và LED vàng, hoặc dùng link bộ LED nhiều màu; cập nhật giá nếu thay đổi |
| ~120 | Đã thêm **Hình "Góc nhìn từ trên xuống"** (`images/top.png`, trước đó có ảnh nhưng chưa dùng) | Kiểm tra lại ảnh có đúng góc nhìn không |
| 74–148 | Bản vẽ ngoài và bản vẽ trong đã có ảnh | Kiểm tra ảnh có **chú thích rõ từng bộ phận** (yêu cầu đề: tự vẽ, không dùng ảnh có sẵn) |

> `ref.bib` vẫn còn các mục `shop_*`, nhưng Bảng 3.1 dùng `\href` nên các mục này không được trích ở đâu. Nên xóa đi, hoặc chuyển cột Link sang `\cite`.

---

## 6. Phần 4 – Phân công (`Chapter4.tex`)

| Dòng | Chỗ trống |
|---|---|
| 13, 15 | Họ tên SV1, SV3 (SV2 = Vũ Duy Nhất đã điền) |
| 87, 89, 91 | Họ tên trong bảng tổng hợp tỷ lệ (SV2 = Vũ Duy Nhất) |

> Tỷ lệ 33/33/34% là mức đề xuất, nhóm xem lại.

---

## 7. Phần 5 – Kế hoạch (`Chapter5.tex`)

| Dòng | Chỗ trống | Gợi ý |
|---|---|---|
| 11 | Ngày nộp / vấn đáp cuối kỳ | |
| 24, 26, 28, 30, 32 | Ngày cụ thể cho giai đoạn 1 → 5 (tính từ tuần sau 05/11/2026) | |
| 79 | Cách xác thực thiết bị khi gửi dữ liệu | Backend hiện dùng **device token** cấp khi ghép nối bằng mã 6 ký tự (hết hạn khoảng 10 phút); database chỉ lưu SHA-256 của token |

---

## 8. Ngoài file `.tex` (yêu cầu chung của checklist)

- [ ] Trang bìa, mục lục, tài liệu tham khảo – đã có sẵn trong template.
- [ ] Build PDF trên máy, kiểm tra font tiếng Việt và danh mục tài liệu tham khảo (biber) hiển thị đúng. Lần sửa 31/10 chưa được build lại.
- [ ] Slide `.pptx` – làm sau.
- [ ] Cả nhóm có mặt đúng giờ vấn đáp.
