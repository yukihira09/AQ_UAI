# AQ EduUAI — Checklist nghiệm thu theo FRD

| | |
|---|---|
| **Căn cứ** | Biên bản 01/BB-TVQLSP ngày 17/11/2026, mục IV.6 |
| **Người nộp** | Phạm Lê Huy — Thực tập sinh, Phòng Phát triển sản phẩm |
| **Người nghiệm thu** | Dev / Tech lead |
| **Báo cáo kèm theo** | [AQ_EduUAI_REPORT.md](AQ_EduUAI_REPORT.md) |

## Hướng dẫn đọc

Tài liệu liệt kê **đúng tên từng yêu cầu (FR) trong 03 FRD** (`docs/frd/`) kèm cách thức đã kiểm chứng. Các ô ☐ dành cho Dev đánh dấu khi nghiệm thu. Người nộp chưa tự đánh dấu ô nào vì việc nghiệm thu thuộc thẩm quyền của Dev.

Có hai hình thức kiểm chứng:
- **Chạy thử:** thao tác thủ công từng bước theo kịch bản trên bản chạy thử và đối chiếu kết quả với tiêu chí chấp nhận trong FRD.
- **Tự động:** bộ kiểm thử tự động của dự án, chủ yếu cho những điểm khó quan sát trực tiếp (thao tác đồng thời, phân quyền, bảo mật, dữ liệu chỉ ghi thêm).

Cột **Lưu ý** ghi những điểm Dev cần biết khi đánh giá. Ô trống nghĩa là không có lưu ý.

---

## 1. Cấu hình Nhà cung cấp & Mô hình AI (MDL-001)

| ☐ | Yêu cầu | Tên trong FRD | Cách kiểm chứng | Lưu ý |
|---|---|---|---|---|
| ☐ | FR-MDL-001 | Chỉ người có quyền quản trị AI mới vào được | Chạy thử + tự động | |
| ☐ | FR-MDL-010 | Khai báo nhà cung cấp | Chạy thử + tự động | Bí mật kết nối được lưu mã hóa, không bao giờ hiển thị lại |
| ☐ | FR-MDL-011 | Khai báo mô hình thuộc nhà cung cấp | Chạy thử + tự động | |
| ☐ | FR-MDL-012 | Ngừng dùng mô hình đang được gắn vai trò | Chạy thử + tự động | |
| ☐ | FR-MDL-020 | Thử kết nối mô hình | Chạy thử + tự động | Thử với dịch vụ AI giả lập chạy HTTPS, chưa thử với nhà cung cấp thật có tính phí. Đã kiểm chứng số dư hạn mức không đổi sau lần thử |
| ☐ | FR-MDL-021 | Chọn mô hình chính và dự phòng | Chạy thử + tự động | |
| ☐ | FR-MDL-030 | Thỏa thuận bảo vệ dữ liệu với nhà cung cấp bên ngoài | Chạy thử + tự động | Đã kiểm chứng việc chặn khi thiếu thỏa thuận. Chưa có nhà cung cấp bên ngoài thật để thử kết nối thành công |
| ☐ | FR-MDL-031 | Phân loại rủi ro mô hình | Chạy thử + tự động | Hệ thống ghi nhận mức Cao / Trung bình / Thấp. Tiêu chí phân loại theo văn bản pháp luật do nhà trường áp dụng chưa được cung cấp |
| ☐ | FR-MDL-040 | Không cấu hình lời nhắc trợ lý tại đây | Chạy thử + tự động | |

## 2. Hạn mức AI theo Nhóm tài khoản (QTA-001)

| ☐ | Yêu cầu | Tên trong FRD | Cách kiểm chứng | Lưu ý |
|---|---|---|---|---|
| ☐ | FR-QTA-001 | Truy cập theo quyền | Chạy thử + tự động | |
| ☐ | FR-QTA-010 | Tổng hạn mức nhà trường theo tháng | Chạy thử + tự động | |
| ☐ | FR-QTA-011 | Không giảm tổng dưới phần đã phân bổ | Chạy thử + tự động | Phần đã phân bổ gồm cả phần cấp bổ sung / thu hồi của menu CRT |
| ☐ | FR-QTA-020 | Đồng bộ nhóm & người dùng từ hệ thống | Chạy thử + tự động | Hiện đồng bộ từ danh bạ của chính dự án, vì framework sản phẩm chưa sẵn sàng (xem báo cáo, mục 1) |
| ☐ | FR-QTA-021 | Cấu hình hạn mức theo từng mô hình của nhóm | Chạy thử + tự động | |
| ☐ | FR-QTA-022 | Nhóm AI chuyên biệt | Chạy thử + tự động | |
| ☐ | FR-QTA-030 | Quy tắc cộng dồn đa nhóm | Chạy thử + tự động | |
| ☐ | FR-QTA-031 | Tra cứu hạn mức thực hưởng cá nhân | Chạy thử + tự động | |
| ☐ | FR-QTA-032 | Làm mới đầu tháng | Chạy thử + tự động | Đã chạy thử cả thao tác giả lập lẫn lần chuyển tháng thật 30/11 → 01/12/2026. Lịch chạy 00:00 ngày 01 trên máy chủ thật đã có hướng dẫn nhưng chưa cài đặt |
| ☐ | FR-QTA-040 | Cắt / ngưng hạn mức cá nhân | Chạy thử + tự động | "Không gọi AI được" mới được kiểm chứng ở bước kiểm tra quyền truy cập, vì chưa có luồng gọi AI thật |
| ☐ | FR-QTA-041 | Khôi phục hạn mức | Chạy thử + tự động | |
| ☐ | FR-QTA-050 | Không chu kỳ ngoài tháng; không sửa giao dịch cũ | Chạy thử + tự động | |

## 3. Cấp / Thu hồi Hạn mức (CRT-001)

| ☐ | Yêu cầu | Tên trong FRD | Cách kiểm chứng | Lưu ý |
|---|---|---|---|---|
| ☐ | FR-CRT-001 | Truy cập theo quyền | Chạy thử + tự động | |
| ☐ | FR-CRT-002 | Không dùng mô hình "Nạp credit" | Chạy thử + tự động | |
| ☐ | FR-CRT-010 | Đối tượng cấp là một người cụ thể | Chạy thử + tự động | |
| ☐ | FR-CRT-011 | Căn cứ pháp lý bắt buộc | Chạy thử + tự động | Bắt buộc số tờ trình / quyết định. Người duyệt, nguồn quỹ, ngày quyết định là tùy chọn (FRD mục 6) |
| ☐ | FR-CRT-012 | Hiệu lực trong tháng hiện tại | Chạy thử + tự động | |
| ☐ | FR-CRT-013 | Không vượt phần được giao | Chạy thử + tự động | "Phần còn được cấp" được hiểu là phần còn lại của tổng hạn mức toàn trường. Chưa có hạn mức riêng cho từng đơn vị. **Cần Dev xác nhận cách hiểu** (báo cáo, mục 4.2). Đã kiểm thử tự động trường hợp nhiều người cấp cùng lúc |
| ☐ | FR-CRT-020 | Thu hồi gắn một người cụ thể | Chạy thử + tự động | |
| ☐ | FR-CRT-021 | Tự điền số dư còn lại; cho thu hồi một phần | Chạy thử + tự động | Mục "đã dùng" chưa có số liệu vì chưa đo tiêu thụ thực tế, nên số dư tối đa có thể thu hồi chưa trừ phần đã dùng |
| ☐ | FR-CRT-022 | Căn cứ khi thu hồi | Chạy thử + tự động | |
| ☐ | FR-CRT-030 | Giao dịch chỉ ghi thêm | Chạy thử + tự động | Việc không sửa / xóa được còn được bảo đảm ở tầng cơ sở dữ liệu |
| ☐ | FR-CRT-040 | Không fintech / không chu kỳ ngoài tháng | Chạy thử + tự động | |
| — | FR-CRT-031 *(Should)* | Thu hồi khi nghỉ việc / thôi học | — | **Should chưa đạt** (FRD cho phép ghi nhận như vậy). Khi tài khoản bị khóa, hạn mức của người đó tự động hết hiệu lực và không còn tính vào phần đã phân bổ, nhưng hệ thống chưa ghi dòng "Thu hồi" trên sổ cái |

Các hạng mục **Should** khác trong FRD CRT mục 6 cũng chưa thực hiện: xuất sổ cái Excel / PDF, người dùng tự xem số dư của mình.

---

## 4. Hạng mục giao nộp theo biên bản

- ☐ Checklist nghiệm thu (tài liệu này)
- ☐ Báo cáo ngắn kèm hướng tái sử dụng: [AQ_EduUAI_REPORT.md](AQ_EduUAI_REPORT.md)
- ☐ Demo nội bộ cho Dev — **chưa thực hiện**; lịch demo sẽ được sắp xếp theo đề nghị của Dev
