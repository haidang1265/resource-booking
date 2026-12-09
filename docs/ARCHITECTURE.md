# Thiết kế phần mềm

Phiên bản 0.1, ngày 06/12/2026. Công việc 4 trong hướng dẫn: thiết kế chức năng, giao diện, dữ liệu và kiến trúc.

## 1. Tổng quan kiến trúc

Ứng dụng web nguyên khối (monolith) viết bằng Django, giao diện render ở máy chủ, một cơ sở dữ liệu PostgreSQL.

```mermaid
flowchart LR
    U[Trình duyệt<br/>nhân viên, người duyệt, quản trị] -->|HTTP| D[Django<br/>views, forms, templates]
    D --> S[Lớp nghiệp vụ<br/>bookings/services.py]
    S --> M[(PostgreSQL)]
    D -->|gửi email| E[Máy chủ email<br/>giả khi phát triển]
```

| Thành phần | Trách nhiệm |
|---|---|
| `config/` | Cấu hình dự án, đọc cấu hình từ biến môi trường |
| `accounts/` | Mô hình người dùng tùy biến có vai trò, đăng nhập, đăng xuất |
| `resources/` | Tài nguyên và giờ mở cửa |
| `bookings/` | Lượt đặt, quy tắc nghiệp vụ, trạng thái, nhật ký, xuất `.ics` |
| `bookings/services.py` | Nơi duy nhất chứa quy tắc nghiệp vụ (BR-xx): tạo, duyệt, từ chối, hủy |
| `templates/`, `static/` | Giao diện |
| Trang quản trị Django | Quản trị tài nguyên, giờ mở cửa, người dùng (ADR-05) |

Nguyên tắc: view chỉ nhận yêu cầu và trả kết quả; quy tắc nghiệp vụ nằm ở `services.py` để kiểm thử độc lập với giao diện.

## 2. Mô hình dữ liệu

```mermaid
erDiagram
    USER ||--o{ BOOKING : "đặt"
    USER ||--o{ AUDITLOG : "thực hiện"
    RESOURCE ||--o{ OPENINGHOURS : "có"
    RESOURCE ||--o{ BOOKING : "được đặt"
    RESOURCE }o--o{ USER : "người duyệt"
    BOOKINGSERIES ||--o{ BOOKING : "gồm"
    BOOKING ||--o{ AUDITLOG : "ghi vết"

    USER {
        int id
        string email
        string full_name
        string role "STAFF, APPROVER, ADMIN"
    }
    RESOURCE {
        int id
        string name
        string type "ROOM, EQUIPMENT, VEHICLE"
        int capacity
        bool requires_approval
        bool is_active
    }
    OPENINGHOURS {
        int id
        int resource_id
        int weekday "0-6"
        time open_time
        time close_time
    }
    BOOKING {
        int id
        int resource_id
        int user_id
        datetime start_at "UTC"
        datetime end_at "UTC"
        string purpose
        string status "PENDING, APPROVED, REJECTED, CANCELLED"
        int decided_by_id
        datetime decided_at
        string decision_reason
        int series_id "null nếu đặt đơn"
        int series_index "buổi thứ mấy trong chuỗi"
    }
    BOOKINGSERIES {
        int id
        int occurrences "2 đến 5, mỗi buổi cách nhau 7 ngày"
        datetime created_at
    }
    AUDITLOG {
        int id
        int actor_id
        int booking_id
        string action
        string from_status
        string to_status
        datetime created_at
    }
```

### Ràng buộc chống trùng lịch ở cơ sở dữ liệu

Kiểm tra trùng ở tầng ứng dụng thôi chưa đủ: hai yêu cầu đồng thời có thể cùng thấy "chưa trùng" rồi cùng ghi. Vì vậy dùng ràng buộc loại trừ của PostgreSQL:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE bookings_booking
  ADD CONSTRAINT booking_no_overlap
  EXCLUDE USING gist (
    resource_id WITH =,
    tstzrange(start_at, end_at, '[)') WITH &&
  )
  WHERE (status IN ('PENDING', 'APPROVED'));
```

- Khoảng `[)` là nửa mở nên đặt liền kề hợp lệ (BR-01).
- Điều kiện `WHERE` làm cho lượt đã hủy hoặc bị từ chối không chiếm chỗ (BR-03).
- Trong Django khai báo bằng `ExclusionConstraint` của `django.contrib.postgres`, kèm migration bật tiện ích `btree_gist`. Cần kiểm tra quyền tạo tiện ích khi triển khai.
- Tầng ứng dụng vẫn kiểm tra trước để trả thông báo dễ hiểu nêu khung giờ trùng, và bắt `IntegrityError` khi hai yêu cầu đua nhau.

## 3. Máy trạng thái lượt đặt

```mermaid
stateDiagram-v2
    [*] --> PENDING: tạo (tài nguyên cần duyệt)
    [*] --> APPROVED: tạo (tài nguyên tự duyệt)
    PENDING --> APPROVED: người duyệt duyệt
    PENDING --> REJECTED: người duyệt từ chối (có lý do)
    PENDING --> CANCELLED: người đặt hoặc quản trị hủy
    APPROVED --> CANCELLED: người đặt hoặc quản trị hủy (trước giờ bắt đầu)
```

Mọi chuyển trạng thái đi qua `services.py` (bảng `ALLOWED_TRANSITIONS` là nguồn duy nhất của BR-09) và ghi một dòng `AuditLog` (từ trạng thái nào, sang trạng thái nào, ai, lúc nào, lý do) trong cùng giao dịch, nên đổi trạng thái và nhật ký cùng có hiệu lực hoặc cùng bị hủy (BR-14). `AuditLog` chỉ thêm: `save()` trên dòng đã có sẽ báo lỗi, trang quản trị Django chỉ xem. Nhật ký bắt đầu từ lúc có bảng này; các lượt đặt tạo trước đó không có dòng nhật ký.

## 4. Giao diện và đường dẫn

Giao diện render ở máy chủ. Các trang chính:

| Đường dẫn | Phương thức | Vai trò | Chức năng |
|---|---|---|---|
| `/login/`, `/logout/` | GET, POST | Mọi người | Đăng nhập, đăng xuất |
| `/profile/` | GET, POST | Đã đăng nhập | Hồ sơ: người dùng tự đặt email nhận thông báo (chỉ sửa hồ sơ của mình) |
| `/resources/` | GET | Đã đăng nhập | Danh sách tài nguyên |
| `/resources/<id>/calendar/?week=YYYY-MM-DD` | GET | Đã đăng nhập | Lịch tuần |
| `/bookings/new/?resource=<id>` | GET, POST | Đã đăng nhập | Form đặt, tạo lượt đặt |
| `/bookings/mine/` | GET | Đã đăng nhập | Lượt đặt của tôi |
| `/bookings/<id>/cancel/` | POST | Người đặt, quản trị | Hủy |
| `/bookings/<id>/approve/` | POST | Người duyệt phụ trách, quản trị | Duyệt |
| `/bookings/<id>/reject/` | POST | Người duyệt phụ trách, quản trị | Từ chối kèm lý do |
| `/bookings/pending/` | GET | Người duyệt, quản trị | Hàng chờ duyệt |
| `/bookings/audit/?status=&page=` | GET | Quản trị | Nhật ký thao tác, lọc theo kết quả, 25 dòng mỗi trang |
| `/bookings/mine/calendar.ics` | GET | Đã đăng nhập | Tải file lịch `.ics` gồm các lượt đặt của chính mình đang chờ duyệt hoặc đã duyệt và chưa kết thúc |
| `/admin/` | GET, POST | Quản trị | Quản lý tài nguyên, giờ mở cửa, người dùng |

Mọi đường dẫn thay đổi dữ liệu dùng POST và có bảo vệ CSRF của Django. Quyền kiểm ở máy chủ, không chỉ ẩn nút (NFR-02, TC-08, TC-09).

Giao diện lịch tuần: lưới 7 cột theo ngày, mỗi hàng là khung 30 phút (hiển thị; thời lượng đặt vẫn theo bước 15 phút ở form); khối `chờ duyệt` và `đã duyệt` hiển thị khác nhau; chọn khung trống dẫn tới form đặt đã điền sẵn giờ.

## 5. Cấu hình và triển khai

- Cấu hình đọc từ biến môi trường: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, thông tin PostgreSQL, cấu hình email. Mẫu ở `.env.example`; `.env` không vào repo.
- Phát triển: máy cá nhân, PostgreSQL cài trực tiếp, email ra console hoặc tệp.
- Bàn giao: hướng dẫn chạy cục bộ trong `README.md` là phương án chính. Triển khai lên máy chủ miễn phí là phương án bổ sung, kiểm tra điều kiện ở tuần 3 (R-10).
- Dữ liệu mẫu giả tạo bằng lệnh quản trị `seed`.

## 6. Cấu trúc thư mục dự kiến

```
config/            cấu hình Django
accounts/          người dùng, vai trò, đăng nhập
resources/         tài nguyên, giờ mở cửa
bookings/          lượt đặt, services.py, nhật ký, .ics
templates/  static/
docs/
manage.py  requirements.txt  .env.example
```

## 7. Quyết định thiết kế (ADR)

| Mã | Quyết định | Lý do | Đánh đổi |
|---|---|---|---|
| ADR-01 | Python, Django, PostgreSQL; không Docker Desktop | Máy RAM 4GB; Django có sẵn xác thực, ORM, trang quản trị; tránh JVM và Docker nặng | Cần cài PostgreSQL trực tiếp trên máy |
| ADR-02 | Lưu thời gian UTC, hiển thị giờ Việt Nam | Tránh lỗi múi giờ; chuẩn của Django khi bật `USE_TZ` | Phải chuyển đổi cẩn thận ở form và hiển thị |
| ADR-03 | Chống trùng bằng ràng buộc loại trừ PostgreSQL, ngoài kiểm tra ở ứng dụng | Đảm bảo đúng khi đặt đồng thời; ràng buộc nằm ở nơi dữ liệu thật sự được ghi | Gắn chặt với PostgreSQL; cần tiện ích `btree_gist` |
| ADR-04 | Giao diện render ở máy chủ, JavaScript tối thiểu | Không cần bước build, nhẹ cho máy yếu, ít thành phần để giải thích | Giao diện ít động hơn ứng dụng một trang |
| ADR-05 | Dùng trang quản trị Django cho quản trị tài nguyên và người dùng | Tiết kiệm thời gian cho việc không phải trọng tâm | Giao diện quản trị mang kiểu mặc định |
| ADR-06 | Mô hình người dùng tùy biến ngay từ đầu, có trường vai trò | Đổi mô hình người dùng về sau rất tốn công | Thêm một lớp cấu hình ban đầu |
| ADR-07 | Tạo sẵn từng lượt cho đặt lặp thay vì chỉ lưu quy tắc | Dùng lại cùng ràng buộc chống trùng cho mọi lượt | Tạo nhiều bản ghi |
| ADR-08 | Lượt `chờ duyệt` đã chiếm chỗ | Tránh hai người cùng xin một khung giờ | Có thể giữ chỗ lâu nếu người duyệt chậm; có thể thêm hạn duyệt sau |
| ADR-09 | Quy tắc nghiệp vụ đặt ở `services.py`, view mỏng | Kiểm thử độc lập, dễ giải thích | Thêm một lớp |
| ADR-10 | Giao diện dùng một file CSS tĩnh (`static/css/app.css`) và font Be Vietnam Pro nhúng trong repo (`static/fonts`, giấy phép OFL), không CDN, không build | Chạy được khi mất mạng, nhẹ cho máy yếu, dấu tiếng Việt hiển thị đúng; tách CSS khỏi template để dễ chỉnh | Khi chạy với `DEBUG=false`, Django không tự phục vụ file tĩnh; cần thêm `whitenoise` hoặc máy chủ web khi triển khai (rủi ro R-14) |
| ADR-11 | Khi tạo lượt đặt, khóa dòng người dùng rồi khóa dòng tài nguyên (`FOR NO KEY UPDATE`); nếu vẫn gặp deadlock thì thử lại tối đa 3 lần | Hai người khác nhau đặt chồng giờ cùng lúc từng làm PostgreSQL phát hiện deadlock ở ràng buộc loại trừ và trả lỗi 500 (3,4% trong thử nghiệm áp lực). Khóa tài nguyên xếp hàng các lượt đặt cùng tài nguyên; thử lại là lớp dự phòng | Các lượt đặt cùng một tài nguyên xử lý lần lượt (đủ cho quy mô này). Ràng buộc loại trừ ở CSDL (ADR-03) vẫn là lớp bảo vệ cuối cùng |
| ADR-12 | Gửi email kết quả duyệt ngay trong yêu cầu, sau khi giao dịch commit (`transaction.on_commit`), lỗi gửi chỉ ghi log | Không cần hàng đợi hay tiến trình nền, chạy được trên máy yếu; email không bao giờ báo kết quả đã bị hoàn tác; SMTP hỏng không làm mất quyết định của người duyệt | Người duyệt chờ thêm thời gian gửi (giới hạn 10 giây bởi `EMAIL_TIMEOUT`); không thử lại nên email lỗi sẽ mất, người đặt vẫn thấy kết quả ở "Lượt đặt của tôi" (rủi ro R-15) |
| ADR-13 | Xuất `.ics` là ảnh chụp tại thời điểm tải (không phải nguồn đăng ký lịch có địa chỉ riêng); giờ ghi theo UTC (hậu tố `Z`), không dùng `VTIMEZONE`; mỗi lượt đặt một `VEVENT` với `UID` cố định theo mã lượt đặt | Không cần mã thông báo riêng cho từng người dùng (một địa chỉ đăng ký lịch không cần đăng nhập là một lỗ hổng riêng); giờ UTC không mơ hồ và ứng dụng lịch tự đổi sang giờ máy, Việt Nam không có giờ mùa hè; `UID` cố định giúp nhập lại file thì cập nhật chứ không nhân đôi sự kiện | Lịch trong máy người dùng không tự cập nhật khi lượt đặt đổi trạng thái; phải tải và nhập lại. Không có `SEQUENCE` nên một số ứng dụng có thể bỏ qua bản cập nhật |

## 8. Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 06/12/2026 | Tạo tài liệu bản 0.1 |
| 07/12/2026 | Ghi nhận khác biệt giữa thiết kế và mã: đăng nhập bằng `username` của Django; `Resource.name` là duy nhất; `OpeningHours` mỗi thứ một khoảng giờ; `BookingSeries` hoãn đến khi làm đặt lặp. Ràng buộc loại trừ `booking_no_overlap` đã cài trong migration (có bật `btree_gist`) và được kiểm chứng bằng test đồng thời, xem `TEST-REPORT.md` |
| 07/12/2026 | Thêm tầng nghiệp vụ `bookings/services.py` (`create_booking`). Thứ tự kiểm tra: dạng khung giờ (bước, thời lượng, quá khứ, đặt trước, giờ mở cửa) rồi trùng lịch rồi hạn mức. Khóa dòng người dùng khi kiểm hạn mức để hai lượt đặt đồng thời của một người không cùng vượt. Nếu hai yêu cầu đua nhau qua bước kiểm tra trước, `IntegrityError` từ ràng buộc cơ sở dữ liệu được dịch thành cùng loại lỗi trùng lịch. Tham số đặt lịch (`BOOKING_*`) nằm trong `settings.py`. Trang quản trị lượt đặt chỉ cho xem. Chưa ghi `AuditLog` khi tạo lượt đặt; sẽ làm cùng W3-03 |
| 07/12/2026 | Thêm giao diện đặt lịch. Lưới lịch tuần dựng bởi hàm thuần `bookings/calendar.py` (`build_week`) để kiểm thử không cần giao diện; ô lịch có 5 trạng thái closed, past, free, booked, mine. Lịch chỉ hiện trạng thái (chờ duyệt, đã duyệt) của lượt người khác, không hiện tên người đặt. Đường dẫn lịch nằm dưới `/resources/<id>/calendar/` nhưng view đặt ở app `bookings`. Form (`bookings/forms.py`) chỉ kiểm dạng dữ liệu; người đặt luôn lấy từ phiên đăng nhập; mọi quy tắc vẫn ở `services.py` (ADR-09) |
| 07/12/2026 | Thêm duyệt, từ chối, hủy trong `services.py`. Mỗi thao tác khóa dòng lượt đặt (`select_for_update`) trong giao dịch nên hai người xử lý cùng lúc phải xếp hàng, người sau nhận lỗi chuyển trạng thái không hợp lệ. Quyền kiểm hai lớp: decorator ở view cho đường dẫn của người duyệt, và `can_decide`/`can_cancel` ở nghiệp vụ (chặn cả khi gọi từ nơi khác). Lỗi quyền ném `PermissionDenied` (thành 403), lỗi quy tắc ném `BookingRuleError` (thành thông báo trên trang). Thêm BR-15, BR-16. Đường dẫn: `/bookings/pending/`, `/bookings/<id>/approve/`, `/reject/`, `/cancel/`, chỉ POST và có CSRF |
| 07/12/2026 | Làm lại giao diện: hệ thống thiết kế trong `static/css/app.css`, thẻ tài nguyên theo nhóm, lịch tuần gộp các ô của một lượt đặt thành một khối (`Cell.rowspan`, `Cell.covered`), form đặt có cột quy định lấy từ cấu hình. Thêm ADR-10. Phát hiện và sửa deadlock khi đặt đồng thời, thêm ADR-11 |
| 07/12/2026 | Thêm `AuditLog` (BR-14, W3-03), ghi trong `_insert_booking` và `_move`, trang `/bookings/audit/` cho quản trị. Bảng chỉ thêm, không sửa. Xóa lượt đặt bị chặn bởi khóa ngoại `PROTECT` nên không mất dấu vết |
| 07/12/2026 | Thêm `bookings/notifications.py` (FR-08, W3-04): email cho người đặt khi lượt đặt được duyệt hoặc bị từ chối, kèm lý do. Hẹn gửi bằng `on_commit` trong `approve_booking` và `reject_booking`. Thêm `SITE_URL`, `EMAIL_USE_TLS`, `EMAIL_TIMEOUT` vào cấu hình. Thêm ADR-12 |
| 09/12/2026 | Thêm trang `/profile/` (`accounts/forms.py`, `ProfileForm` chỉ có trường email) để người dùng tự đặt email nhận thông báo; thanh điều hướng có liên kết Hồ sơ; trang chủ nhắc người chưa có email. Không xác nhận email qua thư, ghi ở mục hạn chế của báo cáo kiểm thử |
| 10/12/2026 | Thêm đặt lặp hàng tuần (US-10, W3-05): `BookingSeries` (chỉ giữ `occurrences`, vì mỗi buổi là một `Booking` riêng theo ADR-07), `Booking.series` và `series_index` (migration 0003). `create_series` tính các buổi bằng ngày địa phương cộng 7 ngày để giữ nguyên giờ qua mọi tháng, kiểm từng buổi, gom mọi buổi lỗi vào `SeriesRuleError` rồi mới từ chối cả chuỗi; khóa người dùng rồi tài nguyên như đặt đơn (`_lock_for_booking`, ADR-11) và thử lại khi deadlock. Hạn mức tính theo số buổi (BR-17). Thêm `BOOKING_MAX_SERIES` |
| 10/12/2026 | Thêm xuất `.ics` (US-11, W3-06): `bookings/ics.py` dựng file iCalendar (escape TEXT, gập dòng 75 octet theo UTF-8, CRLF), view `my_calendar_ics` chỉ lấy lượt của chính người dùng, chờ duyệt (`TENTATIVE`) hoặc đã duyệt (`CONFIRMED`), chưa kết thúc; nút "Tải lịch (.ics)" ở Lượt đặt của tôi. Thêm ADR-13 |
