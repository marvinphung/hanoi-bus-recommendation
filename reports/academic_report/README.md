# IT4341 · Nhóm 4

Trên Overleaf chọn Upload Project, chọn ZIP nguồn, đặt main.tex làm tài liệu chính và chọn pdfLaTeX. Chọn Recompile from scratch. Để biên dịch cục bộ, chạy ba lần từ thư mục chứa main.tex.

    pdflatex -interaction=nonstopmode -halt-on-error main.tex

Bảy chương c1.tex đến c7.tex sử dụng hình đã kết xuất sẵn, không cần chạy script khi biên dịch. Tài liệu tham khảo ở cuối c7.tex.

## Kiểm chứng trên bản clone

Từ gốc dự án chạy docker compose up -d --build rồi chuyển đến reports/academic_report. Cài Python, Playwright, Pillow, ReportLab, Noto Sans và Poppler. Cài Chromium bằng python -m playwright install chromium. Chạy lần lượt các lệnh sau.

    mkdir -p evidence
    python scripts/schema.py
    python scripts/capture.py
    python scripts/crop_panels.py
    python scripts/check_topsis.py

Ảnh chụp từ Chromium với mức zoom 150% qua chrome.tabs.setZoom. Các ảnh cắt theo vùng hiển thị giữ nguyên điểm ảnh. Dữ liệu đo được ghi vào evidence. Ảnh nền © OpenStreetMap contributors, ODbL 1.0. Lịch GTFS © World Bank Group, CC BY 4.0.
