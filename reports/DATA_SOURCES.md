# Nguồn dữ liệu (DATA_SOURCES)

_Sinh tự động 2026-12-08T14:38:29+00:00 từ `data/metadata/sources.json` (nhật ký thử đầy đủ ở đó và ở `source_attempts.json`)._

Tổng số nguồn đã thử/khảo sát: **12**.

| Nguồn | Trạng thái | Giấy phép | Công bố / niên đại | URL tải thực tế |
|---|---|---|---|---|
| World Bank – Hanoi GTFS, midday (MD) | downloaded (qua bản sao) | CC BY 4.0 | 2020-06-12 | https://raw.githubusercontent.com/Promagicshow95/plugin_MIDOC/081a64f13b1806e2d8bce6d878f2ad3c32cf9e4a/gama.extension.GTFS/models/GTFS/includes/hanoi_gtfs_pm/ |
| World Bank – Hanoi GTFS, morning (AM) | partial (qua bản sao; 31 route_id lỗi) | CC BY 4.0 | 2020-06-12 | https://raw.githubusercontent.com/LongAloso/hanoi-busmap-web/d8706cfcad78dc4d4a88697f1b05e9f4e5d728f6/data/gtfs/hanoi_gtfs_am.zip |
| World Bank – Hanoi GTFS, afternoon (PM) | unavailable | CC BY 4.0 | 2020-06-12 |  |
| OpenStreetMap – mạng đường Hà Nội (bản cache Overpass/OSMnx, network_type=drive) | downloaded (bản cache Overpass do bên thứ ba lưu) | ODbL 1.0 – © OpenStreetMap contributors | 2026-05-18T14:45:00Z | https://raw.githubusercontent.com/dung06coder/hanoi-bus-routing/181f552f23b8352c270668f583b52a2e849a99c4/backend/cache/ |
| TUMI Datahub – gtfs-hanoi | inaccessible (từ máy build: proxy từ chối kết nối) | Không ghi rõ trên TUMI; nguồn gốc World Bank (CC BY 4.0) |  |  |
| BusMaps – Hanoi GTFS | paid (chỉ 'Request this dataset' / báo giá – bỏ qua theo ngân sách 0 đồng) |  |  |  |
| timbus.vn (Transerco) | unavailable |  |  |  |
| transerco.com.vn | inaccessible (shell bị chặn) |  |  |  |
| Geofabrik Vietnam extract | inaccessible (shell bị chặn) |  |  |  |
| Biểu giá vé QĐ 18/2014/QĐ-UBND và QĐ 5290/QĐ-UBND (09/10/2024) | downloaded (đọc qua công cụ web; số liệu nhập tay vào config/estimation.yaml) | Văn bản hành chính/tin báo – chỉ trích số liệu |  |  |
| Mô tả hướng tuyến Vành đai 3 (CT.37, ~65 km) | downloaded (đọc qua công cụ web; dùng để chọn đoạn OSM và kiểm tra chu vi) |  |  |  |
| Kho GitHub khác đã khảo sát (không dùng) | incompatible |  |  |  |

## Ghi công & giấy phép

- **World Bank Hanoi GTFS** (dataset 0038236): © World Bank Group, giấy phép **CC BY 4.0** – được phép phân phối lại kèm ghi công. Tệp gốc tải qua bản sao trên GitHub (ghim commit, có sha256 trong `data/raw/RAW_MANIFEST.json`), vì máy build không truy cập được `datacatalogfiles.worldbank.org` và `hub.tumidata.org`.
- **OpenStreetMap**: © OpenStreetMap contributors, **ODbL 1.0**. Đa giác Vành đai 3, tên đường gần điểm dừng và khoảng cách đi bộ theo mạng đường là *cơ sở dữ liệu dẫn xuất* → phải giữ ghi công và chia sẻ theo ODbL khi công bố.
- **Giá vé**: số liệu từ Quyết định 18/2014/QĐ-UBND và 5290/QĐ-UBND (09/10/2024) theo các trang tin; chưa đối chiếu văn bản gốc.

## Feed GTFS – kiểm tra nội dung thực tế

### Feed MD

| Thuộc tính | Giá trị |
|---|---|
| label | MD |
| path | data/raw/gtfs/hanoi_gtfs_md |
| files_present | ["routes.txt", "stops.txt", "trips.txt", "stop_times.txt", "calendar.txt"] |
| files_missing | ["agency.txt", "calendar_dates.txt", "frequencies.txt", "shapes.txt", "transfers.txt", "pathways.txt", "fare_attributes.txt", "fare_rules.txt", "fare_products.txt", "fare_leg_rules.txt", "fare_media.txt", "feed_info.txt"] |
| n_agency | 0 |
| n_routes | 224 |
| route_types | {"3": 224} |
| n_stops | 7670 |
| n_trips | 6713 |
| n_stop_times | 224166 |
| time_min | 09:30:00 |
| time_max | 18:58:40 |
| max_seconds | 68320 |
| lat_range | [20.613893, 21.371821] |
| lon_range | [105.389501, 106.075469] |
| dwell_nonzero | 0 |

### Feed AM

| Thuộc tính | Giá trị |
|---|---|
| label | AM |
| path | data/raw/gtfs/hanoi_gtfs_am |
| files_present | ["routes.txt", "stops.txt", "trips.txt", "stop_times.txt", "calendar.txt"] |
| files_missing | ["agency.txt", "calendar_dates.txt", "frequencies.txt", "shapes.txt", "transfers.txt", "pathways.txt", "fare_attributes.txt", "fare_rules.txt", "fare_products.txt", "fare_leg_rules.txt", "fare_media.txt", "feed_info.txt"] |
| n_agency | 0 |
| n_routes | 224 |
| route_types | {"3": 224} |
| n_stops | 6495 |
| n_trips | 3024 |
| n_stop_times | 100117 |
| time_min | 06:30:00 |
| time_max | 11:35:00 |
| max_seconds | 41700 |
| lat_range | [20.651359, 21.371821] |
| lon_range | [105.389501, 106.075469] |
| dwell_nonzero | 0 |
| stops_shared_with_base | 6495 |
| stops_coord_mismatch | 0 |
| stops_not_in_base | 0 |
| trips_accepted | 2516 |
| trips_rejected | 508 |
| reject_reasons | {"CHUOI_DIEM_DUNG_KHONG_KHOP_FEED_NEN": 312, "TRUNG_KHUNG_GIO_FEED_NEN": 196} |
| route_dirs_rejected | ["100_1", "100_2", "101_1", "101_2", "102_1", "102_2", "103_1", "103_2", "104_1", "104_2", "105_1", "105_2", "106_1", "106_2", "107_1", "107_2", "108_1", "108_2", "93_2", "94_1", "94_2", "95_1", "95_2", "96_1", "96_2", "97_1", "97_2", "98_1", "98_2", "99_1", "99_2"] |


Không có feed PM: URL gốc bị chặn và không tìm thấy bản sao công khai.

