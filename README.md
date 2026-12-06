# Hệ thống đặt lịch tài nguyên chung

Dự án cá nhân cuối kỳ — CSE3045 Học theo dự án Khoa học và Kỹ thuật, Trường Đại học Việt Nhật.

> **Trạng thái:** đang phát triển, tuần 1 (khởi động và thiết kế). Bắt đầu ngày 06/12/2026.
> Mục "Chức năng" dưới đây là **mục tiêu**, chưa phải kết quả đã kiểm chứng. Kết quả thực tế ghi ở `docs/PLAN.md` và `docs/TEST-REPORT.md`.

## Bài toán

Một đơn vị nhỏ (khoảng 30–100 người) có phòng họp và thiết bị dùng chung. Hiện việc đặt chỗ làm qua tin nhắn hoặc bảng tính nên hay trùng lịch, không rõ ai duyệt, khó biết tài nguyên nào đang rảnh.

Hệ thống cho phép xem lịch trống, đặt, duyệt và hủy trên web, và **đảm bảo không có hai lượt đặt trùng nhau cho cùng một tài nguyên**, kể cả khi hai người đặt cùng lúc.

Bối cảnh là mô phỏng, dùng dữ liệu giả; không có khách hàng thật.

## Chức năng (mục tiêu)

- Đăng nhập, ba vai trò: nhân viên, người duyệt, quản trị.
- Quản lý danh mục tài nguyên và giờ mở cửa.
- Xem lịch tuần theo tài nguyên.
- Đặt, duyệt hoặc từ chối, hủy lượt đặt; chống trùng lịch ở tầng cơ sở dữ liệu.
- Thông báo email, nhật ký thao tác.
- Nếu còn thời gian: đặt lặp hàng tuần, xuất lịch `.ics`, báo cáo sử dụng.

Phạm vi đầy đủ: `docs/PROJECT.md`.

## Công nghệ

Python, Django, PostgreSQL, giao diện render ở máy chủ (template Django). Lý do chọn và các quyết định thiết kế: `docs/ARCHITECTURE.md`.

## Cách cài và chạy

Phần này sẽ được hoàn thiện khi có bản chạy đầu tiên (xem `docs/PLAN.md`). Hiện tại repo mới có hồ sơ và khung dự án.

## Cấu trúc repo

```
README.md          Tổng quan, cách chạy
config/            Cấu hình Django (đọc từ biến môi trường, xem .env.example)
accounts/          Người dùng và vai trò
resources/         Tài nguyên và giờ mở cửa (khung, chưa có mã)
bookings/          Lượt đặt và quy tắc nghiệp vụ (khung, chưa có mã)
docs/              Hồ sơ dự án (ý tưởng, yêu cầu, kế hoạch, rủi ro, kiến trúc, kiểm thử, bàn giao)
```

## Phần tự làm, nguồn và công cụ hỗ trợ

Phần này cần được cập nhật trung thực trong suốt dự án.

- **Công cụ AI:** Claude (Anthropic) được dùng để hỗ trợ phân tích, soạn hồ sơ và dựng khung mã. Các commit có sự hỗ trợ của Claude đều có dòng `Co-Authored-By` ở cuối thông điệp commit.
- **Phần tự thực hiện, thư viện, template:** sẽ liệt kê ở `docs/RELEASE.md` khi bàn giao.
