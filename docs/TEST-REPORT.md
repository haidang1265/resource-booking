# Báo cáo kiểm thử

Công việc 8 trong hướng dẫn. Tài liệu này chỉ ghi kết quả **đã chạy thật**; mục chưa kiểm được ghi rõ là chưa kiểm tra.

## 1. Các lần chạy

| Lần | Ngày | Số test | Kết quả | Thay đổi so với lần trước |
|---|---|---|---|---|
| 1 | 07/12/2026 | 36 | Đạt | Đăng nhập, phân quyền, dữ liệu mẫu người dùng, mô hình tài nguyên, ràng buộc chống trùng ở cơ sở dữ liệu |
| 2 | 07/12/2026 | 68 | Đạt | Thêm tầng nghiệp vụ đặt lịch, quản trị tài nguyên, dữ liệu mẫu tài nguyên |

Môi trường lần 2: Ubuntu, Python 3.13.18, Django 5.2.20, psycopg 3.3.9, PostgreSQL 16.15. Lệnh: `python manage.py test` (kèm `DEBUG=true`, kết nối PostgreSQL thật), khoảng 10 giây.

Phân bổ lần 2: `accounts` 15, `resources` 13, `bookings` 40.

**Chưa kiểm:** máy Windows của chủ dự án (xem R-13 trong `RISKS.md`).

## 2. Đối chiếu với ca kiểm thử trong `PROJECT.md`

"Nghiệp vụ" là test gọi `bookings/services.py` (kèm cơ sở dữ liệu thật). "CSDL" là test thẳng vào ràng buộc của cơ sở dữ liệu. Chưa có ca nào được kiểm qua giao diện web, vì trang lịch và form đặt chưa được viết.

| Ca | Kết quả | Mức kiểm | Ghi chú |
|---|---|---|---|
| TC-01 Đặt khung trống hợp lệ | Đạt | Nghiệp vụ | Lượt vào `chờ duyệt`; tài nguyên không cần duyệt thì vào thẳng `đã duyệt` (BR-11) |
| TC-02 Đặt chồng một phần | Đạt | Nghiệp vụ, CSDL | Thông báo nêu rõ khung giờ bị trùng, ví dụ "09:00–10:00 ngày 14/12/2026". Chồng một phần, trùng hẳn, nằm trong, bao trùm đều bị từ chối |
| TC-03 Đặt liền kề | Đạt | Nghiệp vụ, CSDL | Liền kề trước và sau đều được chấp nhận |
| TC-04 Đặt đồng thời | Đạt | Nghiệp vụ, CSDL | 8 luồng, mỗi luồng một kết nối riêng: đúng 1 thành công, 7 nhận lỗi trùng lịch, ở cả tầng CSDL lẫn tầng nghiệp vụ |
| TC-05 Ngoài giờ mở cửa | Đạt | Nghiệp vụ | Trước giờ mở, sau giờ đóng, ngày nghỉ (thứ Bảy), vắt qua nửa đêm đều bị từ chối; kết thúc đúng giờ đóng thì được |
| TC-06 Quá khứ hoặc quá 30 ngày | Đạt | Nghiệp vụ | Bắt đầu đúng lúc hiện tại và đúng 30 ngày sau vẫn được; quá 30 ngày bị từ chối |
| TC-07 Quá thời lượng hoặc hạn mức | Đạt | Nghiệp vụ | Dưới 30 phút, trên 4 giờ, giờ không tròn 15 phút đều bị từ chối. Lượt thứ 6 bị từ chối; lượt đã hủy hoặc đã kết thúc không tính; hạn mức tính riêng từng người |
| TC-08 Nhân viên gọi đường dẫn duyệt | Một phần | Decorator | `approver_required` trả 403 cho nhân viên; chưa có đường dẫn duyệt thật để thử |
| TC-09 Hủy lượt của người khác | Chưa kiểm tra | | Chưa có đường dẫn hủy |
| TC-10 Hủy rồi đặt lại | Đạt | Nghiệp vụ, CSDL | Lượt đã hủy hoặc bị từ chối không chiếm chỗ; không thể "sống lại" lượt vào khung đã bị đặt |
| TC-11 Đặt lặp có lần trùng | Chưa kiểm tra | | Chưa làm đặt lặp (mức S) |
| TC-12 Nửa đêm, cuối tháng | Một phần | Nghiệp vụ, CSDL | Lưu UTC đúng cho ca 00:30 giờ Việt Nam; lượt vắt qua nửa đêm bị từ chối; chưa kiểm hiển thị và cuối tháng |
| TC-13 Chuyển trạng thái không hợp lệ | Chưa kiểm tra | | Chưa có máy trạng thái |
| TC-14 Từ chối không có lý do | Chưa kiểm tra | | Chưa có luồng từ chối |

Tổng hợp: 8 ca đạt (TC-01 đến TC-07 và TC-10), 2 ca một phần (TC-08, TC-12), 4 ca chưa kiểm tra (TC-09, TC-11, TC-13, TC-14).

## 3. Kiểm thử ngoài danh sách TC

| Nhóm | Số test | Nội dung |
|---|---|---|
| Đăng nhập (US-01) | 6 | Trang đăng nhập; đăng nhập đúng; sai mật khẩu bị từ chối kèm thông báo; trang chủ cần đăng nhập; đăng xuất chỉ nhận POST |
| Phân quyền | 5 | Chặn sai vai trò, chuyển hướng khi chưa đăng nhập, cờ vai trò |
| Dữ liệu mẫu người dùng | 4 | Đủ ba vai trò; chỉ quản trị vào được trang quản trị; chạy lại không tạo trùng; DEBUG tắt thì bắt buộc `--password` |
| Mô hình tài nguyên | 6 | Giá trị mặc định, tên duy nhất, gán người duyệt, ràng buộc giờ mở cửa |
| Dữ liệu mẫu tài nguyên | 4 | 5 tài nguyên và 25 khung giờ; thiết bị không cần duyệt; chạy lại không tạo trùng; gán người duyệt đúng loại tài nguyên |
| Trang quản trị | 3 | Quản trị mở được trang tài nguyên; lượt đặt chỉ xem (thêm bị 403); nhân viên không vào được |
| Ràng buộc dữ liệu lượt đặt | 4 | Kết thúc phải sau bắt đầu; lượt chờ duyệt cũng giữ chỗ; lượt không còn hiệu lực không chiếm chỗ; cùng giờ ở tài nguyên khác vẫn đặt được |
| Quy tắc nghiệp vụ khác | 5 | Giờ kết thúc sau bắt đầu; thời gian phải có múi giờ; tài nguyên tạm ngưng; thứ tự báo lỗi trùng lịch trước hạn mức; dịch lỗi đua nhau thành lỗi trùng lịch |

## 4. Kiểm tra ngược (mutation check)

Mục đích: chắc rằng test thật sự bắt được lỗi chứ không đạt vô điều kiện. Thực hiện trên bản sao của mã, ngoài repo, ngày 07/12/2026.

### 4.1. Ràng buộc chống trùng ở cơ sở dữ liệu

Kịch bản 8 luồng đặt các khung giờ giao nhau trên cơ sở dữ liệu phát triển.

| Điều kiện | Thành công | Bị từ chối |
|---|---|---|
| Có ràng buộc loại trừ | 1 | 7 |
| Đã gỡ ràng buộc (chỉ để thử) | **8** | 0 |
| Đã khôi phục ràng buộc | 1 | 7 |

Khi gỡ ràng buộc, cả 8 lượt cùng được ghi, tức là xảy ra đặt trùng. Điều này xác nhận ràng buộc ở cơ sở dữ liệu là thứ đảm bảo tính đúng đắn (NFR-01, ADR-03).

### 4.2. Quy tắc ở tầng nghiệp vụ

Mỗi lần phá cố ý một quy tắc trong `services.py` rồi chạy `bookings.test_services`.

| Đột biến | Kết quả |
|---|---|
| Hạn mức: đổi `>=` thành `>` | Bị bắt (1 test hỏng) |
| Bỏ kiểm tra "không đặt vào quá khứ" | Bị bắt (1 test hỏng) |
| Bỏ kiểm tra giờ mở cửa | Bị bắt (4 test hỏng) |
| Cờ tự duyệt luôn cho `chờ duyệt` | Bị bắt (1 test hỏng) |
| Bỏ bước kiểm tra trước trùng lịch | **Lọt** ở lần đầu |

Đột biến cuối lọt vì khi bỏ bước kiểm tra trước, lỗi từ ràng buộc cơ sở dữ liệu vẫn được dịch thành đúng thông báo trùng lịch, nên các test cũ không phân biệt được. Điểm khác biệt thật nằm ở thứ tự báo lỗi: người đã đạt hạn mức mà đặt trùng giờ thì phải được báo "trùng lịch". Đã thêm test `test_overlap_is_reported_before_quota`, chạy lại thì đột biến này bị bắt.

## 5. Lỗi và sửa

Chưa ghi nhận lỗi nào trong mã từ các test đã chạy. Một lỗ hổng trong **bộ test** được phát hiện qua kiểm tra ngược (mục 4.2) và đã bổ sung test. Mục này sẽ được cập nhật khi có lỗi thật, kèm commit sửa.

## 6. Hạn chế hiện tại

- Chưa có ca nào được kiểm qua giao diện web.
- Test đồng thời chạy ở tầng ORM và tầng nghiệp vụ, chưa qua yêu cầu HTTP.
- Giao dịch khóa dòng người dùng để giữ hạn mức đúng khi đặt đồng thời chưa có test đồng thời riêng.
- Chưa đo hiệu năng (NFR-03).
- Chưa kiểm thử thông báo lỗi trên giao diện (NFR-04).
- Chưa kiểm trên máy Windows RAM 4GB của chủ dự án (NFR-05).

## 7. Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 07/12/2026 | Tạo báo cáo với kết quả 36 test và kiểm tra ngược cơ sở dữ liệu |
| 07/12/2026 | Cập nhật lần chạy 2 (68 test), đối chiếu lại TC-01 đến TC-07, thêm kiểm tra ngược tầng nghiệp vụ |
