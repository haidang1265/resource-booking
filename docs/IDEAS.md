# Ý tưởng và lý do chọn đề tài

Ngày ghi: 06/12/2026. Công việc 1 trong hướng dẫn: hình thành ý tưởng.

> Các ý tưởng dưới đây được đề xuất và so sánh có sự hỗ trợ của Claude (công cụ AI). Quyết định chọn đề tài là của chủ dự án.

## 1. Tiêu chí chọn

Rút từ hướng dẫn báo cáo cuối kỳ:

| Mã | Tiêu chí | Vì sao |
|---|---|---|
| C1 | Làm xong được trong 4 tuần, một người | Hướng dẫn yêu cầu chọn bài toán phù hợp khả năng và thời gian |
| C2 | Có luồng cốt lõi chạy trọn từ giao diện đến dữ liệu | Căn cứ chấm: luồng hoạt động trọn vẹn |
| C3 | Có phân quyền và quy tắc nghiệp vụ để viết ca kiểm thử | Yêu cầu nêu quyền truy cập, kiểm thử chức năng, dữ liệu, quyền |
| C4 | Có ít nhất một điểm tích hợp | Căn cứ chấm: tích hợp tốt |
| C5 | Ít phụ thuộc phần cứng hoặc dịch vụ ngoài khó kiểm soát | Giảm rủi ro khi demo |
| C6 | Chạy được trên máy cá nhân cấu hình thấp (i5-8500, RAM 4GB) | Ràng buộc thực tế của chủ dự án |

## 2. Các ý tưởng đã xem xét

| # | Đề tài | C1 | C2 | C3 | C4 | C5 | C6 | Nhận xét |
|---|---|---|---|---|---|---|---|---|
| 1 | Quản lý hợp đồng và nhắc hạn nghĩa vụ | Cao | Có | Có | Email, import Excel | Tốt | Tốt | Khả thi; nhiều nghiệp vụ về ngày tháng |
| 2 | **Đặt lịch tài nguyên chung** | Cao | Có | Rất nhiều | Email, file lịch .ics | Tốt | Tốt | **Được chọn** |
| 3 | Nhật ký chạy bộ và phân tích tải tập luyện | Cao | Có | Ít | Parse file hoạt động, bản đồ | Trung bình | Tốt | Phụ thuộc nhiều định dạng file |
| 4 | Hỏi đáp tài liệu nội bộ (RAG) | Trung bình | Có | Ít | Dịch vụ AI | Kém | Kém | Chất lượng khó kiểm chứng, phụ thuộc API và chi phí |
| 5 | Quản lý công việc nhóm nhỏ (Kanban) | Cao | Có | Trung bình | Webhook | Tốt | Tốt | Rất phổ biến, khó tạo khác biệt |
| 6 | Theo dõi chi tiêu và ngân sách | Cao | Có | Ít | Import CSV | Tốt | Tốt | Ít điểm nhấn kỹ thuật |

## 3. Quyết định

**Chọn đề tài 2: Hệ thống đặt lịch tài nguyên chung.**

Lý do:

1. Có bài toán kỹ thuật thật và kiểm chứng được: không để hai lượt đặt trùng nhau, kể cả khi đặt đồng thời. Có thể viết test tự động cho việc này.
2. Nhiều quy tắc nghiệp vụ rõ ràng (giờ mở cửa, thời lượng tối đa, hạn mức, hạn hủy, trạng thái duyệt) nên dễ viết ca kiểm thử và tiêu chí chấp nhận.
3. Có phân quyền ba vai trò, đáp ứng yêu cầu kiểm tra quyền.
4. Ít phụ thuộc dịch vụ ngoài: email dùng máy chủ giả khi phát triển, nên demo ổn định.
5. Chạy nhẹ trên máy RAM 4GB nếu chọn stack phù hợp (xem `ARCHITECTURE.md`, ADR-01).

Nhược điểm đã nhận diện: đề tài phổ biến. Cách bù: làm chắc phần xử lý đồng thời có test tự động, và giữ hồ sơ quản lý dự án thật, có ngày.

## 4. Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 06/12/2026 | Tạo tài liệu, chọn đề tài 2 |
