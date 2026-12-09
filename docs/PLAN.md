# Kế hoạch và theo dõi

Dự án: Hệ thống đặt lịch tài nguyên chung. Công việc 5 (lập kế hoạch, quản lý dự án) và 6 (quản lý hồ sơ).

Ngày bắt đầu thực tế: **06/12/2026** (commit đầu tiên). Các mốc ngày dưới đây là **dự kiến**, tính 4 tuần từ ngày bắt đầu; sẽ điều chỉnh khi có lịch thi chính thức và ghi vào mục 7.

## 1. Cách tự tổ chức công việc

- Dự án cá nhân, không có phân vai nhóm.
- Làm theo vòng ngắn: mỗi tuần có mục tiêu, đầu ra và mốc tự kiểm tra. Cuối tuần gắn tag Git và ghi nhật ký tuần (mục 6).
- Backlog nằm trong bảng mục 2. Trạng thái cập nhật cùng commit liên quan.
- Phản hồi: nhờ 2–3 người dùng thử vào tuần 3, ghi lại nguyên văn nhận xét và quyết định xử lý. Chưa có phản hồi nào tính đến ngày 06/12/2026.
- Quỹ thời gian giả định: khoảng 15–20 giờ mỗi tuần. Cần xác nhận và sửa theo thực tế.
- Việc có hỗ trợ của Claude được đánh dấu bằng dòng `Co-Authored-By` trong commit và liệt kê ở `README.md`.

## 2. WBS và backlog

Ước lượng bằng giờ. "CV" là số thứ tự công việc (1 đến 10) trong hướng dẫn báo cáo. Trạng thái: Xong, Đang làm, Chưa.

### Tuần 1: khởi động và thiết kế (khoảng 16 giờ)

| ID | Công việc | CV | Giờ | Phụ thuộc | Trạng thái (06/12/2026) |
|---|---|---|---|---|---|
| W1-01 | Brainstorm, chọn đề tài, ghi `IDEAS.md` | 1 | 2 | | Xong |
| W1-02 | User story, yêu cầu, quy tắc nghiệp vụ, ca kiểm thử (`PROJECT.md`) | 2, 3 | 3 | W1-01 | Xong (bản 0.1) |
| W1-03 | Kế hoạch, rủi ro, quy ước Git (`PLAN.md`, `RISKS.md`) | 5, 6 | 2 | W1-02 | Xong (bản 0.1) |
| W1-04 | Thiết kế kiến trúc, dữ liệu, giao diện, API (`ARCHITECTURE.md`) | 4 | 3 | W1-02 | Xong (bản 0.1) |
| W1-05 | Khởi tạo repo và khung Django | 6, 7 | 2 | W1-04 | Xong (06/12/2026, mới chạy `manage.py check`) |
| W1-06 | Cài môi trường trên máy cá nhân (Python, PostgreSQL, VS Code), chạy được khung | 7 | 2 | W1-05 | Xong (07/12/2026: cài xong, test 170 đạt trên Windows, chạy thử đặt và duyệt trên trình duyệt) |
| W1-07 | Mô hình người dùng, đăng nhập, ba vai trò, script dữ liệu mẫu | 7 | 3 | W1-06 | Xong (07/12/2026, 15 test đạt trên PostgreSQL 16) |
| W1-08 | Đẩy repo lên GitHub, xác nhận người chấm truy cập được | 6 | 0,5 | | Một phần: đã đẩy lên GitHub (07/12/2026); còn xác nhận quyền truy cập cho người chấm |

### Tuần 2: luồng cốt lõi chạy trọn (khoảng 18 giờ)

| ID | Công việc | CV | Giờ | Phụ thuộc |
|---|---|---|---|---|
| W2-01 | Model tài nguyên, giờ mở cửa, lượt đặt; migration; ràng buộc loại trừ (xong sớm ngày 07/12/2026) | 7 | 4 | W1-07 |
| W2-02 | Quản lý tài nguyên qua trang quản trị (xong 07/12/2026) | 7 | 2 | W2-01 |
| W2-03 | Trang lịch tuần theo tài nguyên (xong 07/12/2026, có test; chưa xem trên trình duyệt thật) | 7 | 4 | W2-01 |
| W2-04 | Tạo lượt đặt, kiểm tra BR-01 đến BR-07, thông báo lỗi dễ hiểu (tầng nghiệp vụ và form đặt xong 07/12/2026) | 7 | 4 | W2-01 |
| W2-05 | Test TC-01 đến TC-07 và test đồng thời TC-04 (đã có ở tầng nghiệp vụ; TC-01, 02, 05, 07 đã kiểm qua view ngày 07/12/2026; còn kiểm tay trên trình duyệt) | 8 | 4 | W2-04 |

### Tuần 3: hoàn thiện nghiệp vụ và kiểm thử (khoảng 20 giờ)

| ID | Công việc | CV | Giờ | Phụ thuộc |
|---|---|---|---|---|
| W3-01 | Duyệt, từ chối, hủy; máy trạng thái BR-09 (xong 07/12/2026, làm sớm) | 7 | 4 | W2-04 |
| W3-02 | Kiểm thử quyền TC-08, TC-09, TC-13, TC-14 (xong 07/12/2026 qua nghiệp vụ và view; còn kiểm tay) | 8 | 3 | W3-01 |
| W3-03 | Nhật ký thao tác, trang xem nhật ký cho quản trị (xong 07/12/2026, làm sớm) | 7 | 2 | W3-01 |
| W3-04 | Email thông báo duyệt hoặc từ chối (xong 07/12/2026, làm sớm; chủ dự án báo đã gửi được qua Gmail thật 10/12/2026) | 7 | 3 | W3-01 |
| W3-05 | Đặt lặp hàng tuần (xong 10/12/2026, làm sớm) | 7 | 4 | W3-01 |
| W3-06 | Xuất `.ics` (xong 10/12/2026, làm sớm; chưa mở thử bằng ứng dụng lịch thật) | 7 | 2 | W3-01 |
| W3-07 | Cho 2–3 người dùng thử, ghi phản hồi; sửa lỗi | 8 | 2 | W3-01 |

### Tuần 4: nghiệm thu, bàn giao, báo cáo (khoảng 18 giờ)

| ID | Công việc | CV | Giờ | Phụ thuộc |
|---|---|---|---|---|
| W4-01 | Nghiệm thu theo `PROJECT.md` mục 10, ghi `TEST-REPORT.md` | 9 | 3 | W3-xx |
| W4-02 | Đóng gói, tag bản phát hành, `RELEASE.md`, hoàn thiện README | 9 | 2 | W4-01 |
| W4-03 | Triển khai hoặc chuẩn bị hướng dẫn chạy; kịch bản và bản dự phòng demo | 9 | 3 | W4-02 |
| W4-04 | Viết báo cáo 20–30 trang | 10 | 6 | W4-01 |
| W4-05 | Làm slide, diễn tập demo và hỏi đáp | 10 | 3 | W4-04 |
| W4-06 | Đệm cho lỗi và việc trượt từ các tuần trước | | 1 | |

Tổng ước lượng: khoảng 72 giờ. **Đóng băng tính năng** vào giữa tuần 4 (dự kiến 29/12/2026); sau mốc này chỉ sửa lỗi và hoàn thiện hồ sơ.

Nếu trượt tiến độ, cắt theo thứ tự: báo cáo sử dụng (US-12), xuất `.ics` (US-11), đặt lặp (US-10), email (US-09). Không cắt các mục ưu tiên M.

## 3. Lịch 4 tuần

| Tuần | Mục tiêu tự đặt | Đầu ra dự kiến | Thời lượng, phụ thuộc | Kết quả thực tế và điều chỉnh |
|---|---|---|---|---|
| 1 (06–12/12) | Chốt đề tài, yêu cầu, thiết kế, kế hoạch; khung Django chạy; đăng nhập và vai trò | `IDEAS`, `PROJECT`, `PLAN`, `RISKS`, `ARCHITECTURE`; repo có khung chạy | 16 giờ; cần cài môi trường | Đang thực hiện. Đã xong hồ sơ bản 0.1, khung Django, đăng nhập và vai trò, dữ liệu mẫu, đẩy repo lên GitHub; làm sớm W2-01. Còn W1-06 (cài môi trường trên máy chủ dự án) và xác nhận quyền truy cập cho người chấm |
| 2 (13–19/12) | Luồng đặt lịch cốt lõi chạy trọn, chống trùng | Mô hình dữ liệu, trang lịch, đặt chỗ, test TC-01..07 | 18 giờ; phụ thuộc W1-07 | Chưa đến hạn |
| 3 (20–26/12) | Duyệt, hủy, phân quyền, nhật ký, email; thêm đặt lặp và `.ics` nếu kịp | Test TC-08..14, phản hồi người dùng thử | 20 giờ; phụ thuộc W2 | Chưa đến hạn |
| 4 (27/12–02/01) | Nghiệm thu, bàn giao, báo cáo, diễn tập | Tag bản phát hành, `TEST-REPORT`, `RELEASE`, báo cáo, slide, demo | 18 giờ; phụ thuộc W3 | Chưa đến hạn |
| Ngày thi (chưa công bố) | Nộp, thuyết trình, demo | Repo và tag chốt, hồ sơ, báo cáo, slide, link demo hoặc hướng dẫn chạy | Theo lịch thi | Chưa có thông báo |

Mốc tự kiểm tra:

- Cuối tuần 1: chạy được khung, đăng nhập đúng ba vai trò.
- Cuối tuần 2: demo được luồng đặt, trùng và từ chối. Nếu chưa đạt, cắt các mục S và C ngay.
- Cuối tuần 3: mọi ca TC ưu tiên M đạt.
- Giữa tuần 4: đóng băng tính năng.

## 4. Quy ước Git

- Nhánh `main` luôn chạy được. Việc mới làm trên nhánh `feat/<tên>`, `fix/<tên>`, `docs/<tên>` rồi gộp vào `main`.
- Thông điệp commit: `<loại>: <việc đã làm>`, loại gồm `feat`, `fix`, `test`, `docs`, `chore`, `refactor`. Nêu việc cụ thể, không ghi chung chung như "update".
- Mỗi commit là một thay đổi có ý nghĩa. Không đặt số commit tối thiểu và không tạo commit vụn.
- Tag cuối mỗi tuần: `v0.1-tuan1`, `v0.2-tuan2`, `v0.3-tuan3`; bản chốt thuyết trình: `v1.0`.
- Không sửa lịch sử đã đẩy, không đổi ngày commit, không dựng commit hồi tố.
- Không đưa mật khẩu, khóa, dữ liệu thật vào repo. Cấu hình nhạy cảm đặt trong `.env` (đã chặn bởi `.gitignore`); `.env.example` chỉ chứa giá trị mẫu.

## 5. Cấu trúc hồ sơ

| Tệp | Nội dung |
|---|---|
| `README.md` | Tổng quan, cách cài và chạy, phần tự làm, công cụ đã dùng |
| `docs/IDEAS.md` | Ý tưởng và lý do chọn đề tài |
| `docs/PROJECT.md` | Mục tiêu, phạm vi, user story, yêu cầu, quy tắc, ca kiểm thử |
| `docs/PLAN.md` | Tệp này: kế hoạch, theo dõi, quy ước, thay đổi |
| `docs/RISKS.md` | Sổ rủi ro |
| `docs/ARCHITECTURE.md` | Kiến trúc, dữ liệu, giao diện, quyết định thiết kế |
| `docs/TEST-REPORT.md` | Ca kiểm thử và kết quả (tạo khi có kết quả thật) |
| `docs/RELEASE.md` | Phiên bản chốt, cách chạy, đạt hoặc chưa đạt, lỗi còn lại (tạo ở tuần 4) |

## 6. Nhật ký theo dõi tiến độ

| Ngày | Đã làm | Vấn đề, quyết định |
|---|---|---|
| 06/12/2026 | Chọn đề tài; viết `IDEAS`, `PROJECT`, `PLAN`, `RISKS`, `ARCHITECTURE` bản 0.1; khởi tạo repo cục bộ; dựng khung Django và mô hình người dùng có vai trò | GitHub chưa được liên kết nên repo mới ở dạng cục bộ (rủi ro R-07). Chốt stack Python, Django, PostgreSQL vì máy RAM 4GB (ADR-01). Chưa có PostgreSQL trong môi trường dựng khung nên migration chưa chạy thử trên cơ sở dữ liệu thật |
| 07/12/2026 | Chủ dự án tự đẩy repo lên GitHub bằng file bundle. Làm đăng nhập, ba vai trò, seed; làm sớm mô hình tài nguyên, lượt đặt và ràng buộc chống trùng; dựng PostgreSQL 16 thử nghiệm để chạy 36 test; viết `TEST-REPORT.md` | Lần đẩy đầu bị từ chối vì repo đích đã có dự án khác; chuyển sang repo mới (rủi ro R-07 đã xử lý). Kiểm tra ngược: gỡ ràng buộc thì 8 luồng đặt cùng lúc đều thành công, chứng tỏ test đồng thời bắt được lỗi. Mới kiểm trên Linux, chưa trên máy Windows của chủ dự án (R-13) |
| 07/12/2026 (lần 2) | Chủ dự án gộp bản cập nhật vào repo thành công (15 commit). Làm quản lý tài nguyên qua trang quản trị, lệnh `seed_resources`, tầng nghiệp vụ `bookings/services.py` với các quy tắc BR-01 đến BR-07, BR-11; 68 test đạt | Kiểm tra ngược 5 đột biến: 4 bị test bắt ngay, 1 lọt (bỏ kiểm tra trước trùng lịch) vì lỗi vẫn được dịch từ ràng buộc cơ sở dữ liệu; đã thêm test thứ tự báo lỗi nên đột biến này bị bắt. Chưa có giao diện lịch và đặt chỗ |
| 07/12/2026 (lần 3) | Làm giao diện: danh sách tài nguyên, lịch tuần (`bookings/calendar.py`), form đặt chỗ, trang lượt đặt của tôi; 112 test đạt | Test đầu tiên của lịch bị sai vì chú thích màu cũng chứa chữ "Của bạn" nên khẳng định "không có" thất bại và khẳng định "có" đúng một cách vô nghĩa; đã sửa để kiểm nhãn trong ô. Kiểm tra ngược 11 đột biến ở lịch và view: bắt được cả 11. Chưa xem giao diện trên trình duyệt thật, chưa có duyệt, từ chối, hủy |
| 07/12/2026 (lần 4) | Làm duyệt, từ chối, hủy: `approve_booking`, `reject_booking`, `cancel_booking`, bảng chuyển trạng thái, hàng chờ duyệt, nút hủy; 170 test đạt | Kiểm tra ngược 18 đột biến: lần đầu lọt 1 (thứ tự hàng chờ chỉ được thử bằng tài khoản quản trị), đã thêm test và đột biến này bị bắt. Test đồng thời duyệt/từ chối cùng lúc chạy lặp 8 lần đều ổn định. Chưa ghi nhật ký thao tác (BR-14), chưa email, chưa kiểm tay trên trình duyệt |
| 07/12/2026 (lần 5) | Chủ dự án chạy thử tay trên Windows: đặt phòng, duyệt, xem lịch đều đúng (ảnh chụp). Sửa thông báo duyệt dùng họ tên, đổi màu ô lịch cho dễ phân biệt; 172 test đạt | Hai lỗi nhỏ về giao diện chỉ thấy khi nhìn bằng mắt, test tự động không bắt được. Còn thiếu thử tay: từ chối, hủy, đặt trùng |
| 07/12/2026 (lần 6) | Làm lại giao diện theo hệ thống thiết kế mới (CSS riêng, font Be Vietnam Pro, thẻ tài nguyên, lịch gộp khối, trang chủ có lượt đặt tiếp theo); chụp ảnh các trang vào `docs/screenshots`; 196 test đạt | Tìm ra lỗi thật: đặt đồng thời bởi nhiều người khác nhau gây deadlock ở PostgreSQL và lỗi 500 (3,4% lượt đặt trong thử nghiệm áp lực). Test đồng thời cũ từng thất bại chập chờn và đã không bị bỏ qua. Sửa bằng khóa tài nguyên và thử lại; 0 lỗi trong 2.400 lượt đặt áp lực sau khi sửa |
| 07/12/2026 (lần 7) | Làm nhật ký thao tác (W3-03, BR-14): bảng `AuditLog`, ghi trong cùng giao dịch khi tạo, duyệt, từ chối, hủy; trang `/bookings/audit/` cho quản trị có lọc và phân trang; 221 test đạt | Thêm nhật ký làm một test đồng thời cũ hỏng vì khóa ngoại `PROTECT` (test xóa lượt đặt giữa các vòng); đã sửa test, không nới khóa ngoại. Kiểm tra ngược 12 đột biến: 10 bị bắt, 2 lọt đều là đột biến tương đương (xem TEST-REPORT 4.6) |
| 07/12/2026 (lần 8) | Làm email thông báo duyệt hoặc từ chối (W3-04, FR-08): `notifications.py`, gửi sau commit, kèm lý do và liên kết; 239 test đạt | Thử thật qua một máy chủ SMTP giả: email tiếng Việt tới đúng người, nội dung đúng; khi SMTP không chạy, việc duyệt vẫn thành công và lỗi được ghi log. Kiểm tra ngược 14 đột biến: lần đầu lọt 1 thật (gửi nhầm cho người duyệt vì test dùng người duyệt không có email), đã bổ sung; 2 lọt còn lại là tương đương. Chưa thử với nhà cung cấp SMTP thật |
| 09/12/2026 (lần 9) | Chủ dự án muốn gửi email thật: thêm lệnh `send_test_email`, hướng dẫn Gmail trong README, sửa `.env.example`; 246 test đạt | Tìm ra lỗi trong chính ví dụ của mình: `.env.example` ghi chú thích cùng dòng với `EMAIL_USE_TLS=true`, mà bộ đọc `.env` đưa cả chú thích vào giá trị nên TLS sẽ tắt âm thầm và Gmail từ chối. Đã sửa ví dụ. Thử bằng SMTP giả, chưa thử Gmail thật (cần tài khoản của chủ dự án) |
| 09/12/2026 (lần 10) | Theo góp ý của chủ dự án: trang Hồ sơ cho người dùng tự thêm, sửa, xóa email nhận thông báo (thay vì chỉ quản trị sửa); liên kết trên thanh điều hướng, nhắc ở trang chủ khi chưa có email; 260 test đạt | Kiểm tra ngược 11 đột biến: 2 lọt thật (test liên kết bị che bởi nút Thêm email cùng địa chỉ; test GET chưa kiểm form), đã sửa test; 1 lọt tương đương. Không xác nhận email qua thư, ghi là hạn chế |
| 10/12/2026 (lần 11) | Chủ dự án cài Gmail thật trên Windows, gặp lỗi: lệnh `send_test_email` chỉ báo tên lỗi `SMTPServerDisconnected` nên không đoán được nguyên nhân (ngắt kết nối, quá thời gian chờ, hay tên máy lạ). Cho lệnh in nguyên văn lỗi, tên máy chào và trạng thái mật khẩu; log lỗi gửi thư nêu máy chủ và cổng; 264 test đạt | Đã loại trừ qua thử tay của chủ dự án: mạng, IPv4 và IPv6, TLS tới Gmail đều đạt; cấu hình `.env` đúng. Nguyên nhân chưa xác định, chờ kết quả chạy lệnh mới trên máy Windows |
| 10/12/2026 (lần 12) | Chủ dự án báo đã gửi được email thật tới người khác (lỗi trước đó là nhập sai địa chỉ trong `.env`). Làm đặt lặp hàng tuần (W3-05, US-10, TC-11): chọn 2 đến 5 buổi, tất cả hoặc không buổi nào, liệt kê từng buổi lỗi; 308 test đạt | Kiểm tra ngược 18 đột biến, bắt cả 18. Test đồng thời: chuỗi đua với lượt đặt đơn và 4 chuỗi giống hệt nhau, mỗi tình huống 12 vòng, luôn đúng một bên thắng trọn vẹn. Hạn chế đã ghi: duyệt và hủy từng buổi, không có thao tác theo cả chuỗi |
| 10/12/2026 (lần 13) | Làm xuất lịch `.ics` (W3-06, US-11): file iCalendar gồm lượt chờ duyệt (dự kiến) và đã duyệt chưa kết thúc của chính người dùng, nút tải ở Lượt đặt của tôi; 345 test đạt | Kiểm tra ngược 29 đột biến: 2 lọt thật vì lỗ hổng của test (hằng `CRLF` lấy từ mã; thiếu ca dòng ngắn theo ký tự nhưng dài theo byte), đã bổ sung. Bắt được một chuỗi escape sai trong mã nhờ chạy với cảnh báo thành lỗi. Chưa mở thử bằng Google Calendar hay Outlook, cần chủ dự án thử tay |

## 7. Sổ quản lý thay đổi

| Ngày | Thay đổi | Lý do | Ảnh hưởng |
|---|---|---|---|
| 06/12/2026 | Bản kế hoạch đầu tiên | | |
| 07/12/2026 | Đăng nhập bằng tên đăng nhập, không dùng email | Dùng sẵn trường `username` của Django để đỡ tốn công | Không ảnh hưởng yêu cầu; email vẫn lưu cho thông báo |
| 07/12/2026 | Hoãn mô hình `BookingSeries` (đặt lặp) sang W3-05 | Đặt lặp thuộc mức S, chưa cần cho luồng cốt lõi | Booking hiện chưa có trường `series`; sẽ thêm bằng migration khi làm US-10 (đã làm ngày 10/12/2026, migration 0003) |
| 07/12/2026 | Làm sớm W2-01 trong tuần 1 | Phần đăng nhập xong sớm nên còn thời gian | Tuần 2 còn W2-02 đến W2-05 |
| 07/12/2026 | Trang quản trị Django chỉ cho xem lượt đặt, không thêm hoặc sửa | Tránh vượt qua quy tắc nghiệp vụ ở `services.py` | Tạo, duyệt, hủy sẽ làm bằng giao diện riêng (W2-03, W2-04, W3-01) |
| 07/12/2026 | Tham số đặt lịch (bước 15 phút, 30–240 phút, trước 30 ngày, tối đa 5 lượt) đưa vào `settings.py` | Cho phép đổi giá trị mà không sửa mã nghiệp vụ | Đổi giá trị phải ghi vào sổ này và `PROJECT.md` mục 7 |
| 07/12/2026 | Thêm BR-15 (không tự duyệt lượt của mình) và BR-16 (chỉ duyệt trước giờ bắt đầu; người duyệt chỉ xử lý tài nguyên được gán) | Hồ sơ gốc chưa nói rõ; tự duyệt làm mất ý nghĩa của bước duyệt, duyệt lượt đã qua giờ vô nghĩa | Nếu cơ quan nhỏ chỉ có một người duyệt kiêm đặt phòng thì người đó cần người khác (hoặc quản trị khác) duyệt hộ; có thể nới lại nếu bạn muốn |
| 09/12/2026 | Bổ sung tiêu chí chấp nhận cho US-09: người dùng tự quản lý email ở trang Hồ sơ. Lý do: góp ý của chủ dự án, cách này đúng ý nhận thông báo nếu muốn hơn là để quản trị nhập hộ |
