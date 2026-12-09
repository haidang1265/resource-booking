# Sổ rủi ro

Ngày lập: 06/12/2026. Mức khả năng (K) và tác động (T): Thấp, Vừa, Cao. Rà soát lại cuối mỗi tuần và ghi ở `PLAN.md`.

| ID | Rủi ro | K | T | Dấu hiệu | Ứng phó | Trạng thái |
|---|---|---|---|---|---|---|
| R-01 | Thiếu thời gian vì còn nhiều việc khác, trượt tiến độ | Cao | Cao | Cuối tuần 2 chưa có luồng đặt chạy trọn | Time-box từng việc; cắt mục S, C theo thứ tự ở `PLAN.md`; luôn ưu tiên luồng cốt lõi | Đang theo dõi |
| R-02 | Lỗi đặt đồng thời làm trùng lịch | Vừa | Cao | Test đồng thời thỉnh thoảng thất bại; chỉ kiểm trùng ở tầng ứng dụng | Ràng buộc loại trừ ở PostgreSQL (ADR-03); test tự động nhiều luồng; bắt lỗi và báo người dùng dễ hiểu | Đã giảm thiểu ở tầng cơ sở dữ liệu: test đồng thời đạt ngày 07/12/2026; còn phải bắt lỗi và báo dễ hiểu ở tầng nghiệp vụ |
| R-03 | Sai lệch múi giờ hoặc nửa đêm, cuối tháng | Vừa | Vừa | Giờ hiển thị lệch so với giờ nhập | Lưu UTC, hiển thị giờ Việt Nam (BR-13); viết TC-12 sớm | Chưa xảy ra |
| R-04 | Máy cấu hình thấp (i5-8500, RAM 4GB) bị chậm, treo | Vừa | Vừa | Máy dùng bộ nhớ ảo, IDE và trình duyệt giật | Không dùng Docker Desktop, không dùng bước build giao diện (ADR-01, ADR-04); giảm `shared_buffers`; đóng ứng dụng thừa; commit và đẩy thường xuyên để không mất việc | Đang theo dõi |
| R-05 | Không giải thích được mã nguồn khi hỏi đáp, nhất là phần có công cụ AI hỗ trợ | Vừa | Cao | Không tự mô tả được luồng một chức năng khi không nhìn mã | Mỗi tuần tự đọc và giải thích lại một phần bằng lời của mình, ghi ở nhật ký; tự viết một số test; ghi rõ phần tự làm ở README; chuẩn bị bộ câu hỏi hỏi đáp | Đang theo dõi |
| R-06 | Lịch sử Git không thể hiện quá trình 4 tuần (commit dồn cuối kỳ) | Vừa | Cao | Nhiều ngày liền không có commit | Commit nhỏ có ý nghĩa sau mỗi việc; tag cuối tuần; không dựng commit hồi tố | Đang theo dõi |
| R-07 | Chưa liên kết GitHub nên repo chỉ nằm cục bộ, có thể mất hoặc không nộp được link | Cao | Cao | Chưa có địa chỉ remote | Liên kết GitHub và đẩy lên sớm; giữ bản sao `git bundle`; đẩy cuối mỗi ngày làm việc | Đã xử lý ngày 07/12/2026: repo đã đẩy lên GitHub; còn xác nhận quyền truy cập cho người chấm |
| R-08 | Email hoặc dịch vụ ngoài lỗi lúc demo | Vừa | Vừa | Không gửi được thư | Dùng backend email ra console hoặc máy chủ giả khi demo; có ảnh chụp dự phòng | Chưa xảy ra |
| R-09 | Chưa biết ngày thi, kênh nộp, thời lượng trình bày | Cao | Vừa | Chưa có thông báo | Hỏi giảng viên; cập nhật `PLAN.md`; luôn để bản chạy cục bộ làm phương án chính | Đang theo dõi |
| R-10 | Không triển khai được lên máy chủ miễn phí hoặc bị giới hạn | Vừa | Vừa | Gói miễn phí không hỗ trợ PostgreSQL phù hợp | Chuẩn bị hướng dẫn chạy cục bộ và video quay sẵn; kiểm tra điều kiện gói miễn phí hiện hành vào tuần 3 | Chưa xảy ra |
| R-11 | Lộ bí mật hoặc dữ liệu thật trong repo | Thấp | Cao | Có `.env`, khóa, dữ liệu thật trong commit | `.gitignore`, `.env.example`, dữ liệu mẫu giả; rà soát repo trước khi gắn tag chốt | Chưa xảy ra |
| R-12 | Khó tìm người dùng thử để lấy phản hồi | Vừa | Vừa | Tuần 3 chưa có ai thử | Nhờ sớm từ tuần 2; nếu không có đủ người, ghi trung thực và dùng ca sử dụng tự đánh giá | Chưa xảy ra |
| R-13 | Mới kiểm chứng trên Linux với PostgreSQL 16, chưa chạy trên máy Windows của chủ dự án | Vừa | Vừa | `migrate` hoặc test báo lỗi trên máy thật (quyền `btree_gist`, đường dẫn, phiên bản Python) | Chạy README từng bước trên máy thật ngay khi cài xong (W1-06), ghi kết quả; sửa tài liệu nếu lệch | Giảm thiểu một phần: 07/12/2026 chủ dự án cài PostgreSQL 19 trên Windows, chạy `python manage.py test` được 170 test đạt. Chạy thử tay trên trình duyệt cũng đã làm xong cho luồng đặt và duyệt (ảnh chụp 07/12/2026); còn lại từ chối, hủy, đặt trùng |
| R-14 | Chạy với `DEBUG=false` thì mất CSS và font vì Django không phục vụ file tĩnh | Cao nếu triển khai | Vừa | Trang hiện không có định dạng khi triển khai thử | Thêm `whitenoise` và chạy `collectstatic` khi làm link demo (tuần 4); ghi vào hướng dẫn triển khai | Chưa xảy ra |
| R-15 | Email thông báo không tới người đặt (SMTP hỏng, vào thư rác, địa chỉ sai) | Vừa | Thấp | Đã thử với máy chủ SMTP giả; chủ dự án báo đã gửi được qua Gmail thật (10/12/2026) | Gửi lỗi chỉ ghi log và không chặn việc duyệt; kết quả luôn xem được ở "Lượt đặt của tôi". Khi demo, thử một tài khoản SMTP thật trước ngày bảo vệ; nếu không có, demo bằng console và nói rõ | Chưa xảy ra |

## Nhật ký thay đổi

| Ngày | Thay đổi |
|---|---|
| 06/12/2026 | Lập sổ rủi ro bản 0.1; R-07 đang xảy ra |
| 07/12/2026 | R-07 đã xử lý; R-02 giảm thiểu ở tầng cơ sở dữ liệu; thêm R-13 |
| 07/12/2026 | R-13: test chạy đạt trên máy Windows của chủ dự án (PostgreSQL 19); phần còn lại chờ chạy thử trên trình duyệt |
| 07/12/2026 | R-02 xảy ra một phần: đặt đồng thời không gây trùng lịch nhưng gây lỗi 500 do deadlock (3,4% trong thử nghiệm áp lực); đã sửa bằng khóa tài nguyên (ADR-11). Thêm R-14 |
| 07/12/2026 | Thêm R-15 (email); đã kiểm với SMTP giả, chưa với nhà cung cấp thật |
| 10/12/2026 | R-15: chủ dự án báo đã gửi được email thật qua Gmail; vẫn giữ rủi ro (thư rác, mật khẩu ứng dụng hết hạn) |
