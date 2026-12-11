# Báo cáo chất lượng dữ liệu (DATA_QUALITY_REPORT)

_Sinh tự động 2026-12-08T14:38:29+00:00 từ `reports/validation_*.json`._

## Bộ dữ liệu: THỰC/LAI (mặc định) – `xe_buyt_ha_noi.sqlite3`

Tổng hợp: **49 kiểm tra – 43 PASS, 0 FAIL (lỗi cứng), 6 WARN**.

| id | nhom | muc_do | ket_qua | chi_tiet | gia_tri |
|---|---|---|---|---|---|
| S01 | cau_truc | HARD | PASS | PRAGMA foreign_key_check rỗng | 0 |
| S02 | cau_truc | HARD | PASS | PRAGMA integrity_check | "ok" |
| S03 | cau_truc | HARD | PASS | Khóa ngoại được bật trên kết nối kiểm tra |  |
| S04 | cau_truc | HARD | PASS | Chín bảng lõi tồn tại và không rỗng | {"NGUON_DU_LIEU": 6, "TUYEN_DUONG": 102, "DIEM_DUNG": 6864, "HUONG_TUYEN": 204, "DIEM_DUNG_THEO_HUONG": 6864, "LICH_HOAT_DONG": 1220, "THOI_GIAN_CHANG": 33300,  |
| S05 | cau_truc | HARD | PASS | THU_TU liên tục 1..n, khớp SO_DIEM_DUNG, ≥ 2 điểm/hướng | 0 |
| S06 | cau_truc | HARD | PASS | Mọi chặng liên tiếp có thời gian cho mọi khung giờ có lịch | 0 |
| S07 | cau_truc | WARN | PASS | Không có thời gian chặng cho khung giờ không có lịch | 0 |
| S08 | cau_truc | HARD | PASS | Không có mẫu dừng trùng lặp trong cùng tuyến | 0 |
| S08b | cau_truc | WARN | PASS | Không có hai tuyến khác nhau dùng chuỗi điểm dừng giống hệt | 0 |
| S09 | cau_truc | HARD | PASS | Không có điểm dừng mồ côi | 0 |
| S10 | cau_truc | HARD | PASS | Tuyến có hướng; hướng có lịch; tuyến có vé lượt | {"tuyen_khong_huong": 0, "huong_khong_lich": 0, "tuyen_khong_ve_luot": 0} |
| S11 | cau_truc | HARD | PASS | Unicode tiếng Việt được giữ nguyên (không ký tự thay thế) | 6966 |
| S12_DIEM_DUNG | cau_truc | HARD | PASS | Mọi bản ghi DIEM_DUNG có ánh xạ mã gốc trong BAN_DO_MA | 0 |
| S12_TUYEN_DUONG | cau_truc | HARD | PASS | Mọi bản ghi TUYEN_DUONG có ánh xạ mã gốc trong BAN_DO_MA | 0 |
| G06 | pham_vi | HARD | PASS | Chuỗi điểm dừng mỗi hướng khớp HOÀN TOÀN feed nguồn (số điểm, thứ tự, đầu/cuối, chiều) | 0 |
| G06b | pham_vi | HARD | PASS | Mọi hướng của tuyến được giữ đều có trong CSDL (không mất hướng) | {"nguon": 204, "csdl": 204} |
| G06c | pham_vi | HARD | PASS | Không mất điểm dừng nào của tuyến được giữ (kể cả ngoài VĐ3) | {"nguon": 6864, "csdl": 6864} |
| G06d | pham_vi | HARD | PASS | Mọi chuyến MD của tuyến được giữ có trong CHUYEN_XE | {"nguon": 6261, "csdl": 6261} |
| G01 | dia_ly | WARN | PASS | Tọa độ nằm trong khung Hà Nội mở rộng (20.5–21.5N, 105.2–106.2E) | 0 |
| G01b | dia_ly | WARN | WARN | Điểm dừng ngoại thành xa (> 35 km từ Hồ Gươm) – chỉ gắn cờ, không xóa | 150 |
| G02 | dia_ly | WARN | PASS | Số điểm dừng trùng tọa độ chính xác (điểm khác tuyến cùng vị trí vật lý – giữ nguyên, không gộp) | 5493 |
| G03 | dia_ly | WARN | WARN | Khoảng cách chặng liên tiếp ≤ 5 km | 10 |
| G03b | dia_ly | WARN | WARN | Không có chặng dài 0 m (hai điểm liên tiếp trùng tọa độ) | 1 |
| G04 | pham_vi | HARD | PASS | Đa giác VĐ3 hợp lệ, khép kín, có nguồn & nhãn xấp xỉ | "Valid Geometry" |
| G05 | pham_vi | HARD | PASS | Mọi tuyến giữ lại có bằng chứng giao/điểm trong VĐ3 | 0 |
| G05b | pham_vi | HARD | PASS | Không tuyến nào có điểm trong VĐ3 bị loại nhầm | 10 |
| G07 | pham_vi | INFO | PASS | Thống kê phạm vi | {"diem_trong": 3320, "diem_tren_bien": 163, "diem_ngoai_duoc_giu": 3381, "tuyen_giu": 102, "tuyen_loai": 10, "tuyen_cat_bien": 90} |
| G08 | pham_vi | HARD | PASS | Điểm dừng ngoài VĐ3 của tuyến được giữ vẫn được giữ | 3381 |
| T01 | thoi_gian | HARD | PASS | Giãn cách > 0, giờ kết thúc ≥ giờ bắt đầu |  |
| T01b | thoi_gian | HARD | PASS | Giờ bắt đầu nằm trong khung giờ khai báo | 0 |
| T01c | thoi_gian | HARD | PASS | GIO_BAT_DAU (HH:MM:SS, cho phép >24h) khớp GIAY_BAT_DAU |  |
| T02 | thoi_gian | HARD | PASS | Thời gian chặng > 0 |  |
| T02b | thoi_gian | WARN | WARN | Không có chặng vận tốc bất thường (giữ giá trị nguồn, gắn cờ) | {"VAN_TOC_CAO": 165, "VAN_TOC_THAP": 95} |
| T03 | thoi_gian | HARD | PASS | Giờ đến/rời theo thứ tự không giảm trong mỗi chuyến |  |
| T03b | thoi_gian | HARD | PASS | Mỗi chuyến có giờ tại đúng mọi điểm của hướng | 0 |
| T04 | thoi_gian | INFO | PASS | Số mốc giờ ≥ 24:00:00 (lưu dạng giây từ đầu ngày dịch vụ, không cắt) | 0 |
| T05 | thoi_gian | WARN | WARN | Lịch dịch vụ còn hiệu lực (cảnh báo nếu là lịch lịch sử) | [{"MA_DICH_VU": "FULLW", "NGAY_BAT_DAU": "2018-01-01", "NGAY_KET_THUC": "2018-12-31", "LA_LICH_SU": 1}] |
| T05b | thoi_gian | INFO | PASS | Ngoại lệ lịch (calendar_dates) – nguồn không cung cấp | 0 |
| T06 | thoi_gian | WARN | WARN | Tỷ lệ dòng lịch là ước lượng/mô phỏng < 50% | 0.524 |
| F01 | gia_ve | HARD | PASS | Giá ≥ 0, đơn vị VND |  |
| F02 | gia_ve | HARD | PASS | Mọi giá vé có trạng thái nguồn gốc (ước lượng được gắn nhãn) |  |
| F03 | gia_ve | HARD | PASS | Vé tháng không bị tính theo lượt lên xe |  |
| W01 | di_bo | HARD | PASS | Không tự liên kết, không trùng liên kết có hướng |  |
| W02 | di_bo | HARD | PASS | Khoảng cách đi bộ ≤ 500 m và ≥ khoảng cách chim bay |  |
| W03 | di_bo | HARD | PASS | ThoiGianDiBo = KhoangCachDiBo / 1.33 m/s |  |
| W04 | di_bo | HARD | PASS | Liên kết ước lượng/mô phỏng có DA_KIEM_CHUNG = false |  |
| W05 | di_bo | INFO | PASS | Phân bố phương pháp tính khoảng cách đi bộ | {"MANG_DUONG_OSM": 80772, "CUNG_VI_TRI_HAVERSINE_X_HE_SO": 34066, "HAVERSINE_X_HE_SO": 16} |
| P01 | nguon_goc | HARD | PASS | Mọi bản ghi vận hành có trạng thái nguồn gốc hợp lệ | 0 |
| P02 | nguon_goc | HARD | PASS | CSDL ghi rõ chế độ dữ liệu và có phải demo mặc định | "THUC_LAI_LICH_SU" |

## Bộ dữ liệu: MÔ PHỎNG – `xe_buyt_ha_noi_mo_phong.sqlite3`

Tổng hợp: **45 kiểm tra – 44 PASS, 0 FAIL (lỗi cứng), 1 WARN**.

| id | nhom | muc_do | ket_qua | chi_tiet | gia_tri |
|---|---|---|---|---|---|
| S01 | cau_truc | HARD | PASS | PRAGMA foreign_key_check rỗng | 0 |
| S02 | cau_truc | HARD | PASS | PRAGMA integrity_check | "ok" |
| S03 | cau_truc | HARD | PASS | Khóa ngoại được bật trên kết nối kiểm tra |  |
| S04 | cau_truc | HARD | PASS | Chín bảng lõi tồn tại và không rỗng | {"NGUON_DU_LIEU": 3, "TUYEN_DUONG": 45, "DIEM_DUNG": 873, "HUONG_TUYEN": 90, "DIEM_DUNG_THEO_HUONG": 4546, "LICH_HOAT_DONG": 450, "THOI_GIAN_CHANG": 22280, "BAN |
| S05 | cau_truc | HARD | PASS | THU_TU liên tục 1..n, khớp SO_DIEM_DUNG, ≥ 2 điểm/hướng | 0 |
| S06 | cau_truc | HARD | PASS | Mọi chặng liên tiếp có thời gian cho mọi khung giờ có lịch | 0 |
| S07 | cau_truc | WARN | PASS | Không có thời gian chặng cho khung giờ không có lịch | 0 |
| S08 | cau_truc | HARD | PASS | Không có mẫu dừng trùng lặp trong cùng tuyến | 0 |
| S08b | cau_truc | WARN | PASS | Không có hai tuyến khác nhau dùng chuỗi điểm dừng giống hệt | 0 |
| S09 | cau_truc | HARD | PASS | Không có điểm dừng mồ côi | 0 |
| S10 | cau_truc | HARD | PASS | Tuyến có hướng; hướng có lịch; tuyến có vé lượt | {"tuyen_khong_huong": 0, "huong_khong_lich": 0, "tuyen_khong_ve_luot": 0} |
| S11 | cau_truc | HARD | PASS | Unicode tiếng Việt được giữ nguyên (không ký tự thay thế) | 917 |
| S12_DIEM_DUNG | cau_truc | HARD | PASS | Mọi bản ghi DIEM_DUNG có ánh xạ mã gốc trong BAN_DO_MA | 0 |
| S12_TUYEN_DUONG | cau_truc | HARD | PASS | Mọi bản ghi TUYEN_DUONG có ánh xạ mã gốc trong BAN_DO_MA | 0 |
| G01 | dia_ly | WARN | PASS | Tọa độ nằm trong khung Hà Nội mở rộng (20.5–21.5N, 105.2–106.2E) | 0 |
| G01b | dia_ly | WARN | PASS | Điểm dừng ngoại thành xa (> 35 km từ Hồ Gươm) – chỉ gắn cờ, không xóa | 0 |
| G02 | dia_ly | WARN | PASS | Số điểm dừng trùng tọa độ chính xác (điểm khác tuyến cùng vị trí vật lý – giữ nguyên, không gộp) | 0 |
| G03 | dia_ly | WARN | PASS | Khoảng cách chặng liên tiếp ≤ 5 km | 0 |
| G03b | dia_ly | WARN | PASS | Không có chặng dài 0 m (hai điểm liên tiếp trùng tọa độ) | 0 |
| G04 | pham_vi | HARD | PASS | Đa giác VĐ3 hợp lệ, khép kín, có nguồn & nhãn xấp xỉ | "Valid Geometry" |
| G05 | pham_vi | HARD | PASS | Mọi tuyến giữ lại có bằng chứng giao/điểm trong VĐ3 | 0 |
| G05b | pham_vi | HARD | PASS | Không tuyến nào có điểm trong VĐ3 bị loại nhầm | 2 |
| G07 | pham_vi | INFO | PASS | Thống kê phạm vi | {"diem_trong": 653, "diem_tren_bien": 21, "diem_ngoai_duoc_giu": 199, "tuyen_giu": 45, "tuyen_loai": 2, "tuyen_cat_bien": 32} |
| G08 | pham_vi | HARD | PASS | Điểm dừng ngoài VĐ3 của tuyến được giữ vẫn được giữ | 199 |
| T01 | thoi_gian | HARD | PASS | Giãn cách > 0, giờ kết thúc ≥ giờ bắt đầu |  |
| T01b | thoi_gian | HARD | PASS | Giờ bắt đầu nằm trong khung giờ khai báo | 0 |
| T01c | thoi_gian | HARD | PASS | GIO_BAT_DAU (HH:MM:SS, cho phép >24h) khớp GIAY_BAT_DAU |  |
| T02 | thoi_gian | HARD | PASS | Thời gian chặng > 0 |  |
| T02b | thoi_gian | WARN | PASS | Không có chặng vận tốc bất thường (giữ giá trị nguồn, gắn cờ) | {} |
| T03 | thoi_gian | HARD | PASS | Giờ đến/rời theo thứ tự không giảm trong mỗi chuyến |  |
| T03b | thoi_gian | HARD | PASS | Mỗi chuyến có giờ tại đúng mọi điểm của hướng | 0 |
| T04 | thoi_gian | INFO | PASS | Số mốc giờ ≥ 24:00:00 (lưu dạng giây từ đầu ngày dịch vụ, không cắt) | 0 |
| T05 | thoi_gian | WARN | PASS | Lịch dịch vụ còn hiệu lực (cảnh báo nếu là lịch lịch sử) | [{"MA_DICH_VU": "MP_HANG_NGAY", "NGAY_BAT_DAU": "2026-01-01", "NGAY_KET_THUC": "2026-12-31", "LA_LICH_SU": 0}] |
| T05b | thoi_gian | INFO | PASS | Ngoại lệ lịch (calendar_dates) – nguồn không cung cấp | 0 |
| T06 | thoi_gian | WARN | WARN | Tỷ lệ dòng lịch là ước lượng/mô phỏng < 50% | 1.0 |
| F01 | gia_ve | HARD | PASS | Giá ≥ 0, đơn vị VND |  |
| F02 | gia_ve | HARD | PASS | Mọi giá vé có trạng thái nguồn gốc (ước lượng được gắn nhãn) |  |
| F03 | gia_ve | HARD | PASS | Vé tháng không bị tính theo lượt lên xe |  |
| W01 | di_bo | HARD | PASS | Không tự liên kết, không trùng liên kết có hướng |  |
| W02 | di_bo | HARD | PASS | Khoảng cách đi bộ ≤ 500 m và ≥ khoảng cách chim bay |  |
| W03 | di_bo | HARD | PASS | ThoiGianDiBo = KhoangCachDiBo / 1.33 m/s |  |
| W04 | di_bo | HARD | PASS | Liên kết ước lượng/mô phỏng có DA_KIEM_CHUNG = false |  |
| W05 | di_bo | INFO | PASS | Phân bố phương pháp tính khoảng cách đi bộ | {"MANG_DUONG_OSM": 4038, "HAVERSINE_X_HE_SO": 44} |
| P01 | nguon_goc | HARD | PASS | Mọi bản ghi vận hành có trạng thái nguồn gốc hợp lệ | 0 |
| P02 | nguon_goc | HARD | PASS | CSDL ghi rõ chế độ dữ liệu và có phải demo mặc định | "MO_PHONG" |

## Diễn giải các cảnh báo (bộ thực/lai)

- **Lịch lịch sử**: lịch FULLW 2018-01-01→2018-12-31; đã hết hiệu lực, không đổi ngày. Kịch bản demo dùng ngày dịch vụ mẫu 2018-06-12 trong hiệu lực.
- **Thời gian chặng**: 6 dòng chặng có giá trị nguồn ≤ 0 phút được thay bằng `60 × ChieuDaiChang / VanTocTrungBinh` (giữ giá trị gốc ở `THOI_GIAN_NGUON_PHUT`). Cờ vận tốc: {"KHONG": 33040, "VAN_TOC_CAO": 165, "VAN_TOC_THAP": 95} – giữ nguyên giá trị nguồn để nhất quán với lịch theo điểm (`GIO_DUNG_CHUYEN`); thời gian trong feed có vẻ phân bổ theo mô hình chứ không theo khoảng cách.
- **Tỷ lệ lịch ước lượng**: {"TU_NGUON_CONG_KHAI": 581, "UOC_LUONG": 639} – vì feed chỉ phủ 06:30–~16:30 (giờ khởi hành tại điểm đầu); khung SOM (05:00–06:30), TOI (19:00–21:00) và phần cuối khung CHIEU là ước lượng.
- **Điểm xa (> 35 km từ Hồ Gươm)**: thuộc các tuyến 06A, 101, 103, 107, 20B, 74, 93; **chặng > 5 km**: tuyến 25, 86, 90, 96 – chỉ gắn cờ, KHÔNG xóa vì là một phần của tuyến được giữ.
- **Chặng 0 m**: một cặp điểm liên tiếp trùng tọa độ trong nguồn – giữ nguyên, thời gian dùng giá trị lịch.

