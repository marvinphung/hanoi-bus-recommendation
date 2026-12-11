# IT4341 · Nhóm 4 · V4 (rút gọn)

Trên Overleaf chọn Upload Project và chọn ZIP nguồn. Đặt main.tex làm tài liệu chính, chọn pdfLaTeX và Recompile from scratch. Để biên dịch cục bộ, chạy ba lần tại thư mục chứa main.tex.

    pdflatex -interaction=nonstopmode -halt-on-error main.tex

Sáu chương c1.tex đến c6.tex sử dụng hình đã kết xuất sẵn. Tài liệu tham khảo nằm cuối c6.tex. Bản đồ © OpenStreetMap contributors, ODbL 1.0. Lịch GTFS © World Bank Group, CC BY 4.0.

## Tái lập trong bản clone

Từ gốc dự án chạy docker compose up -d --build rồi đợi dịch vụ healthy. Trong reports/academic_report, dùng Python với Playwright, Pillow, ReportLab, Noto Sans và Poppler. Cài Chromium qua python -m playwright install chromium.

    mkdir -p evidence
    python scripts/schema.py
    python scripts/capture.py
    python scripts/crop_panels.py
    python scripts/check_topsis.py

Ảnh sử dụng zoom Chromium 150% qua chrome.tabs.setZoom. Vùng cắt giữ nguyên độ phân giải gốc. Kết quả thực nghiệm lưu trong evidence. Các script chỉ phục vụ tái lập, không cần chạy khi biên dịch.

## Bản rút gọn

Giữ nguyên nội dung học thuật, số liệu thực nghiệm, schema 12 bảng và ERD của V3; rút gọn diễn giải, bỏ ảnh trùng thông tin, sắp lại các trang. Ảnh demo còn lại lấy từ V3, không chạy lại ứng dụng trong lần biên tập này.
