# Kiểm thử V3 ngày 11/12/2026

| Phép kiểm tra | Kết quả |
|---|---|
| pytest tại máy và Docker | 184/184 ở mỗi môi trường |
| Chiến dịch nghiệm thu | 435 đạt, 0 lỗi, 0 bỏ qua, 250 kịch bản, 1.291 phương án |
| HTTP biên và kiểm toán độc lập | 12/12 ca biên, 19 lượt HTTP kiểm toán |
| Chromium | 4 kích thước màn hình, 3 giao diện. Kiểm tra lọc, CSV, bản đồ, sơ đồ và điều hướng khóa ngoại |
| Đối chiếu mạng | 204 chuỗi trạm và 112 quyết định giữ hoặc loại tuyến trùng nguồn |
| Hồi quy V2 → V3 | 14 kịch bản × 2 trạng thái Pareto, 28/28 khớp |
| Dựng lại ngoại tuyến | 58 giây, 0 lỗi bắt buộc, cả hai SQLite trùng SHA-256 |
| LaTeX | 26 trang, 6 chương, biên dịch 3 lượt độc lập từ ZIP, không có tham chiếu thiếu hay tràn khung |

Các bộ kiểm tra có thể trùng phạm vi. Không cộng các hàng thành một tổng. Chạy `python -m pytest -q` hoặc `docker compose --profile test run --build --rm tests`. Khi localhost:8000 sẵn sàng, chạy `python reports/final_v3/compare.py replay` để so sánh mã, tuyến, T, N, D, C, điểm và hạng với before.json. Tệp after.json lưu kết quả V3. Kiểm tra độc lập TOPSIS theo hướng dẫn tại reports/academic_report/README.md.

Bách khoa → ĐH Công nghệ, lịch lai ngày 12/06/2018 lúc 07:30. Có 314 phương án sau loại trùng, còn 5 khi bật Pareto. Cân bằng chọn tuyến 26. Khi chỉ xét thời gian, hành trình 25 → 32 đứng đầu. Sai số tuyệt đối lớn nhất khi tính lại TOPSIS dưới 3 × 10⁻¹⁶.
