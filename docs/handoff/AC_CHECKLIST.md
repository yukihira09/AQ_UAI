# AQ EduUAI — Checklist nghiệm thu theo FRD

| | |
|---|---|
| **Căn cứ** | Biên bản 01/BB-TVQLSP ngày 17/11/2026, mục IV.6 |
| **Người nộp** | Phạm Lê Huy — Thực tập sinh, Phòng Phát triển sản phẩm |
| **Người nghiệm thu** | Dev / Tech lead |

## Hướng dẫn đọc

Tài liệu liệt kê từng yêu cầu (FR) trong 03 FRD kèm cách thức đã kiểm chứng. Các ô ☐ dành cho Dev đánh dấu khi nghiệm thu; người nộp chưa tự đánh dấu ô nào vì việc nghiệm thu thuộc thẩm quyền của Dev.

Có hai hình thức kiểm chứng:
- **Chạy thử:** thao tác thủ công từng bước theo kịch bản trên bản chạy thử và đối chiếu kết quả với FRD.
- **Tự động:** bộ kiểm thử tự động của dự án bao phủ yêu cầu, chủ yếu ở các điểm khó quan sát trực tiếp (thao tác đồng thời, phân quyền, bảo mật).

---

## 1. Cấu hình Nhà cung cấp & Mô hình AI (MDL-001)

| ☐ | Yêu cầu | Nội dung | Cách kiểm chứng |
|---|---|---|---|
| ☐ | FR-MDL-001 | Thêm, sửa, bật/tắt nhà cung cấp | Chạy thử + tự động |
| ☐ | FR-MDL-010 | Quản lý mô hình AI | Chạy thử + tự động |
| ☐ | FR-MDL-011 | Bí mật kết nối được lưu an toàn, không hiển thị lại dạng rõ | Chạy thử + tự động |
| ☐ | FR-MDL-012 | Chọn mô hình chính / dự phòng | Chạy thử + tự động |
| ☐ | FR-MDL-020 | Kiểm tra kết nối thật, không tiêu hao hạn mức | Chạy thử + tự động, với dịch vụ AI giả lập (xem báo cáo) |
| ☐ | FR-MDL-021 | Kết quả kiểm tra chuyển sang "đã cũ" khi cấu hình thay đổi | Chạy thử + tự động |
| ☐ | FR-MDL-030 | Lịch sử thay đổi cấu hình | Chạy thử + tự động |
| ☐ | FR-MDL-031 | Ghi nhận thỏa thuận với nhà cung cấp | Tự động. Tiêu chí thẩm định chính thức do bên ngoài ban hành, hệ thống chỉ ghi nhận |
| ☐ | FR-MDL-040 | Phân quyền thao tác | Tự động |

## 2. Hạn mức AI theo Nhóm tài khoản (QTA-001)

| ☐ | Yêu cầu | Nội dung | Cách kiểm chứng |
|---|---|---|---|
| ☐ | FR-QTA-001 | Nhóm áp dụng hạn mức (nhóm đồng bộ từ hệ thống và nhóm chuyên biệt) | Chạy thử + tự động |
| ☐ | FR-QTA-010 | Quản lý thành viên nhóm | Chạy thử + tự động |
| ☐ | FR-QTA-011 | Bật/tắt nhóm | Chạy thử + tự động |
| ☐ | FR-QTA-020 | Đặt hạn mức theo từng mô hình | Chạy thử + tự động |
| ☐ | FR-QTA-021 | Quyền lợi từ nhiều nhóm được cộng dồn | Chạy thử + tự động |
| ☐ | FR-QTA-022 | Hạn mức hiệu lực của từng cá nhân | Chạy thử + tự động |
| ☐ | FR-QTA-030 | Tổng hạn mức toàn trường theo tháng; hiển thị phần chưa phân bổ / vượt trần | Chạy thử + tự động |
| ☐ | FR-QTA-031 | Đo mức tiêu thụ thực tế | **Chưa đạt trọn vẹn:** chưa có luồng gọi AI thật, giao diện hiển thị "chưa tích hợp" |
| ☐ | FR-QTA-032 | Tự làm mới hạn mức đầu tháng | Chạy thử (bản chạy thử tự chuyển sang tháng 12/2026 đúng ngày 01/12) + tự động |
| ☐ | FR-QTA-040 | Tạm ngưng / khôi phục hạn mức cá nhân | Chạy thử + tự động |
| ☐ | FR-QTA-041 | Thiếu thông tin thì mặc định từ chối truy cập | Tự động |
| ☐ | FR-QTA-050 | Nhật ký và lịch sử thay đổi | Chạy thử + tự động |

## 3. Cấp / Thu hồi Hạn mức (CRT-001)

| ☐ | Yêu cầu | Nội dung | Cách kiểm chứng |
|---|---|---|---|
| ☐ | FR-CRT-001 | Cấp và thu hồi hạn mức | Chạy thử + tự động |
| ☐ | FR-CRT-002 | Dùng "đơn vị hạn mức"; không có từ ngữ kiểu ví, nạp tiền, credit, token | Chạy thử + tự động |
| ☐ | FR-CRT-010 | Cấp bổ sung | Chạy thử + tự động |
| ☐ | FR-CRT-011 | Thu hồi | Chạy thử + tự động |
| ☐ | FR-CRT-012 | Bắt buộc có số quyết định | Chạy thử + tự động |
| ☐ | FR-CRT-013 | Nhiều người thao tác cùng lúc không gây vượt trần hoặc ghi trùng | Tự động |
| ☐ | FR-CRT-020 | Xem số dư cá nhân | Chạy thử + tự động |
| ☐ | FR-CRT-021 | Số hạn mức còn thu hồi được | **Chưa đạt trọn vẹn:** chưa trừ phần đã sử dụng do chưa đo được tiêu thụ thực tế |
| ☐ | FR-CRT-022 | Hiệu lực theo tháng | Chạy thử + tự động |
| ☐ | FR-CRT-030 | Sổ cái chỉ ghi thêm, không sửa/xóa | Chạy thử + tự động |
| ☐ | FR-CRT-040 | Chỉ dùng chu kỳ tháng; giao diện sử dụng được trên màn hình nhỏ | Chạy thử + tự động |
| — | FR-CRT-031 | Yêu cầu mức "Should" | Chưa thực hiện (hoãn) |

---

## 4. Hạng mục giao nộp theo biên bản

- ☐ Checklist nghiệm thu (tài liệu này)
- ☐ Báo cáo ngắn kèm hướng tái sử dụng: [AQ_EduUAI_REPORT.md](AQ_EduUAI_REPORT.md)
- ☐ Demo nội bộ cho Dev — **chưa thực hiện**; lịch demo sẽ được sắp xếp theo đề nghị của Dev
