# AQ EduUAI — Báo cáo giai đoạn đầu và hướng tái sử dụng khung

| | |
|---|---|
| **Căn cứ** | Biên bản 01/BB-TVQLSP ngày 17/11/2026, mục IV.6 |
| **Người nộp** | Phạm Lê Huy — Thực tập sinh, Phòng Phát triển sản phẩm |
| **Kính gửi** | Chị Nguyễn Thị Kim Tuyến — Trưởng phòng Phát triển sản phẩm / Tech lead |
| **Tài liệu kèm theo** | [Checklist nghiệm thu](AC_CHECKLIST.md) |
| **Ngày** | 01/12/2026 |

## 1. Tóm tắt

Ba menu thuộc nhóm Quản lý AI & Chi phí đã được xây dựng và vận hành được trên môi trường chạy thử. Từng chức năng đã được thao tác thử theo kịch bản bám sát FRD, đồng thời dự án có bộ kiểm thử tự động đi kèm. Trong quá trình kiểm chứng chưa ghi nhận lỗi nào ảnh hưởng đến yêu cầu của FRD.

**Khác biệt so với biên bản giao việc:** biên bản dự kiến xây dựng trên framework sản phẩm và giữ nguyên các phần Quản lý tài khoản & phân quyền, Cấu hình hệ thống, Danh mục đơn vị của framework. Trong thời gian thực hiện, framework chưa sẵn sàng để sử dụng. Vì vậy dự án tự xây phần nền tối thiểu (đăng nhập, tài khoản, đơn vị, nhóm tài khoản, vai trò và phân quyền, nhật ký thao tác) để ba menu chạy được độc lập. Phần nền này là **tạm thời** và dự kiến được thay bằng phần tương ứng của framework khi tích hợp (mục 5). Ba menu chỉ phụ thuộc vào phần nền qua một số điểm rõ ràng: người dùng, đơn vị, nhóm và quyền.

Việc nghiệm thu thuộc thẩm quyền của Dev nên chưa có hạng mục nào được tự đánh dấu là đạt. Các điểm chưa đạt trọn vẹn và các điểm diễn giải FRD cần Dev xác nhận được nêu tại mục 4.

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

Điểm đáng lưu ý cho việc tích hợp:
- Phần xử lý nghiệp vụ và giao diện giao tiếp hoàn toàn qua API. Nếu framework sản phẩm dùng công nghệ giao diện khác, có thể làm lại giao diện mà không ảnh hưởng đến phần nghiệp vụ.
- Cơ sở dữ liệu dùng một số tính năng riêng của PostgreSQL, ví dụ khóa giao dịch và phân quyền theo từng cột để bảo đảm sổ cái chỉ ghi thêm. Nếu framework dùng hệ quản trị cơ sở dữ liệu khác, nên giữ EduUAI với PostgreSQL riêng (phương án A, mục 5.3).

## 3. Cách thức kiểm chứng

- **Chạy thử trên giao diện:** thao tác thủ công 26 tình huống (MDL 9, QTA 8, CRT 9) trên bản chạy thử và đối chiếu với từng yêu cầu trong FRD. Một số tình huống được thực hiện đúng thời điểm chuyển tháng thật (30/11 sang 01/12/2026) để quan sát việc hạn mức tự làm mới.
- **Kiểm thử tự động:** bộ kiểm thử đi kèm dự án, tập trung vào những điểm khó quan sát trực tiếp như thao tác đồng thời, phân quyền và bảo mật bí mật kết nối. Toàn bộ đạt yêu cầu, trừ một bài kiểm thử với nhà cung cấp AI thật được chủ động bỏ qua (xem mục 4).
- **Nhà cung cấp AI:** do chưa thử với nhà cung cấp thật có tính phí, luồng kết nối được kiểm tra qua một dịch vụ AI giả lập chạy trên HTTPS.

## 4. Các điểm chưa đạt trọn vẹn và điểm cần Dev xác nhận

### 4.1 Các điểm chưa đạt trọn vẹn

1. **Chưa đo được mức tiêu thụ AI thực tế.** Hiện chưa có luồng nào gọi AI để trừ hạn mức, nên số liệu "đã dùng" chưa có và giao diện ghi rõ "chưa tích hợp". Điều này ảnh hưởng tới hai yêu cầu:
   - FR-CRT-021: số dư tối đa có thể thu hồi chưa trừ phần đã dùng.
   - FR-QTA-040: việc "không gọi AI được khi bị cắt" mới được kiểm chứng ở bước kiểm tra quyền truy cập.
2. **Chưa có quy đổi token/credit.** FRD không quy định nên không tự đặt ra; hệ thống chỉ sử dụng "đơn vị hạn mức".
3. **Chưa thử với nhà cung cấp AI thật.** Việc này cần tài khoản nhà cung cấp và chi phí thực tế.
4. **Một số yêu cầu mức "Should" chưa thực hiện:** FR-CRT-031, xuất dữ liệu ra file, và chức năng người dùng tự xem số dư của mình.
5. **Làm mới hạn mức đầu tháng** cần máy chủ có lịch chạy định kỳ. Hướng dẫn thiết lập đã được viết nhưng chưa triển khai.
6. **Tiêu chí phân loại rủi ro mô hình** (FR-MDL-031) theo văn bản pháp luật do nhà trường áp dụng chưa được cung cấp; hệ thống chỉ ghi nhận mức rủi ro.

### 4.2 Các điểm diễn giải FRD cần Dev xác nhận

FRD để ngỏ một số chi tiết. Dự án đã chọn cách hiểu dưới đây và ghi rõ để Dev xác nhận hoặc điều chỉnh:

| Yêu cầu | Cách hiểu đã áp dụng | Phương án khác |
|---|---|---|
| FR-CRT-013 "phần còn được phân bổ / còn của sổ người cấp" | Mọi người cấp, kể cả trưởng đơn vị, dùng chung **phần còn lại của tổng hạn mức toàn trường** (menu QTA). Trưởng đơn vị chỉ cấp được cho người trong đơn vị mình | Giao hạn mức riêng cho từng đơn vị (cần bổ sung quy tắc chia hạn mức theo đơn vị) |
| FR-CRT-021 "mặc định bằng toàn bộ số dư còn lại" | Số dư gồm cả hạn mức cơ sở theo nhóm, nên thu hồi có thể giảm xuống dưới mức nhóm của người đó trong tháng | Chỉ cho thu hồi phần đã cấp bổ sung |
| Đơn vị tính (FR-CRT-002) | Một đơn vị chung là "đơn vị hạn mức", tính riêng theo từng người × từng mô hình; không quy đổi sang token / tiền | Quy đổi theo quy định do nhà trường ban hành |
| Mốc "tháng" (FR-CRT-012, FR-QTA-032) | Tháng dương lịch theo giờ Việt Nam; làm mới lúc 00:00 ngày 01 | — |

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
| 3 | Thay phần nền tạm thời (đăng nhập, tài khoản, đơn vị, nhóm, phân quyền) bằng của framework: dùng đăng nhập chung và đồng bộ người dùng, đơn vị, nhóm từ framework sang EduUAI | Tech lead chốt cách đăng nhập và nguồn danh bạ chuẩn |
| 4 | Ghi nhận mức tiêu thụ thực tế vào hạn mức | Thống nhất đơn vị đo và cách quy đổi |
| 5 | Nhúng 3 menu vào giao diện chung của framework | Phụ thuộc framework giao diện của sản phẩm |

### 5.3 Hai phương án đóng gói

| Phương án | Phù hợp khi | Ưu điểm và hạn chế |
|---|---|---|
| **A. Dịch vụ riêng** (đề xuất cho giai đoạn đầu) | Framework khác công nghệ, hoặc muốn hạn chế sửa dự án hiện có | Ít ảnh hưởng dự án đang vận hành, triển khai nhanh; cần bổ sung xác thực giữa các dịch vụ |
| **B. Module nhúng** | Framework cũng dùng Python và SQLAlchemy | Gọn, nằm chung một khối; nếu khác công nghệ thì chỉ giữ lại khái niệm và bộ kiểm thử làm đặc tả rồi viết lại |

