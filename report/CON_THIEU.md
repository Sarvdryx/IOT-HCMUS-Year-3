# Các chỗ còn trống trong báo cáo đề xuất – Nhóm 06

> Trong file `.tex`, chỗ trống được đánh dấu bằng `\tbd{...}` (chữ đỏ `[Cần bổ sung: ...]`) hoặc `\thieu` (chữ đỏ `[?]` trong ô bảng).
> Điền xong chỗ nào thì xóa macro ở chỗ đó. Trước khi nộp, tìm `\tbd` và `\thieu` để chắc chắn không còn sót.
>
> Hạn nộp: **22:00, 05/11/2026**. Tên file: `24127298_24127398_24127095.pdf`

---

## 1. Việc cần nhóm chốt trước (ảnh hưởng nhiều chỗ)

- [ ] **Phân vai SV1 / SV2 / SV3 và nhóm trưởng.** Điền xong thì 3 chỗ ở Phần 1 và 6 chỗ ở Phần 4 tự khớp.
- [ ] **Input đo khoảng cách** – xem mục 2, cần chốt chính thức với team.
- [ ] **LED RGB hay 3 LED đơn** – danh sách thiết bị đang ghi cả hai.
- [ ] **Cách xử lý thiếu chân GPIO trên ESP32-CAM** – liên quan tới chốt input và LED.
- [ ] **Hạn nộp sản phẩm cuối kỳ** – cần có để điền ngày cho kế hoạch.

---

## 2. ⚠️ Cần cân nhắc: input đo khoảng cách (chưa chốt)

Báo cáo hiện **đang viết theo cảm biến siêu âm HC-SR04**. Nếu team đổi sang cảm biến khác hoặc bỏ input này, cần sửa **tất cả** các chỗ dưới đây:

| File | Dòng | Nội dung đang viết |
|---|---|---|
| Chapter1.tex | ~44 | Mô tả sản phẩm: "kết hợp cảm biến siêu âm đo khoảng cách" |
| Chapter2.tex | 13 | Tổng quan hệ thống: thiết bị có HC-SR04 |
| Chapter2.tex | 25, 31 | Hình 2.1: khối "Thiết bị" có HC-SR04, mũi tên "ảnh + khoảng cách" |
| Chapter2.tex | 63 | Bảng chức năng, dòng 2: "Đo khoảng cách" (loại **Chính**) |
| Chapter2.tex | 79, 83, 97, 101, 119 | Bảng chức năng: các dòng 9, 11, 16, 18, 26 có nhắc tới khoảng cách |
| Chapter2.tex | 132–133, 146 | Chu trình hoạt động và Hình 2.2: "thu ảnh + đo khoảng cách" |
| Chapter2.tex | 179–189 | **Cả mục 2.3.3 "Đo khoảng cách"** (nguyên lý, công dụng, ngưỡng ngồi gần) |
| Chapter2.tex | 249, 250, 265 | Chức năng web: khoảng cách trung bình, hiển thị khoảng cách, ngưỡng khoảng cách tối thiểu |
| Chapter3.tex | 38 | Bảng thiết bị, dòng 7: HC-SR04 |
| Chapter3.tex | 50 | Bảng thiết bị, dòng 13: điện trở 1kΩ + 2kΩ cho cầu phân áp chân Echo |
| Chapter3.tex | 71 | Gợi ý bản vẽ bên ngoài: "(6) cảm biến siêu âm HC-SR04 ở mặt trước" |
| Chapter3.tex | 106, 118 | Hình 3.3 (sơ đồ khối): khối HC-SR04 và đường Trig/Echo |
| Chapter3.tex | 141, 143 | Bảng nối chân: Trig → GPIO 13, Echo → GPIO 12 (qua cầu phân áp) |
| Chapter3.tex | 152 | Lưu ý kỹ thuật: tính "2 chân siêu âm" trong tổng 8 chân |
| Chapter4.tex | 37 | Phân công, đầu mục 2 "Luồng Thiết bị → Web: khoảng cách" (SV1, **4%**) |
| Chapter4.tex | 61 | Đầu mục 13 "Logic cảnh báo": kết hợp AI + khoảng cách |
| Chapter5.tex | 60–61 | Kế hoạch đầu mục 2: đọc HC-SR04, cầu phân áp, hiệu chỉnh |
| Chapter5.tex | 91, 122 | Logic cảnh báo; rủi ro "AI sai khi thiếu sáng → kết hợp khoảng cách" |
| ref.bib | – | Mục `hcsr04` (datasheet), được trích ở mục 2.3.3 |

**Lưu ý khi chốt:**
- **Nếu bỏ hẳn input này:** đầu mục 2 ở Phần 4 mất 4%, cần chia lại tỷ lệ cho SV1. Đồng thời phải đảm bảo luồng *Thiết bị → Web* vẫn còn input (hiện camera đã là input chính). Bỏ đi thì ESP32-CAM được trả lại 2 chân GPIO, đỡ được bài toán thiếu chân.
- **Nếu đổi sang cảm biến khác** (ví dụ VL53L0X đo bằng laser, giao tiếp I2C): cần cập nhật tên, giá, link mua, nguyên lý trong mục 2.3.3, bảng nối chân và sơ đồ khối. Cảm biến I2C chạy 3,3V thì không cần cầu phân áp (bỏ điện trở 1kΩ/2kΩ).
- **Nếu giữ HC-SR04:** chỉ cần điền giá và link (mục 3 bên dưới) cùng ngưỡng ngồi gần (mục 4).

---

## 3. Phần 1 – Giới thiệu (`Chapter1.tex`)

| Dòng | Chỗ trống | Gợi ý |
|---|---|---|
| 26, 28, 30 | `[?]` Vai trò trong bảng thành viên (Phát, Huy, Nhất) | SV1/SV2/SV3, đánh dấu nhóm trưởng |
| 35 | Ghi chú vai trò SV1/2/3 và nhóm trưởng | Điền xong cột vai trò thì xóa dòng này |
| 53 | *(Không bắt buộc)* Số liệu về thời gian ngồi máy tính của sinh viên VN | Phải có trích dẫn nguồn; không có thì xóa dòng |

---

## 4. Phần 2 – Chức năng (`Chapter2.tex`)

| Dòng | Chỗ trống | Gợi ý |
|---|---|---|
| 43 | Giao thức thiết bị ↔ máy chủ | HTTP / WebSocket / MQTT |
| 132 | Số khung hình/giây camera gửi lên | Ví dụ 2–5 fps |
| 167 | Tên mô hình AI và có tự huấn luyện không | YOLOv8-pose / MediaPipe Pose / MobileNet |
| 175 | Thời gian tư thế sai liên tục trước khi kết luận | Ví dụ 10 giây |
| 176 | Góc nghiêng cổ tối đa | Số độ |
| 176 | Thời gian ngồi liên tục tối đa | Ví dụ 45 phút |
| 185 | Ngưỡng ngồi quá gần màn hình ⚠️ *(phụ thuộc input khoảng cách)* | Ví dụ 50 cm |
| 208 | Số giây LED đỏ sáng trước khi còi kêu | Bảng 2.2 |
| 217 | Chốt LED RGB hay 3 LED đơn | Trùng với Chapter3 dòng 62 |
| 229 | *(Tùy chọn)* Có làm tự động xoay camera bám theo người không | Không làm thì xóa dòng |
| 269 | *(Tùy chọn)* Ảnh chụp màn hình giao diện website | Không chèn thì xóa dòng |

---

## 5. Phần 3 – Phần cứng và bản vẽ (`Chapter3.tex`)

**Bảng 3.1 – danh sách thiết bị** (cột Đơn giá và Nguồn/link):

| Dòng | Thiết bị | Còn thiếu |
|---|---|---|
| 38 | Cảm biến HC-SR04 ⚠️ *(phụ thuộc input khoảng cách)* | Giá, link |
| 40 | LED đơn 5 mm ×3 | Giá, link *(phụ thuộc chốt LED)* |
| 42 | Buzzer | Giá, link |
| 44 | Arduino UNO | Giá, link |
| 46 | Breadboard nhỏ | Giá, link |
| 48 | Dây jumper | Giá, link |
| 50 | Điện trở (150Ω, 1kΩ, 2kΩ) | Số lượng, đã có bao nhiêu, giá, thành tiền, link |
| 54 | Tổng giá trị toàn bộ linh kiện | Tính sau khi đủ giá |
| 59 | Dòng chú thích `[?]` | Xóa khi đã điền hết bảng |

> Link nên thêm vào `ref.bib` dạng `@online{...}`, sau đó dùng `\cite{...}` trong cột Nguồn, giống các dòng 1–6.

**Bản vẽ và phần còn lại:**

| Dòng | Chỗ trống | Gợi ý |
|---|---|---|
| 62 | Chốt LED RGB hay 3 LED đơn | Trùng với Chapter2 dòng 217 |
| 70 | **Bản vẽ hình dáng bên ngoài** (bắt buộc, tự vẽ) | Chú thích 9 bộ phận như gợi ý trong khung; dùng `\includegraphics` thay cho `\fbox` |
| 77 | Mô tả hình dáng: chất liệu vỏ, kích thước, vị trí đặt | |
| 84 | **Bản vẽ cấu trúc bên trong** (bắt buộc, tự vẽ) | Mặt cắt hộp, vị trí linh kiện, đường dây |
| 145 | Buzzer có cần transistor đệm không | Phụ thuộc loại buzzer (chủ động/thụ động) |
| 147 | Chân GPIO cho LED | Phụ thuộc phương án xử lý thiếu chân |
| 152 | Phương án xử lý thiếu chân GPIO | WS2812 (1 chân) / Arduino UNO mở rộng qua UART / bớt LED / bỏ HC-SR04 |

---

## 6. Phần 4 – Phân công (`Chapter4.tex`)

| Dòng | Chỗ trống |
|---|---|
| 13, 14, 15 | Họ tên người làm SV1, SV2, SV3 |
| 87, 89, 91 | Họ tên trong bảng tổng hợp tỷ lệ |

> Tỷ lệ 33/33/34% là mức đề xuất, nhóm xem lại. Nếu bỏ input khoảng cách thì phải chia lại 4% của đầu mục 2.

---

## 7. Phần 5 – Kế hoạch (`Chapter5.tex`)

| Dòng | Chỗ trống |
|---|---|
| 11 | Ngày nộp / vấn đáp cuối kỳ |
| 24, 26, 28, 30, 32 | Ngày cụ thể cho giai đoạn 1 → 5 (tính từ tuần sau 05/11/2026) |
| 79 | Cách xác thực thiết bị khi gửi dữ liệu (ví dụ API key / token riêng cho mỗi thiết bị) |

---

## 8. Ngoài file `.tex` (yêu cầu chung của checklist)

- [ ] Trang bìa, mục lục, tài liệu tham khảo – đã có sẵn trong template.
- [ ] Build PDF trên máy, kiểm tra font tiếng Việt và danh mục tài liệu tham khảo (biber) hiển thị đúng.
- [ ] Slide `.pptx` – làm sau.
- [ ] Cả nhóm có mặt đúng giờ vấn đáp.
