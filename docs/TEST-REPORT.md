# Báo cáo kiểm thử

Công việc 8 trong hướng dẫn. Tài liệu này chỉ ghi kết quả **đã chạy thật**; mục chưa kiểm được ghi rõ là chưa kiểm tra.

## 1. Các lần chạy

| Lần | Ngày | Số test | Kết quả | Thay đổi so với lần trước |
|---|---|---|---|---|
| 1 | 07/12/2026 | 36 | Đạt | Đăng nhập, phân quyền, dữ liệu mẫu người dùng, mô hình tài nguyên, ràng buộc chống trùng ở cơ sở dữ liệu |
| 2 | 07/12/2026 | 68 | Đạt | Thêm tầng nghiệp vụ đặt lịch, quản trị tài nguyên, dữ liệu mẫu tài nguyên |
| 3 | 07/12/2026 | 112 | Đạt | Thêm lưới lịch tuần (13 test) và các view: danh sách tài nguyên, lịch, form đặt, lượt đặt của tôi (31 test) |
| 4 | 07/12/2026 | 170 | Đạt | Thêm duyệt, từ chối, hủy ở tầng nghiệp vụ (36 test) và qua view (22 test) |
| 5 | 07/12/2026 | 172 | Đạt | Sửa sau lần chạy thử tay: thông báo duyệt dùng họ tên, chú thích và màu ô lịch (2 test mới) |
| 6 | 07/12/2026 | 196 | Đạt | Giao diện mới (tài nguyên theo nhóm, lịch gộp khối, trang chủ, form có quy định); sửa lỗi deadlock khi đặt đồng thời (6 test mới); lặp 6 lần đều đạt |
| 7 | 07/12/2026 | 221 | Đạt | Nhật ký thao tác BR-14: model, ghi trong giao dịch, trang cho quản trị (25 test mới); lặp 3 lần đều đạt |
| 8 | 07/12/2026 | 239 | Đạt | Email thông báo duyệt hoặc từ chối (18 test mới); lặp 2 lần đều đạt |
| 9 | 09/12/2026 | 246 | Đạt | Lệnh `send_test_email` kiểm tra cấu hình SMTP (7 test mới) |
| 10 | 09/12/2026 | 260 | Đạt | Trang Hồ sơ để người dùng tự thêm email (14 test mới) |
| 11 | 10/12/2026 | 264 | Đạt | Lệnh `send_test_email` in nguyên nhân lỗi, tên máy chào và trạng thái mật khẩu; log lỗi gửi mail nêu máy chủ và cổng (4 test mới) |
| 12 | 10/12/2026 | 308 | Đạt | Đặt lặp hàng tuần (US-10, BR-12, BR-17): model `BookingSeries`, `create_series`, form và view, nhãn buổi ở danh sách (44 test mới); lặp 2 lần đều đạt |
| 13 | 10/12/2026 | 345 | Đạt | Xuất lịch `.ics` (US-11): dựng file iCalendar, view tải về, nút ở Lượt đặt của tôi (37 test mới); lặp 2 lần đều đạt |

Môi trường lần 2 và 3: Ubuntu, Python 3.13.18, Django 5.2.20, psycopg 3.3.9, PostgreSQL 16.15. Lệnh: `python manage.py test` (kèm `DEBUG=true`, kết nối PostgreSQL thật), khoảng 10 giây.

Phân bổ lần 13: `accounts` 32, `resources` 17, `bookings` 296. Lần 13 chạy khoảng 45 giây (lần 8 lặp 2 lần, lần 7 lặp 3 lần, lần 6 lặp 6 lần).

**Lần chạy trên Windows (do chủ dự án báo, 07/12/2026):** `python manage.py test` trên máy Windows của chủ dự án với PostgreSQL 19: `Ran 170 tests in 73.524s`, `OK`. Mình không tự chạy được nên số liệu này là lời báo lại của chủ dự án; phiên bản Python và Windows chưa được ghi.

**Chạy thử tay trên trình duyệt (chủ dự án gửi ảnh chụp màn hình, 07/12/2026):** luồng nhân viên đặt, người duyệt thấy trong hàng chờ và duyệt, lịch tuần hiện lượt đã duyệt, đều chạy đúng. Hai điểm cần chỉnh được phát hiện từ ảnh: thông báo sau khi duyệt dùng tên đăng nhập trong khi trang Chờ duyệt dùng họ tên; ba màu ô lịch (đã qua, không mở cửa, trống) quá gần nhau, khó phân biệt. Đã sửa ở lần chạy 5. Chưa kiểm tay: từ chối có lý do, hủy, đặt trùng trên trình duyệt thật.

## 2. Đối chiếu với ca kiểm thử trong `PROJECT.md`

"Nghiệp vụ" là test gọi `bookings/services.py` (kèm cơ sở dữ liệu thật). "CSDL" là test thẳng vào ràng buộc của cơ sở dữ liệu. "View" là test gửi yêu cầu qua client kiểm thử của Django, kiểm HTML trả về. Chưa có ca nào được kiểm tay trên trình duyệt thật.

| Ca | Kết quả | Mức kiểm | Ghi chú |
|---|---|---|---|
| TC-01 Đặt khung trống hợp lệ | Đạt | Nghiệp vụ, view | Lượt vào `chờ duyệt`; tài nguyên không cần duyệt thì vào thẳng `đã duyệt` (BR-11) |
| TC-02 Đặt chồng một phần | Đạt | Nghiệp vụ, CSDL, view | Thông báo nêu rõ khung giờ bị trùng, ví dụ "09:00–10:00 ngày 14/12/2026". Chồng một phần, trùng hẳn, nằm trong, bao trùm đều bị từ chối |
| TC-03 Đặt liền kề | Đạt | Nghiệp vụ, CSDL | Liền kề trước và sau đều được chấp nhận |
| TC-04 Đặt đồng thời | Đạt | Nghiệp vụ, CSDL | 8 luồng, mỗi luồng một kết nối riêng: đúng 1 thành công, 7 nhận lỗi trùng lịch, ở cả tầng CSDL lẫn tầng nghiệp vụ |
| TC-05 Ngoài giờ mở cửa | Đạt | Nghiệp vụ, view | Trước giờ mở, sau giờ đóng, ngày nghỉ (thứ Bảy), vắt qua nửa đêm đều bị từ chối; kết thúc đúng giờ đóng thì được |
| TC-06 Quá khứ hoặc quá 30 ngày | Đạt | Nghiệp vụ | Bắt đầu đúng lúc hiện tại và đúng 30 ngày sau vẫn được; quá 30 ngày bị từ chối |
| TC-07 Quá thời lượng hoặc hạn mức | Đạt | Nghiệp vụ, view (phần thời lượng) | Dưới 30 phút, trên 4 giờ, giờ không tròn 15 phút đều bị từ chối. Lượt thứ 6 bị từ chối; lượt đã hủy hoặc đã kết thúc không tính; hạn mức tính riêng từng người |
| TC-08 Nhân viên gọi đường dẫn duyệt | Đạt | Nghiệp vụ, view | Nhân viên POST thẳng vào duyệt hoặc từ chối nhận 403 và trạng thái không đổi; người duyệt không được gán tài nguyên cũng bị 403; chưa đăng nhập bị chuyển tới trang đăng nhập; thiếu mã CSRF bị 403; GET bị 405 |
| TC-09 Hủy lượt của người khác | Đạt | Nghiệp vụ, view | Nhân viên khác và người duyệt không phải chủ lượt bị 403; chủ lượt và quản trị hủy được; không hủy được sau giờ bắt đầu |
| TC-10 Hủy rồi đặt lại | Đạt | Nghiệp vụ, CSDL | Lượt đã hủy hoặc bị từ chối không chiếm chỗ; không thể "sống lại" lượt vào khung đã bị đặt |
| TC-11 Đặt lặp có lần trùng | Đạt | Nghiệp vụ, CSDL, view | Một buổi trùng thì không buổi nào được tạo (kể cả buổi cuối), thông báo liệt kê mọi buổi trùng kèm lượt gây trùng; không để lại chuỗi, lượt đặt hay dòng nhật ký nào. Hai người đặt cùng chuỗi cùng lúc: đúng một người nhận đủ các buổi |
| TC-12 Nửa đêm, cuối tháng | Một phần | Nghiệp vụ, CSDL | Lưu UTC đúng cho ca 00:30 giờ Việt Nam; lượt vắt qua nửa đêm bị từ chối; chưa kiểm hiển thị và cuối tháng |
| TC-13 Chuyển trạng thái không hợp lệ | Đạt | Nghiệp vụ, view | Bảng chuyển trạng thái được kiểm đúng bằng BR-09; từ chối rồi duyệt, duyệt hai lần, hủy hai lần, hủy sau từ chối đều bị từ chối kèm thông báo; hai người xử lý cùng lúc thì chỉ một người thành công |
| TC-14 Từ chối không có lý do | Đạt | Nghiệp vụ, view | Lý do rỗng, toàn khoảng trắng hoặc thiếu đều bị từ chối, lượt vẫn chờ duyệt; người đặt thấy lý do ở trang lượt đặt của tôi |

Tổng hợp: 13 ca đạt (TC-01 đến TC-11, TC-13, TC-14), 1 ca một phần (TC-12). Các ca đạt mới ở mức nghiệp vụ và view; chưa kiểm tay trên trình duyệt.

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

### 4.3. Giao diện (lần 3)

Sửa cố ý trên bản sao ngoài repo, chạy `bookings.test_views` và `bookings.test_calendar`. Kết quả: 11 trên 11 đột biến bị test bắt.

| Đột biến | Kết quả |
|---|---|
| Lịch chặn cả lượt đã hủy | Bắt được |
| Không đánh dấu ô đã qua | Bắt được |
| Mọi lượt đều hiện là của người xem | Bắt được |
| Ngày/giờ ngoài mở cửa không bị đóng | Bắt được |
| Lịch không lọc theo tài nguyên | Bắt được |
| Lấy người đặt từ dữ liệu form thay vì phiên đăng nhập | Bắt được |
| Trang lượt đặt hiện của mọi người | Bắt được |
| Lịch mở được cho tài nguyên đã đóng | Bắt được |
| Form bỏ qua lỗi nghiệp vụ | Bắt được |
| Tuần không hợp lệ không về tuần hiện tại | Bắt được |
| Thông báo thành công luôn nói "đã duyệt" | Bắt được |

Giới hạn của phép kiểm: "bắt được" nghĩa là bộ test chạy thất bại; mình không phân loại thêm là thất bại do khẳng định hay do lỗi cú pháp.

Một lỗi trong chính bộ test được phát hiện ở lần chạy đầu: chú thích màu của lịch luôn chứa chữ "Của bạn", nên khẳng định "không thấy Của bạn" thất bại, còn khẳng định "có Của bạn" đúng một cách vô nghĩa. Đã sửa để kiểm nhãn "Của bạn · Chờ duyệt" nằm trong ô.

### 4.4. Duyệt, từ chối, hủy (lần 4)

Sửa cố ý 18 chỗ trên bản sao ngoài repo, chạy `bookings.test_decisions` và `bookings.test_decision_views`. Kết quả cuối: 18 trên 18 bị bắt. Lần đầu lọt 1.

| Nhóm đột biến | Kết quả |
|---|---|
| Cho tự duyệt; ai cũng được duyệt; người duyệt không cần được gán tài nguyên | Bắt được |
| Từ chối không cần lý do | Bắt được |
| Ai cũng được hủy; admin không được hủy hộ | Bắt được |
| Hủy được sau giờ bắt đầu; duyệt được lượt đã quá giờ | Bắt được |
| Thêm chuyển trạng thái trái BR-09 (từ chối rồi duyệt; đã duyệt rồi từ chối) | Bắt được |
| Bỏ khóa dòng khi xử lý (test đồng thời) | Bắt được |
| Không ghi người quyết định; bỏ lý do hủy | Bắt được |
| Hàng chờ gồm lượt đã kết thúc | Bắt được |
| Hàng chờ sắp ngược thứ tự (chỉ ở nhánh người duyệt thường) | Lọt lần đầu, đã thêm test, bắt được |
| Trang của tôi hiện nút hủy cho lượt đã bắt đầu | Bắt được |
| View từ chối bỏ lý do; view duyệt nhận GET | Bắt được |

Đột biến lọt là một lỗ hổng của bộ test: test thứ tự hàng chờ chỉ thử bằng tài khoản quản trị. Đã sửa bằng cách thử cả người duyệt thường.

Chưa thử đột biến "bỏ `approver_required` ở view" vì tầng nghiệp vụ vẫn chặn nhân viên (hai lớp bảo vệ), nên đột biến đó tương đương về hành vi.

### 4.5. Sửa deadlock (lần 6)

Sửa cố ý trên bản sao, mỗi cấu hình chạy 4 lần.

| Đột biến | Kết quả |
|---|---|
| Bỏ khóa tài nguyên (còn thử lại), chỉ với test đồng thời 20 vòng | Lọt 4/4 |
| Bỏ khóa tài nguyên (còn thử lại), với thêm test chờ khóa | Bắt 4/4 |
| Bỏ thử lại (còn khóa tài nguyên) | Bắt 4/4 |
| Bỏ cả hai (như trước khi sửa) | Bắt 4/4 |

Bài học: thử lại che bớt lỗi nên test đồng thời một mình không bảo vệ được khóa; cần thêm test xác định. Lần đầu test xác định này cũng sai: khóa `FOR UPDATE` trong test xung đột với khóa chia sẻ mà khóa ngoại tự lấy khi chèn, nên test chờ dù code không có khóa; đã đổi sang khóa `no_key` để chỉ bắt khóa của code.

### 4.6. Nhật ký thao tác (lần 7)

Sửa cố ý trên bản sao, chạy riêng `bookings.test_audit` (25 test).

| Đột biến | Kết quả |
|---|---|
| Bỏ ghi nhật ký khi duyệt, từ chối, hủy | Bắt |
| Bỏ ghi nhật ký khi tạo lượt đặt | Bắt |
| Ghi sai trạng thái cũ | Bắt |
| Không ghi lý do | Bắt |
| Trang nhật ký không đòi quyền quản trị | Bắt |
| Bỏ chặn sửa dòng nhật ký | Bắt |
| Sắp cũ nhất trước | Bắt |
| Bỏ lọc theo kết quả | Bắt |
| Liên kết "Nhật ký" hiện cho người duyệt | Bắt |
| Đổi cỡ trang từ 25 thành 100 | Bắt |
| Viết lại `return` theo cách tương đương (đối chứng) | Lọt, đúng dự kiến |
| Ghi nhật ký rồi mới báo lỗi tự duyệt | Lọt: giao dịch hoàn tác cả dòng nhật ký nên hành vi không đổi (đột biến tương đương) |

Hai đột biến lọt đều không đổi hành vi nên không cần thêm test. Có kiểm tra riêng rằng nếu ghi nhật ký lỗi thì đổi trạng thái cũng bị hoàn tác, và người thua trong đặt đồng thời không để lại dòng nhật ký.

### 4.7. Email thông báo (lần 8)

Sửa cố ý trên bản sao, chạy riêng `bookings.test_notifications` (18 test).

| Đột biến | Kết quả |
|---|---|
| Gửi ngay trong giao dịch thay vì sau commit | Bắt |
| Duyệt không gửi / từ chối không gửi | Bắt |
| Gửi lỗi làm hỏng thao tác (bỏ `try/except`) | Bắt |
| Email từ chối thiếu lý do | Bắt |
| Bỏ giới hạn thời gian SMTP | Bắt |
| Email không có liên kết, thiếu người xử lý, đảo nội dung duyệt và từ chối | Bắt |
| Bỏ chặn trạng thái chờ duyệt | Bắt |
| Không ghi log khi gửi lỗi | Bắt |
| Gửi nhầm cho người duyệt | Lọt lần đầu, bắt sau khi sửa test |
| Bỏ kiểm tra người đặt không có email | Lọt: địa chỉ rỗng bị Django loại khi gửi nên hành vi không đổi (tương đương) |
| Hủy cũng hẹn gửi email | Lọt: hàm soạn email chỉ chấp nhận trạng thái đã duyệt hoặc từ chối nên không gửi gì (tương đương, hai lớp chặn) |

Lọt thật: test đầu dùng người duyệt không có email, nên lỗi gửi nhầm sang người duyệt vẫn "gửi cho người đặt" nhờ nhánh dự phòng. Đã cho người duyệt một địa chỉ riêng và kiểm người nhận chính xác là người đặt.

**Kiểm bằng tay ở máy phát triển (không tính vào số test):** chạy luồng HTTP thật (đặt, duyệt, từ chối) với `EMAIL_BACKEND` là SMTP trỏ tới máy chủ SMTP giả `aiosmtpd` ở cổng 1025. Nhận đúng 2 email, tiêu đề và nội dung tiếng Việt đúng, mã hóa UTF-8, người nhận là người đặt. Khi tắt máy chủ SMTP, việc duyệt vẫn trả 302 và trạng thái `APPROVED`, lỗi kết nối được ghi log. Chưa thử với nhà cung cấp SMTP thật.

### 4.8. Trang Hồ sơ (lần 10)

Sửa cố ý trên bản sao, chạy riêng nhóm test `accounts` (32 test).

| Đột biến | Kết quả |
|---|---|
| Bỏ yêu cầu đăng nhập | Bắt |
| Cho sửa cả vai trò (leo thang quyền) hoặc cả họ tên | Bắt |
| Không chuẩn hóa email về chữ thường | Bắt |
| Bắt buộc nhập email (không xóa được) | Bắt |
| Sửa nhầm hồ sơ của người khác | Bắt |
| Gợi ý "Thêm email" hiện cho cả người đã có email | Bắt |
| Không báo gì khi xóa email | Bắt |
| Bỏ liên kết Hồ sơ trên thanh điều hướng | Lọt lần đầu, bắt sau khi sửa test |
| Form đọc dữ liệu từ GET | Lọt lần đầu, bắt sau khi sửa test |
| Nâng giới hạn độ dài email từ 254 lên 400 | Lọt: mô hình người dùng vẫn giới hạn 254 và chặn ở bước kiểm tra dữ liệu (tương đương) |

Hai lọt thật: (1) test liên kết dùng người chưa có email, mà trang chủ của người đó cũng có nút "Thêm email" trỏ cùng địa chỉ nên khẳng định luôn đúng; đã đổi sang người đã có email và kiểm nút nhắc không xuất hiện. (2) test GET chỉ kiểm cơ sở dữ liệu không đổi, nên form đọc nhầm tham số GET (chỉ ảnh hưởng hiển thị) không bị phát hiện; đã kiểm form không ở trạng thái đã nhập dữ liệu.

### 4.9. Đặt lặp hàng tuần (lần 12)

Sửa cố ý trên bản sao, chạy riêng nhóm `bookings.test_series` (44 test).

| Đột biến | Kết quả |
|---|---|
| Các buổi cách nhau 14 ngày | Bắt |
| Hạn mức chỉ tính lượt cũ, không tính số buổi mới | Bắt |
| Hạn mức lệch một (chặn cả khi vừa đủ 5) | Bắt |
| Chỉ nêu buổi lỗi đầu tiên | Bắt |
| Chuỗi không khóa dòng tài nguyên | Bắt |
| Tối đa 4 buổi thay vì 5; cho phép chuỗi 1 buổi | Bắt |
| Số thứ tự buổi bắt đầu từ 0; số buổi của chuỗi sai | Bắt |
| Không lưu mục đích | Bắt |
| Form coi 1 buổi là chuỗi; form không hiện từng buổi lỗi | Bắt |
| Chỉ ghi nhật ký buổi đầu | Bắt |
| Chuỗi luôn chờ duyệt dù tài nguyên không cần duyệt (BR-11) | Bắt |
| Danh sách "Lượt đặt của tôi" hoặc hàng chờ duyệt không nạp trước chuỗi (số truy vấn tăng theo số buổi) | Bắt |
| Bỏ gộp lỗi chung của mọi buổi thành một thông báo | Bắt |
| Chỉ kiểm quá hạn 30 ngày ở buổi đầu | Bắt |

18 đột biến, bắt cả 18. Một đột biến định thử (hủy một buổi hủy cả chuỗi) không áp dụng được vì không có đoạn mã tương ứng; việc hủy từng buổi được kiểm bằng test hành vi.

### 4.10. Xuất lịch .ics (lần 13)

Sửa cố ý trên bản sao, chạy riêng nhóm `bookings.test_ics` (37 test). 29 đột biến: dựng file (gập dòng sai theo ký tự thay vì octet, dòng nối tiếp thiếu dấu cách, bỏ escape từng loại ký tự đặc biệt, bỏ escape xuống dòng gây chèn thuộc tính, dùng LF thay CRLF, giờ không đổi sang UTC, hoán đổi trạng thái, UID đổi theo lần xuất, liên kết hai dấu gạch chéo...) và view (không lọc theo người dùng, gồm lượt đã qua, lượt kết thúc đúng lúc xuất, chỉ lượt đã duyệt, sai thứ tự, thiếu nạp trước tài nguyên, bỏ yêu cầu đăng nhập, cho phép POST, thiếu `Cache-Control`, hiển thị inline, sai kiểu nội dung, nút luôn hiện).

27 bị bắt ngay, 2 lọt thật rồi được bắt sau khi sửa test: (1) test dùng hằng `CRLF` lấy từ chính mã nên đổi hằng trong mã thì test đổi theo; đã viết thẳng `"\r\n"` trong test. (2) chưa có ca dòng ngắn theo ký tự nhưng dài theo octet (chữ có dấu 3 byte), nên kiểm "dòng ngắn thì khỏi gập" theo ký tự không bị phát hiện; đã thêm test.

Kiểm chéo: có một test dùng thư viện `icalendar` (chỉ cài ở máy kiểm thử, không phải phụ thuộc của dự án, tự bỏ qua nếu thiếu) để đọc lại file, thấy đúng số sự kiện, tiêu đề (có dấu phẩy, chấm phẩy, gạch chéo ngược) và giờ UTC. Bộ test cũng bắt được một cảnh báo thật ở mã: một chuỗi `"\;"` viết thiếu một gạch chéo, hiện chạy đúng nhưng là lỗi cú pháp ở bản Python mới; đã sửa và chạy lại với cảnh báo bật thành lỗi.

## 5. Lỗi và sửa

**Lỗi trong mã (07/12/2026, lần 6): deadlock khi đặt đồng thời.** Test đồng thời cũ thất bại chập chờn (1 trong khoảng 13 lần chạy cả bộ). Truy nguyên cho thấy khi hai người khác nhau đặt chồng giờ đúng cùng lúc, PostgreSQL phát hiện deadlock khi kiểm ràng buộc loại trừ và hủy một giao dịch; `create_booking` chỉ dịch `IntegrityError` nên người bị hủy nhận lỗi 500 thay vì thông báo trùng lịch. Dữ liệu không bao giờ bị trùng (mỗi vòng thử đều đúng 1 lượt trong CSDL). Thử nghiệm áp lực (8 người khác nhau, đặt chồng giờ, nhiều vòng): trước khi sửa 41 lỗi trong 1.200 lượt đặt (3,4%); chỉ thêm thử lại: 14 lỗi trong 1.200; thêm khóa dòng tài nguyên (ADR-11): 0 lỗi trong 2.400. Các test thêm: 4 test xác định bằng giả lập deadlock (thử lại, báo trùng lịch thay vì lỗi, bỏ cuộc sau 3 lần, không thử lại lỗi khác), 1 test đồng thời 20 vòng, 1 test xác định rằng đặt lịch phải chờ khi dòng tài nguyên đang bị khóa. Kiểm tra ngược mục 4.5.

Một lỗ hổng trong **bộ test** được phát hiện qua kiểm tra ngược (mục 4.2) và đã bổ sung test. Mục này sẽ được cập nhật khi có lỗi thật, kèm commit sửa.

## 6. Hạn chế hiện tại

- Email tự thêm ở trang Hồ sơ không được xác nhận qua thư: người dùng có thể nhập địa chỉ của người khác và người đó sẽ nhận thư kết quả duyệt của lượt đặt kia. Chấp nhận trong phạm vi nội bộ vì thư chỉ chứa thông tin lượt đặt của chính tài khoản đó; sản phẩm thật nên có bước xác nhận bằng liên kết.
- Email (FR-08) chỉ gửi cho kết quả duyệt và từ chối, không gửi khi hủy (kể cả quản trị hủy hộ), không thử lại khi lỗi, gửi đồng bộ trong yêu cầu. Lệnh `send_test_email` đã thử với máy chủ SMTP giả (cổng đúng, cổng sai, bật TLS vào máy chủ không có TLS) và có test kiểm mật khẩu không bị in ra. Chủ dự án báo đã gửi được email thật qua Gmail tới người khác (10/12/2026; mình không tự quan sát, vì sandbox không ra được SMTP ngoài). Người dùng mẫu dùng địa chỉ `@demo.local` nên email không tới hộp thư thật.
- Xuất `.ics`: chưa mở thử bằng ứng dụng lịch thật (Google Calendar, Outlook, Apple Calendar); mới kiểm bằng thư viện `icalendar` và các test. Tiêu chí của US-11 "mở được bằng ứng dụng lịch" vì vậy chưa được xác nhận bằng tay. File là ảnh chụp lúc tải: lượt đổi trạng thái sau đó phải tải và nhập lại; không có `SEQUENCE` nên một số ứng dụng có thể bỏ qua bản cập nhật (ADR-13). Chỉ gồm lượt chờ duyệt và đã duyệt chưa kết thúc.
- Đặt lặp: mỗi buổi là một lượt đặt riêng nên phải duyệt, từ chối, hủy từng buổi và mỗi buổi được duyệt gửi một email; chưa có "duyệt hoặc hủy cả chuỗi" (hồ sơ gốc không yêu cầu). Mỗi buổi tính vào hạn mức 5 lượt nên một chuỗi 5 buổi dùng hết hạn mức. Chuỗi chỉ lặp mỗi 7 ngày, không có lặp theo tháng hay chọn nhiều thứ. Chưa kiểm tay trên trình duyệt thật.
- Nhật ký thao tác (BR-14) chỉ ghi các thao tác từ lúc có bảng `AuditLog`; các lượt đặt tạo trước đó (ví dụ dữ liệu thử trên máy) không có dòng nhật ký. Quyền "chỉ thêm" được giữ ở mức mã (`save()` và trang quản trị), còn ai có quyền truy cập trực tiếp vào cơ sở dữ liệu vẫn sửa được. Chưa kiểm tay trên trình duyệt thật.
- Giao diện mới được kiểm bằng client kiểm thử của Django, chưa kiểm tay trên trình duyệt thật (bố cục, ô ngày giờ, màu lịch).
- Test đồng thời chạy ở tầng ORM và tầng nghiệp vụ, chưa qua yêu cầu HTTP. Test đồng thời của duyệt/từ chối dựa vào lịch chạy luồng nên về lý thuyết có thể bỏ sót; đã chạy lặp 8 lần đều ổn định.
- Giao dịch khóa dòng người dùng để giữ hạn mức đúng khi đặt đồng thời chưa có test đồng thời riêng.
- Chưa đo hiệu năng (NFR-03).
- Thông báo lỗi đã được kiểm là hiển thị đúng nội dung (NFR-04), nhưng chưa có người dùng thật đọc thử.
- NFR-05: test chạy được trên máy Windows của chủ dự án (73,5 giây, so với khoảng 20 giây trên máy kiểm thử Linux). Chưa đo mức dùng RAM và chưa đo tốc độ khi dùng qua trình duyệt.

## 7. Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 07/12/2026 | Tạo báo cáo với kết quả 36 test và kiểm tra ngược cơ sở dữ liệu |
| 07/12/2026 | Cập nhật lần chạy 2 (68 test), đối chiếu lại TC-01 đến TC-07, thêm kiểm tra ngược tầng nghiệp vụ |
| 07/12/2026 | Cập nhật lần chạy 4 (170 test): TC-08, TC-09, TC-13, TC-14 đạt; thêm mục 4.4 |
| 07/12/2026 | Cập nhật lần chạy 3 (112 test), thêm mức kiểm "view" cho TC-01, 02, 05, 07; thêm kiểm tra ngược giao diện (mục 4.3) |
| 07/12/2026 | Cập nhật lần chạy 7 (221 test): nhật ký thao tác (BR-14), thêm mục 4.6 |
| 07/12/2026 | Cập nhật lần chạy 8 (239 test): email thông báo (FR-08), thêm mục 4.7 |
| 09/12/2026 | Cập nhật lần chạy 9 (246 test): lệnh kiểm tra cấu hình SMTP |
| 09/12/2026 | Cập nhật lần chạy 10 (260 test): trang Hồ sơ, thêm mục 4.8 |
| 10/12/2026 | Cập nhật lần chạy 11 (264 test): chẩn đoán gửi email |
| 10/12/2026 | Cập nhật lần chạy 12 (308 test): đặt lặp hàng tuần, TC-11 đạt, thêm mục 4.9; ghi nhận email Gmail thật do chủ dự án báo |
| 10/12/2026 | Cập nhật lần chạy 13 (345 test): xuất `.ics`, thêm mục 4.10 |
