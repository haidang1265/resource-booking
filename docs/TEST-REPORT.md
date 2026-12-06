# Báo cáo kiểm thử

Công việc 8 trong hướng dẫn. Tài liệu này chỉ ghi kết quả **đã chạy thật**; mục chưa kiểm được ghi rõ là chưa kiểm tra.

## 1. Lần chạy ngày 07/12/2026

| Mục | Giá trị |
|---|---|
| Môi trường | Ubuntu, Python 3.13.18, Django 5.2.20, psycopg 3.3.9, PostgreSQL 16.15 |
| Chưa kiểm | Máy Windows của chủ dự án (xem R-13 trong `RISKS.md`) |
| Lệnh | `python manage.py test` (kèm `DEBUG=true`, kết nối PostgreSQL thật) |
| Kết quả | **36 test, tất cả đạt**, khoảng 6 giây |
| Phân bổ | `accounts`: 15, `resources`: 6, `bookings`: 15 |

## 2. Đối chiếu với ca kiểm thử trong `PROJECT.md`

"Đạt (CSDL)" nghĩa là đã kiểm bằng test ở tầng mô hình và cơ sở dữ liệu. Tầng nghiệp vụ (`bookings/services.py`) và giao diện chưa được viết, nên chưa kiểm tới mức người dùng thấy.

| Ca | Kết quả | Mức kiểm chứng | Ghi chú |
|---|---|---|---|
| TC-01 Đặt khung trống hợp lệ | Một phần | CSDL | Lưu được bản ghi hợp lệ; chưa kiểm luồng đặt qua giao diện |
| TC-02 Đặt chồng một phần | Đạt (CSDL) | CSDL | Bị từ chối ở các dạng: chồng một phần, trùng hẳn, nằm trong, bao trùm. Chưa có thông báo nêu khung giờ trùng |
| TC-03 Đặt liền kề | Đạt (CSDL) | CSDL | Liền kề trước và sau đều được chấp nhận |
| TC-04 Đặt đồng thời | Đạt (CSDL) | CSDL | 8 luồng, mỗi luồng một kết nối riêng, đặt các khung giờ đều giao nhau: đúng 1 thành công, 7 bị từ chối |
| TC-05 Ngoài giờ mở cửa | Chưa kiểm tra | | Chưa có tầng nghiệp vụ |
| TC-06 Quá khứ hoặc quá 30 ngày | Chưa kiểm tra | | Chưa có tầng nghiệp vụ |
| TC-07 Quá thời lượng hoặc hạn mức | Chưa kiểm tra | | Chưa có tầng nghiệp vụ |
| TC-08 Nhân viên gọi đường dẫn duyệt | Một phần | Decorator | `approver_required` trả 403 cho nhân viên; chưa có đường dẫn duyệt thật để thử |
| TC-09 Hủy lượt của người khác | Chưa kiểm tra | | Chưa có đường dẫn hủy |
| TC-10 Hủy rồi đặt lại | Đạt (CSDL) | CSDL | Lượt đã hủy hoặc bị từ chối không chiếm chỗ; không thể "sống lại" lượt vào khung đã bị đặt |
| TC-11 Đặt lặp có lần trùng | Chưa kiểm tra | | Chưa làm đặt lặp (mức S) |
| TC-12 Nửa đêm, cuối tháng | Một phần | CSDL | Lưu UTC đúng cho ca 00:30 giờ Việt Nam; chưa kiểm hiển thị và cuối tháng |
| TC-13 Chuyển trạng thái không hợp lệ | Chưa kiểm tra | | Chưa có máy trạng thái |
| TC-14 Từ chối không có lý do | Chưa kiểm tra | | Chưa có luồng từ chối |

## 3. Kiểm thử ngoài danh sách TC

| Nhóm | Số test | Nội dung |
|---|---|---|
| Đăng nhập (US-01) | 6 | Trang đăng nhập mở được; đăng nhập đúng chuyển về trang chủ; sai mật khẩu bị từ chối kèm thông báo; trang chủ cần đăng nhập; đăng xuất chỉ nhận POST (GET trả 405) |
| Phân quyền | 5 | Nhân viên bị chặn khỏi view của người duyệt và quản trị; người duyệt và quản trị vào được view người duyệt; chỉ quản trị vào view quản trị; chưa đăng nhập được chuyển tới trang đăng nhập; cờ vai trò |
| Dữ liệu mẫu | 4 | Tạo đủ ba vai trò; chỉ quản trị có quyền vào trang quản trị Django; chạy lại không tạo trùng; DEBUG tắt thì bắt buộc truyền mật khẩu |
| Tài nguyên | 6 | Giá trị mặc định; tên duy nhất; gán người duyệt; giờ đóng phải sau giờ mở; mỗi thứ một khoảng giờ |
| Ràng buộc dữ liệu lượt đặt | 4 | Kết thúc phải sau bắt đầu; lượt chờ duyệt cũng giữ chỗ; lượt không còn hiệu lực không chiếm chỗ; cùng giờ ở tài nguyên khác vẫn đặt được |

## 4. Kiểm tra ngược cho test đồng thời

Để chắc test TC-04 thật sự bắt được lỗi chứ không đạt vô điều kiện, ngày 07/12/2026 đã thử ngược trên cơ sở dữ liệu phát triển bằng một script ngoài repo, cùng kịch bản 8 luồng đặt các khung giờ giao nhau:

| Điều kiện | Thành công | Bị từ chối |
|---|---|---|
| Có ràng buộc loại trừ | 1 | 7 |
| Đã gỡ ràng buộc (chỉ để thử) | **8** | 0 |
| Đã khôi phục ràng buộc | 1 | 7 |

Khi gỡ ràng buộc, cả 8 lượt cùng được ghi, tức là xảy ra đặt trùng. Điều này xác nhận ràng buộc ở cơ sở dữ liệu là thứ đảm bảo tính đúng đắn (NFR-01, ADR-03), và test đồng thời có khả năng phát hiện lỗi.

## 5. Lỗi và sửa

Chưa ghi nhận lỗi nào trong các test đã chạy. Mục này sẽ được cập nhật khi có lỗi thật, kèm commit sửa.

## 6. Hạn chế hiện tại

- Test đồng thời chạy ở tầng ORM, chưa qua giao diện web.
- Chưa đo hiệu năng (NFR-03).
- Chưa kiểm thử giao diện và thông báo lỗi (NFR-04).
- Chưa kiểm trên máy Windows RAM 4GB của chủ dự án (NFR-05).

## 7. Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 07/12/2026 | Tạo báo cáo với kết quả 36 test và kiểm tra ngược |
