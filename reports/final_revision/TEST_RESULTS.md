# Kết quả kiểm tra phiên bản nộp

| Phép kiểm tra | Kết quả |
|---|---|
| python -m pytest -q trên Linux | 182 đạt, 0 lỗi, 0 bỏ qua |
| docker compose --profile test run --build --rm tests | 182 đạt, 0 lỗi, 0 bỏ qua |
| Kiểm thử demo unittest | 12 đạt |
| Ca biên HTTP | 12 đạt |
| Hồi quy localhost | 435 đạt, 0 lỗi, 0 bỏ qua. 250 truy vấn, 1.291 hành trình |
| HTTP hai chế độ lọc | 19 lượt được kiểm toán và từ chối đầu vào sai kiểu |
| Trình duyệt | Ba giao diện, bốn kích thước màn hình, bản đồ, đổi trọng số, đổi bộ lọc, hành trình chuyển tuyến và xuất CSV |
| SQLite | Toàn vẹn đạt, 0 lỗi khóa ngoại. Hai phạm vi ERD lần lượt 14/26 và 21/32 bảng/quan hệ |

Các bộ kiểm tra có phần giao nhau. Đã bỏ kiểm thử kỳ vọng ngừng tuyến thành công vì tính năng này đã được gỡ. Kiểm thử mới xác nhận giao diện không còn điều khiển, API từ chối trường cũ, lịch chuyến và hai phạm vi dữ liệu vẫn đúng. Cấu hình pytest chỉ thu thập trong tests và qa để tránh chạy lặp các bản clone kiểm chứng.

Từ Bách khoa đến E3 lúc 07:30 ngày 12/06/2018, lịch lai, 316 lượt hoàn tất, 314 phương án sau loại trùng, 138 chuỗi tuyến. Tắt lọc xếp hạng 314 phương án, hiển thị 6 thẻ. Bật lọc còn 5 phương án. Tuyến 26 đứng đầu theo trọng số cân bằng. Khi chỉ ưu tiên thời gian, 25 → 32 đứng đầu. Sai lệch điểm lớn nhất dưới 3 × 10⁻¹⁶ khi tính lại độc lập. Chạy lại theo README ở gốc và trong reports/academic_report.
