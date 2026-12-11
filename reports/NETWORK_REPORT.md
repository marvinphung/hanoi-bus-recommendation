# Báo cáo liên thông mạng (NETWORK_REPORT)

_Sinh tự động 2026-12-08T14:38:29+00:00. Kiểm toán đồ thị **tĩnh** cho QA dữ liệu – không phải bộ tìm đường, không xét giờ chạy._

## THỰC/LAI (mặc định)

| Chỉ số | Giá trị |
|---|---|
| Số nút (điểm dừng) | 6864 |
| Cạnh đi xe (chặng liên tiếp có hướng, đã gộp cặp trùng) | 6660 |
| Cạnh đi bộ có hướng | 114854 |
| Thành phần liên thông yếu | 1 |
| TPLT yếu lớn nhất | 6864 |
| Thành phần liên thông mạnh | 1 |
| TPLT mạnh lớn nhất | 6864 (100.0%) |
| Điểm cô lập | 0 |
| Điểm dùng chung ≥ 2 hướng | 0 |
| Điểm có ít nhất 1 liên kết đi bộ ra | 6799 (99.1%) |
| Liên thông cấp hướng (qua điểm chung/đi bộ) | 1 thành phần; lớn nhất 204/204 |

Khả năng đến được giữa các khu vực đại diện (kịch bản demo):

| Kịch bản | QA tĩnh | Điểm gần O | Điểm gần D | Hướng qua cả O và D (tĩnh) |
|---|---|---|---|---|
| KB01 | REACHABLE_STATIC | 91 | 110 | 3 |
| KB02 | REACHABLE_STATIC | 91 | 111 | 9 |
| KB03 | REACHABLE_STATIC | 91 | 79 | 6 |
| KB04 | REACHABLE_STATIC | 110 | 74 | 1 |
| KB05 | REACHABLE_STATIC | 45 | 64 | 3 |
| KB06 | REACHABLE_STATIC | 79 | 30 | 2 |
| KB07 | REACHABLE_STATIC | 52 | 22 | 0 |
| KB08 | NO_NEARBY_STOP | 48 | 0 | 0 |
| KB09 | REACHABLE_STATIC | 73 | 45 | 1 |
| KB10 | REACHABLE_STATIC | 62 | 91 | 3 |
| KB11 | REACHABLE_STATIC | 91 | 110 | 3 |
| KB12 | REACHABLE_STATIC | 23 | 79 | 1 |
| KB14 | REACHABLE_STATIC | 48 | 18 | 0 |

## MÔ PHỎNG

| Chỉ số | Giá trị |
|---|---|
| Số nút (điểm dừng) | 873 |
| Cạnh đi xe (chặng liên tiếp có hướng, đã gộp cặp trùng) | 483 |
| Cạnh đi bộ có hướng | 4082 |
| Thành phần liên thông yếu | 1 |
| TPLT yếu lớn nhất | 873 |
| Thành phần liên thông mạnh | 1 |
| TPLT mạnh lớn nhất | 873 (100.0%) |
| Điểm cô lập | 0 |
| Điểm dùng chung ≥ 2 hướng | 734 |
| Điểm có ít nhất 1 liên kết đi bộ ra | 836 (95.8%) |
| Liên thông cấp hướng (qua điểm chung/đi bộ) | 1 thành phần; lớn nhất 90/90 |

Khả năng đến được giữa các khu vực đại diện (kịch bản demo):

| Kịch bản | QA tĩnh | Điểm gần O | Điểm gần D | Hướng qua cả O và D (tĩnh) |
|---|---|---|---|---|
| KB01 | REACHABLE_STATIC | 15 | 15 | 2 |
| KB02 | REACHABLE_STATIC | 15 | 18 | 8 |
| KB03 | REACHABLE_STATIC | 15 | 10 | 8 |
| KB04 | REACHABLE_STATIC | 15 | 7 | 0 |
| KB05 | REACHABLE_STATIC | 17 | 16 | 2 |
| KB06 | REACHABLE_STATIC | 10 | 2 | 1 |
| KB07 | REACHABLE_STATIC | 7 | 11 | 0 |
| KB08 | REACHABLE_STATIC | 11 | 4 | 2 |
| KB09 | REACHABLE_STATIC | 16 | 17 | 2 |
| KB10 | REACHABLE_STATIC | 13 | 15 | 3 |
| KB11 | REACHABLE_STATIC | 15 | 15 | 2 |
| KB12 | REACHABLE_STATIC | 5 | 10 | 1 |
| KB14 | REACHABLE_STATIC | 11 | 12 | 2 |

## Hạn chế

- Liên thông đồ thị ≠ hành trình khả thi theo thời gian: chưa kiểm tra giờ chạy, giờ chuyến cuối, thời gian chờ.
- Feed thực không có điểm dừng dùng chung giữa tuyến → mọi chuyển tuyến dựa vào liên kết đi bộ ước lượng (DA_KIEM_CHUNG = false).
- Khoảng cách đi bộ tính trên mạng đường cho xe của OSM (không có vỉa hè/lối bộ riêng) → có thể dài hơn thực tế; liên kết bị loại khi đường đi theo mạng > 500 m.
