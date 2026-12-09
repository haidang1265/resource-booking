# Khởi tạo dự án và yêu cầu

Dự án: Hệ thống đặt lịch tài nguyên chung. Phiên bản tài liệu: 0.1, ngày 06/12/2026.
Công việc 2 (user story) và 3 (phân tích yêu cầu) trong hướng dẫn.

## 1. Bối cảnh và bài toán

Một đơn vị nhỏ (giả định 30–100 người) có 3–5 phòng họp và một số thiết bị dùng chung (máy chiếu, xe). Việc đặt chỗ hiện làm qua tin nhắn hoặc bảng tính, dẫn đến:

- trùng lịch, hai nhóm cùng đến một phòng;
- không rõ ai duyệt, ai đã đặt;
- khó biết khung giờ nào còn trống.

Bối cảnh là mô phỏng. Dữ liệu là dữ liệu giả. Phản hồi người dùng sẽ lấy từ một số người dùng thử và ghi lại ở `PLAN.md`, không dựng phản hồi giả.

## 2. Mục tiêu và tiêu chí thành công

| Mã | Mục tiêu | Tiêu chí đo |
|---|---|---|
| G1 | Không bao giờ có hai lượt đặt trùng cho cùng một tài nguyên | Bộ test tự động gồm cả ca đặt đồng thời đều đạt; cơ sở dữ liệu từ chối bản ghi trùng |
| G2 | Đặt chỗ nhanh | Đặt một lượt trong tối đa 5 thao tác từ trang lịch |
| G3 | Quy trình duyệt rõ ràng | Mọi lượt đặt cần duyệt đều có trạng thái và lý do khi bị từ chối |
| G4 | Phân quyền đúng | Ca kiểm thử quyền đều đạt, kể cả khi gọi trực tiếp đường dẫn không qua giao diện |
| G5 | Truy vết được | Mọi thay đổi trạng thái đều có nhật ký: ai, lúc nào, trước và sau |

## 3. Người dùng và quyền

| Vai trò | Được làm | Không được |
|---|---|---|
| Nhân viên | Xem lịch; tạo và hủy lượt đặt của mình; xem lượt đặt của mình | Sửa hoặc hủy lượt của người khác; duyệt |
| Người duyệt | Mọi quyền của nhân viên; duyệt hoặc từ chối lượt đặt của tài nguyên mình phụ trách | Quản lý danh mục tài nguyên, người dùng |
| Quản trị | Mọi quyền; quản lý tài nguyên, giờ mở cửa, người dùng; xem nhật ký | Không có hạn chế nghiệp vụ |

## 4. Phạm vi

**Trong phạm vi (bắt buộc):** đăng nhập và phân quyền; danh mục tài nguyên và giờ mở cửa; xem lịch tuần; đặt, duyệt hoặc từ chối, hủy; chống trùng lịch; nhật ký thao tác; thông báo email.

**Làm nếu còn thời gian:** đặt lặp hàng tuần; xuất lịch `.ics`; báo cáo tỷ lệ sử dụng.

**Ngoài phạm vi:** thanh toán; ứng dụng di động; đồng bộ hai chiều với lịch bên ngoài; check-in bằng QR; tích hợp đăng nhập một lần của tổ chức.

## 5. User story

Mức ưu tiên: **M** phải có, **S** nên có, **C** có thể có.

| Mã | Ưu tiên | User story | Tiêu chí chấp nhận |
|---|---|---|---|
| US-01 | M | Là người dùng, tôi muốn đăng nhập để dùng hệ thống theo đúng quyền của tôi | Đăng nhập đúng được vào; sai bị từ chối; chưa đăng nhập không xem được lịch |
| US-02 | M | Là quản trị, tôi muốn quản lý tài nguyên và giờ mở cửa để người dùng chỉ đặt được khung giờ hợp lệ | Thêm, sửa, tạm ngưng tài nguyên; đặt ngoài giờ mở cửa bị từ chối |
| US-03 | M | Là nhân viên, tôi muốn xem lịch tuần của một tài nguyên để chọn khung giờ trống | Lịch hiển thị đúng các lượt đang chờ duyệt và đã duyệt; lượt đã hủy, bị từ chối không chiếm chỗ |
| US-04 | M | Là nhân viên, tôi muốn đặt tài nguyên cho một khung giờ để chắc chắn có chỗ | Đặt khung trống hợp lệ thành công và hiện trong lịch của tôi |
| US-05 | M | Là hệ thống, phải từ chối lượt đặt trùng giờ để không ai bị mất chỗ | Đặt chồng một phần hoặc toàn phần bị từ chối kèm khung giờ bị trùng; đặt liền kề được chấp nhận |
| US-06 | M | Là người duyệt, tôi muốn duyệt hoặc từ chối kèm lý do | Từ chối bắt buộc có lý do; người đặt thấy trạng thái và lý do |
| US-07 | M | Là nhân viên, tôi muốn hủy lượt đặt của mình để nhả chỗ | Hủy được trước giờ bắt đầu; khung giờ vừa hủy đặt lại được ngay |
| US-08 | M | Là quản trị, tôi muốn xem nhật ký thao tác để truy vết | Mỗi thay đổi trạng thái có một dòng nhật ký với người thực hiện và thời điểm |
| US-09 | S | Là nhân viên, tôi muốn nhận email khi lượt đặt được duyệt hoặc bị từ chối | Email được gửi, nội dung nêu tài nguyên, khung giờ, kết quả. Người dùng tự thêm, sửa hoặc xóa email của mình ở trang Hồ sơ; không có email thì không nhận thư (bổ sung 09/12/2026 theo góp ý của chủ dự án) |
| US-10 | S | Là nhân viên, tôi muốn đặt lặp hàng tuần để khỏi nhập lại | Chọn số buổi từ 2 đến 5; mỗi buổi được kiểm tra riêng; nếu có buổi không hợp lệ thì không buổi nào được tạo và thông báo liệt kê từng buổi lỗi (BR-12, BR-17) |
| US-11 | S | Là nhân viên, tôi muốn xuất lịch của mình ra file `.ics` | File mở được bằng ứng dụng lịch, đúng giờ theo múi giờ Việt Nam |
| US-12 | C | Là quản trị, tôi muốn xem báo cáo tỷ lệ sử dụng theo tài nguyên | Bảng tổng hợp giờ đã đặt trên giờ mở cửa theo tuần |

## 6. Luồng sử dụng chính

1. Nhân viên đăng nhập, chọn tài nguyên, xem lịch tuần.
2. Chọn khung giờ trống, nhập mục đích, gửi.
3. Hệ thống kiểm tra các quy tắc (mục 7). Nếu hợp lệ, tạo lượt đặt: `chờ duyệt`, hoặc `đã duyệt` nếu tài nguyên không cần duyệt.
4. Người duyệt nhận thông báo, duyệt hoặc từ chối kèm lý do.
5. Người đặt nhận email và thấy trạng thái cập nhật.
6. Người đặt có thể hủy trước giờ bắt đầu; khung giờ được nhả.

Luồng lỗi để demo: đặt trùng khung giờ, hệ thống từ chối và nêu rõ khung giờ bị trùng.

## 7. Quy tắc nghiệp vụ

Các giá trị cụ thể là mặc định, cấu hình được; đổi giá trị phải ghi vào mục thay đổi.

| Mã | Quy tắc |
|---|---|
| BR-01 | Khoảng thời gian của một lượt đặt là **nửa mở** `[bắt đầu, kết thúc)`. Đặt liền kề không bị coi là trùng |
| BR-02 | Hai lượt trùng nhau khi cùng tài nguyên và `bắt đầu < kết thúc của lượt kia` và `kết thúc > bắt đầu của lượt kia` |
| BR-03 | Chỉ lượt ở trạng thái `chờ duyệt` hoặc `đã duyệt` chiếm chỗ. Lượt `từ chối` và `đã hủy` không chiếm chỗ |
| BR-04 | Chỉ đặt trong giờ mở cửa của tài nguyên; mặc định 08:00–18:00, thứ Hai đến thứ Sáu |
| BR-05 | Bước thời gian 15 phút; thời lượng tối thiểu 30 phút, tối đa 4 giờ |
| BR-06 | Không đặt vào quá khứ; chỉ đặt trước tối đa 30 ngày |
| BR-07 | Mỗi người tối đa 5 lượt đang hoạt động (`chờ duyệt` hoặc `đã duyệt`, chưa diễn ra) |
| BR-08 | Chỉ hủy được trước giờ bắt đầu; chỉ người đặt hoặc quản trị được hủy |
| BR-09 | Chuyển trạng thái hợp lệ: `chờ duyệt → đã duyệt`, `chờ duyệt → từ chối`, `chờ duyệt → đã hủy`, `đã duyệt → đã hủy`. Mọi chuyển khác bị cấm |
| BR-10 | Từ chối bắt buộc có lý do |
| BR-11 | Tài nguyên có thể đặt cờ tự duyệt; lượt đặt vào đó vào thẳng `đã duyệt` |
| BR-12 | Đặt lặp: kiểm tra từng buổi; nếu có buổi không hợp lệ (trùng lịch, ngoài giờ, quá 30 ngày...) thì từ chối cả chuỗi và liệt kê các buổi lỗi kèm lý do. Quyết định này chốt để đơn giản hóa. Làm xong ngày 10/12/2026 |
| BR-13 | Thời gian lưu theo UTC; hiển thị và nhập theo giờ Việt Nam (Asia/Ho_Chi_Minh) |
| BR-14 | Mọi thay đổi trạng thái được ghi nhật ký |
| BR-15 | Không ai được tự duyệt lượt đặt của chính mình (kể cả quản trị). Thêm ngày 07/12/2026, xem sổ thay đổi trong `PLAN.md` |
| BR-16 | Chỉ duyệt được lượt chưa đến giờ bắt đầu; từ chối thì không giới hạn. Người duyệt chỉ xử lý tài nguyên mình được gán; quản trị xử lý mọi tài nguyên. Thêm ngày 07/12/2026 |
| BR-17 | Chuỗi đặt lặp có từ 2 đến 5 buổi (`BOOKING_MAX_SERIES`), mỗi buổi cách buổi trước đúng 7 ngày, cùng giờ địa phương và cùng thứ. Mỗi buổi là một lượt đặt riêng, tính vào hạn mức BR-07 và chịu mọi quy tắc khác; được duyệt, từ chối, hủy từng buổi một. Thêm ngày 10/12/2026 |

## 8. Yêu cầu chức năng và phi chức năng

### Chức năng

| Mã | Yêu cầu | Liên quan |
|---|---|---|
| FR-01 | Đăng nhập, đăng xuất, phân ba vai trò | US-01 |
| FR-02 | CRUD tài nguyên, giờ mở cửa, cờ cần duyệt, người duyệt phụ trách | US-02 |
| FR-03 | Trang lịch tuần theo tài nguyên | US-03 |
| FR-04 | Tạo lượt đặt, kiểm tra BR-01 đến BR-07 | US-04, US-05 |
| FR-05 | Duyệt, từ chối, hủy theo BR-08 đến BR-11 | US-06, US-07 |
| FR-06 | Trang "lượt đặt của tôi" | US-04, US-07 |
| FR-07 | Nhật ký thao tác cho quản trị | US-08 |
| FR-08 | Gửi email khi duyệt hoặc từ chối | US-09 |
| FR-09 | Đặt lặp; xuất `.ics` | US-10, US-11 |

### Phi chức năng

| Mã | Yêu cầu | Cách kiểm |
|---|---|---|
| NFR-01 | Đúng đắn: không có hai lượt đặt trùng, kể cả đồng thời | Test tự động đồng thời; ràng buộc ở cơ sở dữ liệu |
| NFR-02 | Bảo mật: mật khẩu băm; kiểm quyền ở máy chủ; không có bí mật trong repo | Ca kiểm thử quyền; rà soát repo trước khi nộp |
| NFR-03 | Hiệu năng: tải lịch một tuần của một tài nguyên dưới 1 giây với khoảng 5.000 lượt đặt mẫu | Đo trên dữ liệu mẫu, ghi vào `TEST-REPORT.md` |
| NFR-04 | Dễ dùng: thông báo lỗi nêu rõ lý do và cách sửa | Duyệt tay các thông báo lỗi chính |
| NFR-05 | Chạy được trên máy RAM 4GB: không dùng Docker Desktop, không cần bước build giao diện | Chạy thử trên máy chủ dự án |
| NFR-06 | Dữ liệu thử là dữ liệu giả, có script tạo lại | Script `seed` trong repo |

## 9. Ràng buộc và giả định

- Một người thực hiện, khoảng 4 tuần, khoảng 15–20 giờ mỗi tuần (giả định; cập nhật ở `PLAN.md` theo thực tế).
- Máy phát triển cấu hình thấp (i5-8500, RAM 4GB).
- Stack: Python, Django, PostgreSQL (xem `ARCHITECTURE.md`).
- Chưa biết ngày thi, kênh nộp và thời lượng thuyết trình; sẽ cập nhật khi có thông báo.

## 10. Truy vết tiêu chí nghiệm thu

Mã ca kiểm thử (TC) dùng chung với `TEST-REPORT.md` sau này.

| Ca | Mô tả | Kết quả mong đợi | Liên quan |
|---|---|---|---|
| TC-01 | Đặt trong khung trống, trong giờ mở cửa | Thành công | US-04 |
| TC-02 | Đặt chồng một phần với lượt đã duyệt | Từ chối, nêu rõ khung giờ trùng | US-05, BR-02 |
| TC-03 | Đặt liền kề, kết thúc đúng lúc lượt kia bắt đầu | Thành công | BR-01 |
| TC-04 | Hai yêu cầu đặt cùng khung giờ gần như đồng thời | Đúng một yêu cầu thành công | NFR-01 |
| TC-05 | Đặt ngoài giờ mở cửa | Từ chối | BR-04 |
| TC-06 | Đặt vào quá khứ, hoặc quá 30 ngày | Từ chối | BR-06 |
| TC-07 | Vượt thời lượng tối đa hoặc hạn mức 5 lượt | Từ chối | BR-05, BR-07 |
| TC-08 | Nhân viên gọi trực tiếp đường dẫn duyệt | Bị cấm (403) | US-06, NFR-02 |
| TC-09 | Nhân viên hủy lượt của người khác | Bị cấm (403) | BR-08 |
| TC-10 | Hủy rồi đặt lại đúng khung giờ vừa nhả | Thành công | US-07 |
| TC-11 | Đặt lặp có một lần trùng | Từ chối cả chuỗi, liệt kê lần trùng | BR-12 |
| TC-12 | Đặt vắt qua nửa đêm UTC, cuối tháng | Giờ lưu và hiển thị đúng | BR-13 |
| TC-13 | Chuyển trạng thái không hợp lệ (ví dụ từ chối rồi duyệt) | Bị từ chối | BR-09 |
| TC-14 | Từ chối không có lý do | Bị từ chối | BR-10 |

Tiêu chí nghiệm thu chung: tất cả US ưu tiên M đạt; TC-01 đến TC-10 và TC-12 đến TC-14 đạt; TC-11 đạt nếu đã làm US-10. Hạn chế còn lại được ghi trung thực ở `RELEASE.md`.

## 11. Câu hỏi mở

- Ngày thi, kênh và định dạng nộp, thời lượng thuyết trình.
- Mốc bắt đầu chính thức của 4 tuần.
- Có yêu cầu triển khai lên máy chủ công khai hay chỉ cần hướng dẫn chạy.

## 12. Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 06/12/2026 | Tạo tài liệu bản 0.1 |
