# Nguồn dữ liệu

## Lịch sử và ước lượng

**World Bank – Hanoi GTFS, midday (MD)** — Feed nền. Giấy phép CC BY 4.0. Lịch FULLW 2018-01-01→2018-12-31 (LỊCH SỬ, không phải lịch hiện hành). Tải qua bản sao: https://raw.githubusercontent.com/Promagicshow95/plugin_MIDOC/081a64f13b1806e2d8bce6d878f2ad3c32cf9e4a/gama.extension.GTFS/models/GTFS/includes/hanoi_gtfs_pm/. Không có agency/shapes/fare/frequencies; tên điểm dừng là mã giữ chỗ.

**World Bank – Hanoi GTFS, morning (AM)** — Feed bổ sung khung sáng. Giấy phép CC BY 4.0. Chỉ nhận chuyến có chuỗi điểm dừng trùng khớp feed MD và khởi hành trước 09:30:00. Tải qua bản sao: https://raw.githubusercontent.com/LongAloso/hanoi-busmap-web/d8706cfcad78dc4d4a88697f1b05e9f4e5d728f6/data/gtfs/hanoi_gtfs_am.zip.

**OpenStreetMap – mạng đường Hà Nội (bản cache Overpass/OSMnx, network_type=drive)** — ODbL 1.0 – © OpenStreetMap contributors. Dùng cho đa giác Vành đai 3, tên đường gần điểm dừng, khoảng cách đi bộ theo mạng đường (mạng 'drive', không có vỉa hè/lối bộ riêng).

**Biểu giá vé xe buýt Hà Nội – QĐ 18/2014/QĐ-UBND (theo hoatieu.vn, các báo)** — Giá theo cự ly tuyến; cự ly tuyến được ƯỚC LƯỢNG từ tọa độ điểm dừng × hệ số đường vòng. Phù hợp niên đại dữ liệu 2018.

**Biểu giá vé xe buýt Hà Nội – QĐ 5290/QĐ-UBND ngày 09/10/2024** — Giá lượt theo cự ly áp dụng từ 01/11/2024; dùng làm tham khảo hiện hành, KHÔNG khớp niên đại lộ trình 2018.

**Ước lượng nội bộ của pipeline (config/estimation.yaml)** — Công thức tất định, tham số cấu hình được; mọi bản ghi ước lượng có TRANG_THAI = UOC_LUONG.

## Mô phỏng

**Bộ sinh mạng mô phỏng (scripts/generate_synthetic_data.py, seed 20241)** — Toàn bộ tuyến, điểm dừng, lịch, thời gian là MÔ PHỎNG. Không phải dữ liệu thật.

**OpenStreetMap – mạng đường (chỉ dùng tạo hành lang/khoảng cách)** — ODbL 1.0 © OpenStreetMap contributors

**Biểu giá vé QĐ 18/2014 & QĐ 5290/2024 (áp cho tuyến mô phỏng theo cự ly)** — Bậc giá công khai, cự ly tuyến là mô phỏng.
