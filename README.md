# Hệ thống đặt lịch tài nguyên chung

Dự án cá nhân cuối kỳ — CSE3045 Học theo dự án Khoa học và Kỹ thuật, Trường Đại học Việt Nhật.

> **Trạng thái:** đang phát triển. Bắt đầu ngày 06/12/2026. Đã có: đăng nhập, ba vai trò, dữ liệu mẫu, quản lý tài nguyên qua trang quản trị, quy tắc đặt lịch và chống trùng lịch, giao diện danh sách tài nguyên, lịch tuần, đặt chỗ và "lượt đặt của tôi", duyệt, từ chối và hủy lượt đặt (có hàng chờ duyệt cho người duyệt). Chưa có: nhật ký thao tác, email.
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
- Nhật ký thao tác (quản trị xem ở mục Nhật ký); email cho người đặt khi lượt đặt được duyệt hoặc bị từ chối (cấu hình trong `.env`, mặc định in ra console).
- Đặt lặp hàng tuần: chọn 2 đến 5 buổi ở form đặt; tất cả hoặc không buổi nào, thông báo liệt kê từng buổi bị trùng hoặc không hợp lệ. Mỗi buổi tính vào hạn mức 5 lượt và được duyệt, hủy riêng.
- Xuất lịch `.ics`: nút "Tải lịch (.ics)" ở Lượt đặt của tôi, mở được bằng Google Calendar, Outlook, Apple Calendar (chưa thử bằng tay, xem `docs/TEST-REPORT.md`).
- Nếu còn thời gian: báo cáo sử dụng.

Phạm vi đầy đủ: `docs/PROJECT.md`.

## Công nghệ

Python, Django, PostgreSQL, giao diện render ở máy chủ (template Django). Lý do chọn và các quyết định thiết kế: `docs/ARCHITECTURE.md`.

## Cách cài và chạy

Yêu cầu: Python 3.10 trở lên và PostgreSQL 14 trở lên. Không cần Docker.

1. Tạo cơ sở dữ liệu trong PostgreSQL, ví dụ bằng psql: `CREATE DATABASE resource_booking;`
2. Tạo môi trường ảo và cài thư viện:
   ```
   python -m venv .venv
   .venv\Scripts\activate        # Windows PowerShell; Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Sao chép `.env.example` thành `.env`, điền `SECRET_KEY` và `DB_PASSWORD`. Khi phát triển để `DEBUG=true`.
4. Tạo bảng: `python manage.py migrate`. Nếu báo thiếu quyền tạo tiện ích `btree_gist`, chạy `CREATE EXTENSION btree_gist;` trong cơ sở dữ liệu đó bằng tài khoản `postgres`, rồi migrate lại.
5. Tạo người dùng mẫu: `python manage.py seed_users`. Gồm `admin`, `duyet1`, `nhanvien1`, `nhanvien2`. Khi `DEBUG=true` dùng mật khẩu mẫu ghi trong `accounts/management/commands/seed_users.py`; nếu không, truyền `--password`. Sau đó chạy `python manage.py seed_resources` để tạo 5 tài nguyên mẫu (mở cửa thứ Hai đến thứ Sáu, 08:00–18:00). Quản lý tài nguyên tại http://127.0.0.1:8000/admin/ bằng tài khoản `admin`.
6. Chạy: `python manage.py runserver`, mở http://127.0.0.1:8000/
7. Chạy kiểm thử: `python manage.py test` (tài khoản PostgreSQL cần quyền tạo cơ sở dữ liệu thử).

Đã kiểm chứng trên Linux với Python 3.13 và PostgreSQL 16 (đủ các bước). Trên Windows với PostgreSQL 19, chủ dự án đã chạy `python manage.py test` và 170 test đều đạt (07/12/2026); các bước còn lại chưa ghi nhận kết quả.

## Gửi email thật (tùy chọn)

Mặc định email chỉ được in ra cửa sổ đang chạy `runserver`. Để gửi ra hộp thư thật, ví dụ qua Gmail:

1. Bật xác minh 2 bước cho tài khoản Google, rồi tạo **mật khẩu ứng dụng** (App password) trong phần bảo mật của tài khoản. Đây là chuỗi 16 ký tự, khác mật khẩu đăng nhập; viết liền, không dấu cách.
2. Thêm vào tệp `.env` (mỗi giá trị một dòng, không viết chú thích cùng dòng; `.env` không được đưa vào Git):

   ```
   EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
   EMAIL_HOST=smtp.gmail.com
   EMAIL_PORT=587
   EMAIL_USE_TLS=true
   EMAIL_HOST_USER=dia-chi-cua-ban@gmail.com
   EMAIL_HOST_PASSWORD=mat-khau-ung-dung
   DEFAULT_FROM_EMAIL=dia-chi-cua-ban@gmail.com
   ```

3. Kiểm tra cấu hình: `python manage.py send_test_email dia-chi-nhan@gmail.com`. Lệnh in cấu hình đang dùng (không in mật khẩu) và nói rõ nếu sai tài khoản hoặc sai cổng.
4. Đăng nhập từng tài khoản, bấm tên ở góc phải trên cùng để mở trang **Hồ sơ**, nhập email thật rồi Lưu (người dùng mẫu dùng `@demo.local`, thư không tới được). Quản trị viên cũng sửa được trong `/admin/`. Rồi đặt và duyệt một lượt để xem email kết quả.

Tắt hoặc xóa các dòng trên là quay lại chế độ in ra console. Nếu gửi lỗi, việc duyệt vẫn thành công và lỗi được ghi ở cửa sổ `runserver`.

## Cấu trúc repo

```
README.md          Tổng quan, cách chạy
config/            Cấu hình Django (đọc từ biến môi trường, xem .env.example)
accounts/          Người dùng, vai trò, đăng nhập, kiểm quyền, lệnh seed_users
resources/         Tài nguyên và giờ mở cửa
bookings/          Lượt đặt, quy tắc nghiệp vụ (services.py), ràng buộc chống trùng lịch
templates/         Giao diện
docs/              Hồ sơ dự án (ý tưởng, yêu cầu, kế hoạch, rủi ro, kiến trúc, kiểm thử, bàn giao)
```

## Phần tự làm, nguồn và công cụ hỗ trợ

Phần này cần được cập nhật trung thực trong suốt dự án.

- **Công cụ AI:** Claude (Anthropic) được dùng để hỗ trợ phân tích, soạn hồ sơ và dựng khung mã. Các commit có sự hỗ trợ của Claude đều có dòng `Co-Authored-By` ở cuối thông điệp commit.
- **Font:** Be Vietnam Pro (SIL Open Font License 1.1, tác giả The Be Vietnam Pro Project Authors), nhúng trong `static/fonts` cùng tệp giấy phép, lấy từ gói `@fontsource/be-vietnam-pro`. Không tải font từ mạng.
- **Ảnh chụp giao diện:** `docs/screenshots`.
- **Phần tự thực hiện, thư viện, template:** sẽ liệt kê ở `docs/RELEASE.md` khi bàn giao.
