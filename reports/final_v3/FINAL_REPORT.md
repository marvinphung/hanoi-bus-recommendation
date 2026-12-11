# Nghiệm thu Hanoi Bus DSS V3

SQLite lịch sử và mô phỏng có 12 bảng, 16 quan hệ khóa ngoại. Backend dùng lịch tuần, tra thông tin trạm và giá vé từ bảng chính. Quy trình nhập dữ liệu tách metadata trước khi ghi SQLite, xuất CSV, tạo sơ đồ và kiểm tra mạng. Mạng lịch sử giữ 102 tuyến, 204 hướng, 6.864 mã trạm, 8.619 chuyến, 281.558 giờ dừng, 6.660 chặng và 114.854 liên kết đi bộ.

Trang tìm đường dùng lịch tuần và dữ liệu vé đã gộp. Trang quy trình hiển thị số liệu tìm kiếm, Pareto và TOPSIS theo truy vấn. Trang cơ sở dữ liệu đọc 12 bảng, khóa ghép và liên kết từ lược đồ thật. Chỉ ba ca sử dụng của hành khách được mô tả trong báo cáo. Ảnh Chromium chụp ở zoom 150%, ma trận trình bày bằng LaTeX. Sơ đồ sinh từ SQLite.

Xem [chuyển đổi](DATABASE_MIGRATION.md), [kiểm thử](TEST_RESULTS.md) và [kiểm chứng ERD](ERD_VALIDATION.json). Chạy ứng dụng theo README tại gốc kho.

## Giới hạn

Dữ liệu lịch sử năm 2018, thiếu nguồn GTFS buổi chiều riêng. Lịch tuần chưa xét ngày lễ. Một phần lịch, giá vé và quãng đi bộ là ước lượng. Giới hạn số nhãn có thể bỏ sót hành trình. Bản đồ trực tuyến và tìm kiếm địa chỉ ngoài phụ thuộc mạng.

## Xác minh từ GitHub

Đã clone sạch [commit ứng dụng 6b65afbc2429676cd7a4401caadf0c2255cfb8d7](https://github.com/marvinphung/hanoi-bus-recommendation/commit/6b65afbc2429676cd7a4401caadf0c2255cfb8d7), dựng Docker Compose và khởi động lại container. Cả ba trang và API sức khỏe trả HTTP 200. Bản clone đạt 184/184 kiểm thử, khớp 28/28 lượt đối chiếu, không ghi nhận lỗi Chromium. Xem [bằng chứng](clone-validation.json). Mã kiểm tra hai tệp bàn giao nằm trong artifacts.sha256.
