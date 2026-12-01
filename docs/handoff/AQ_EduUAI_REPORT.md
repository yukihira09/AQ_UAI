# AQ EduUAI — Báo cáo giai đoạn đầu và hướng tái sử dụng khung

| | |
|---|---|
| **Căn cứ** | Biên bản 01/BB-TVQLSP ngày 17/11/2026, mục IV.6 |
| **Người nộp** | Phạm Lê Huy — Thực tập sinh, Phòng Phát triển sản phẩm |
| **Kính gửi** | Chị Nguyễn Thị Kim Tuyến — Trưởng phòng Phát triển sản phẩm / Tech lead |
| **Tài liệu kèm theo** | [Checklist nghiệm thu](AC_CHECKLIST.md) |
| **Ngày** | 01/12/2026 |

## 1. Tóm tắt

Ba menu thuộc nhóm Quản lý AI & Chi phí đã được xây dựng trên prototype do PO cung cấp và vận hành được trên môi trường chạy thử. Từng chức năng đã được thao tác thử theo kịch bản bám sát FRD, đồng thời dự án có bộ kiểm thử tự động đi kèm. Trong quá trình kiểm chứng chưa ghi nhận lỗi nào ảnh hưởng đến yêu cầu của FRD.

Việc nghiệm thu thuộc thẩm quyền của Dev nên chưa có hạng mục nào được tự đánh dấu là đạt. Hai điểm chưa đạt trọn vẹn, gồm đo mức tiêu thụ AI thực tế và thử với nhà cung cấp AI thật, được nêu tại mục 4.

| Menu | FRD | Chức năng chính |
|---|---|---|
| Cấu hình Nhà cung cấp & Mô hình AI | MDL-001 | Khai báo nhà cung cấp và mô hình, lưu bí mật kết nối an toàn, kiểm tra kết nối thật, chọn mô hình chính/dự phòng |
| Hạn mức AI theo Nhóm tài khoản | QTA-001 | Đặt tổng hạn mức tháng, hạn mức theo nhóm và theo mô hình, tạm ngưng cá nhân, tự làm mới đầu tháng |
| Cấp / Thu hồi Hạn mức | CRT-001 | Cấp bổ sung và thu hồi có số quyết định, sổ cái không sửa được, xem số dư cá nhân |

## 2. Nền tảng kỹ thuật hiện tại

Các công nghệ cốt lõi được nêu để Tech lead đánh giá mức tương thích với framework sản phẩm:

| Lớp | Công nghệ |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 |
| Cơ sở dữ liệu | PostgreSQL 18, quản lý thay đổi cấu trúc bằng Alembic |
| API | REST, có đánh phiên bản (`/api/v1`) |
| Giao diện quản trị | JavaScript thuần, không dùng framework giao diện |
| Chạy thử | Docker Compose |

Điểm đáng lưu ý cho việc tích hợp: phần xử lý nghiệp vụ và giao diện giao tiếp hoàn toàn qua API. Nếu framework sản phẩm dùng công nghệ giao diện khác, có thể làm lại giao diện mà không ảnh hưởng đến phần nghiệp vụ.

## 3. Cách thức kiểm chứng

- **Chạy thử trên giao diện:** thao tác thủ công 26 tình huống (MDL 9, QTA 8, CRT 9) trên bản chạy thử và đối chiếu với từng yêu cầu trong FRD. Một số tình huống được thực hiện đúng thời điểm chuyển tháng thật (30/11 sang 01/12/2026) để quan sát việc hạn mức tự làm mới.
- **Kiểm thử tự động:** bộ kiểm thử đi kèm dự án, tập trung vào những điểm khó quan sát trực tiếp như thao tác đồng thời, phân quyền và bảo mật bí mật kết nối. Toàn bộ đạt yêu cầu, trừ một bài kiểm thử với nhà cung cấp AI thật được chủ động bỏ qua (xem mục 4).
- **Nhà cung cấp AI:** do chưa thử với nhà cung cấp thật có tính phí, luồng kết nối được kiểm tra qua một dịch vụ AI giả lập chạy trên HTTPS.

## 4. Các điểm chưa đạt trọn vẹn

1. **Chưa đo được mức tiêu thụ AI thực tế.** Hiện chưa có luồng nào gọi AI để trừ hạn mức, nên số liệu "đã sử dụng" chưa có và giao diện ghi rõ "chưa tích hợp". Do đó FR-QTA-031 và một phần FR-CRT-021 chưa đạt trọn vẹn.
2. **Chưa có quy đổi token/credit.** FRD không quy định nên không tự đặt ra; hệ thống chỉ sử dụng "đơn vị hạn mức".
3. **Chưa thử với nhà cung cấp AI thật.** Việc này cần tài khoản nhà cung cấp và chi phí thực tế.
4. **Một số yêu cầu mức "Should" chưa thực hiện:** FR-CRT-031, xuất dữ liệu ra file, và chức năng người dùng tự xem số dư của mình.
5. **Làm mới hạn mức đầu tháng** cần máy chủ có lịch chạy định kỳ. Hướng dẫn thiết lập đã được viết nhưng chưa triển khai.
6. **Tiêu chí thẩm định nhà cung cấp** (FR-MDL-031) do bên ngoài ban hành; hệ thống chỉ ghi nhận kết quả.

## 5. Hướng tái sử dụng khung cho các dự án đang vận hành

Theo biên bản, việc tích hợp là bước sau và nằm ngoài phạm vi giai đoạn này. Nội dung dưới đây là đề xuất, chưa được triển khai.

### 5.1 Các thành phần có thể mang sang dự án khác

- **Bước kiểm tra quyền truy cập:** với một người dùng, một mô hình và một tháng, hệ thống trả lời "được" hoặc "không được" kèm lý do, và mặc định từ chối nếu thiếu thông tin. Đây là thành phần giá trị nhất, vì mỗi dự án chỉ cần gọi một bước kiểm tra thay vì tự dựng cổng kiểm soát riêng.
- **Cấu trúc 3 lớp:** Nhà cung cấp và mô hình → Hạn mức nhóm theo tháng → Sổ cái điều chỉnh chỉ ghi thêm. Hạn mức thực tế của một người bằng tổng hạn mức các nhóm cộng dồn, cộng với phần đã cấp hoặc thu hồi thêm.
- **Các quy tắc nghiệp vụ:** chu kỳ duy nhất là tháng; tổng cấp không vượt trần toàn trường; sổ cái không sửa hay xóa; bí mật kết nối chỉ lưu dạng mã hóa; kiểm tra kết nối không tiêu hao hạn mức.

### 5.2 Các bước tích hợp đề xuất

| Bước | Công việc | Điều kiện cần có trước |
|---|---|---|
| 1 | Mở bước kiểm tra quyền truy cập thành API để các dự án khác gọi (hiện mới dùng nội bộ) | Không |
| 2 | Dựng cổng AI dùng chung: dự án hỏi quyền rồi mới gọi AI qua cổng | Bước 1 |
| 3 | Ánh xạ tài khoản của dự án vào tài khoản và nhóm của EduUAI | Tech lead chốt cách đăng nhập và đồng bộ danh bạ |
| 4 | Ghi nhận mức tiêu thụ thực tế vào hạn mức | Thống nhất đơn vị đo và cách quy đổi |
| 5 | Nhúng 3 menu vào giao diện chung của framework | Phụ thuộc framework giao diện của sản phẩm |

### 5.3 Hai phương án đóng gói

| Phương án | Phù hợp khi | Ưu điểm và hạn chế |
|---|---|---|
| **A. Dịch vụ riêng** (đề xuất cho giai đoạn đầu) | Framework khác công nghệ, hoặc muốn hạn chế sửa dự án hiện có | Ít ảnh hưởng dự án đang vận hành, triển khai nhanh; cần bổ sung xác thực giữa các dịch vụ |
| **B. Module nhúng** | Framework cũng dùng Python và SQLAlchemy | Gọn, nằm chung một khối; nếu khác công nghệ thì chỉ giữ lại khái niệm và bộ kiểm thử làm đặc tả rồi viết lại |

