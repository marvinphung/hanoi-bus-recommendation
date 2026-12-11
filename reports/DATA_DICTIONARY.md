# Từ điển dữ liệu (DATA_DICTIONARY)

Áp dụng cho cả `database/xe_buyt_ha_noi.sqlite3` (thực/lai, demo mặc định) và `database/xe_buyt_ha_noi_mo_phong.sqlite3` (mô phỏng). Tên bảng/cột: tiếng Việt không dấu, UPPER_SNAKE_CASE. Cột có ghi chú [MR] trong `database/schema_sqlite.sql` là cột mở rộng thêm vào bảng lõi; chín bảng lõi giữ nguyên tên và cột gốc theo báo cáo (cột lõi đứng đầu, đúng thứ tự).

## Quy ước lưu trữ

- Tọa độ: WGS84 (EPSG:4326), độ thập phân, kiểu REAL/DOUBLE PRECISION.
- Giờ: `GIO_*` dạng 'HH:MM:SS' theo **ngày dịch vụ GTFS** (có thể > 24:00:00) và luôn có cột giây `GIAY_*` (số nguyên, giây từ 00:00 ngày dịch vụ). Không ép vào kiểu SQL TIME.
- Boolean: SQLite INTEGER 0/1 có CHECK; PostgreSQL `DA_KIEM_CHUNG` là BOOLEAN.
- Tiền: số nguyên VND.
- Trạng thái nguồn gốc: `DA_XAC_MINH`, `TU_NGUON_CONG_KHAI`, `UOC_LUONG`, `MO_PHONG`. Dữ liệu lịch sử là thuộc tính hiệu lực thời gian (bảng LICH_DICH_VU.LA_LICH_SU, THONG_TIN_BO_DU_LIEU), không đồng nghĩa với 'đã xác minh' hay 'mô phỏng'.

## NGUON_DU_LIEU (LÕI)

Danh mục nguồn dữ liệu

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_NGUON | INTEGER | x | PK | Nguồn dữ liệu (FK NGUON_DU_LIEU) |
| TEN_NGUON | TEXT | x |  | Tên nguồn |
| NGAY_CAP_NHAT | TEXT | x |  | Ngày công bố/cập nhật nguồn (ISO 8601) |
| GIA_DINH | TEXT |  |  | Giả định, giấy phép, hạn chế |

## TUYEN_DUONG (LÕI)

Tuyến (cấp cha)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_TUYEN | INTEGER | x | PK | Mã tuyến (số nguyên, khóa chính/ngoại) |
| SO_HIEU_TUYEN | TEXT | x |  | Số hiệu tuyến gốc, giữ chữ-số (vd 03A) |
| TEN_TUYEN | TEXT | x |  | Tên mô tả tuyến |
| DON_VI_VAN_HANH | TEXT | x |  | Đơn vị vận hành |
| KHONG_GIAN_MA | TEXT | x |  | Không gian tên của mã gốc (WB2018 / MO_PHONG) |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## DIEM_DUNG (LÕI)

Điểm dừng vật lý (không gộp hai bên đường)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_DIEM_DUNG | INTEGER | x | PK | Mã điểm dừng |
| TEN_DIEM_DUNG | TEXT | x |  | Tên điểm dừng (mô tả) |
| VI_DO | REAL | x |  | Vĩ độ WGS84 (EPSG:4326) |
| KINH_DO | REAL | x |  | Kinh độ WGS84 (EPSG:4326) |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## HUONG_TUYEN (LÕI)

Hướng/mẫu dừng thực tế của tuyến

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_HUONG | INTEGER | x | PK | Mã hướng tuyến (mẫu dừng) |
| MA_TUYEN | INTEGER | x |  FK→TUYEN_DUONG(MA_TUYEN) | Mã tuyến (số nguyên, khóa chính/ngoại) |
| CHIEU_DI | TEXT | x |  | Chiều chạy (CHIEU_1/CHIEU_2) |
| MA_HUONG_GOC | TEXT | x |  | route_id GTFS gốc |
| MO_TA | TEXT |  |  | Mô tả hướng (đầu → cuối) |
| LA_VONG | INTEGER | x |  | 1 nếu điểm đầu ≈ điểm cuối (≤ 50 m) |
| SO_DIEM_DUNG | INTEGER | x |  | Số điểm dừng của hướng |
| CHU_KY_MAU | TEXT | x |  | Băm chuỗi điểm dừng (chống trùng mẫu) |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## DIEM_DUNG_THEO_HUONG (LÕI)

Chuỗi điểm dừng có thứ tự của mỗi hướng

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_HUONG | INTEGER | x | PK FK→HUONG_TUYEN(MA_HUONG) | Mã hướng tuyến (mẫu dừng) |
| THU_TU | INTEGER | x | PK | Thứ tự điểm trong hướng (1..n, giữ thứ tự gốc) |
| MA_DIEM_DUNG | INTEGER | x |  FK→DIEM_DUNG(MA_DIEM_DUNG) | Mã điểm dừng |

## LICH_HOAT_DONG (LÕI)

Lịch vận hành theo hướng × khung giờ (giờ tại điểm đầu)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_LICH | INTEGER | x | PK | Mã lịch |
| MA_HUONG | INTEGER | x |  FK→HUONG_TUYEN(MA_HUONG) | Mã hướng tuyến (mẫu dừng) |
| NGAY_HOAT_DONG | TEXT | x |  FK→LICH_DICH_VU(MA_DICH_VU) | Tham chiếu lịch dịch vụ (LICH_DICH_VU.MA_DICH_VU) |
| GIO_BAT_DAU | TEXT | x |  | Giờ khởi hành đầu tiên tại điểm đầu trong khung (HH:MM:SS, có thể > 24h) |
| GIO_KET_THUC | TEXT | x |  | Giờ khởi hành cuối cùng tại điểm đầu trong khung |
| GIAN_CACH_PHUT | REAL | x |  | GianCach – giãn cách giữa hai chuyến (phút, > 0) |
| KHUNG_GIO | TEXT | x |  FK→KHUNG_GIO(MA_KHUNG_GIO) | Khung giờ (FK KHUNG_GIO) |
| GIAY_BAT_DAU | INTEGER | x |  | Giây từ 00:00 ngày dịch vụ |
| GIAY_KET_THUC | INTEGER | x |  | Giây từ 00:00 ngày dịch vụ |
| SO_CHUYEN | INTEGER | x |  | Số chuyến trong khung |
| TRANG_THAI | TEXT | x |  | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| PHUONG_PHAP | TEXT | x |  | Cách lấy/ước lượng giá trị |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## THOI_GIAN_CHANG (LÕI)

Thời gian chặng liên tiếp theo khung giờ

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_CHANG | INTEGER | x | PK | Mã chặng |
| MA_HUONG | INTEGER | x |  FK→HUONG_TUYEN(MA_HUONG) | Mã hướng tuyến (mẫu dừng) |
| THU_TU_DAU | INTEGER | x |  FK→DIEM_DUNG_THEO_HUONG(THU_TU) | Vị trí điểm đầu chặng |
| THU_TU_CUOI | INTEGER | x |  FK→DIEM_DUNG_THEO_HUONG(THU_TU) | Vị trí điểm cuối chặng (= đầu + 1) |
| KHUNG_GIO | TEXT | x |  FK→KHUNG_GIO(MA_KHUNG_GIO) | Khung giờ (FK KHUNG_GIO) |
| THOI_GIAN_PHUT | REAL | x |  | ThoiGianChang – thời gian chạy chặng (phút, > 0; gồm cả thời gian dừng vì nguồn có dwell = 0) |
| CHIEU_DAI_KM | REAL |  |  | ChieuDaiChang ước lượng (km) |
| KC_HAVERSINE_M | REAL |  |  | Khoảng cách chim bay (m) |
| THOI_GIAN_NGUON_PHUT | REAL |  |  | Giá trị lịch gốc khi bị thay thế |
| SO_QUAN_SAT | INTEGER | x |  | Số chuyến dùng tính trung vị |
| TRANG_THAI | TEXT | x |  | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| PHUONG_PHAP | TEXT | x |  | Cách lấy/ước lượng giá trị |
| CANH_BAO | TEXT |  |  | Cờ cảnh báo |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

- Khóa ngoại phức hợp: (MA_HUONG, THU_TU_CUOI) → DIEM_DUNG_THEO_HUONG(MA_HUONG, THU_TU)
- Khóa ngoại phức hợp: (MA_HUONG, THU_TU_DAU) → DIEM_DUNG_THEO_HUONG(MA_HUONG, THU_TU)

## BANG_GIA_VE (LÕI)

Giá vé theo tuyến

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_GIA_VE | INTEGER | x | PK | Mã giá vé |
| MA_TUYEN | INTEGER | x |  FK→TUYEN_DUONG(MA_TUYEN) | Mã tuyến (số nguyên, khóa chính/ngoại) |
| LOAI_VE | TEXT | x |  | Loại vé (VE_LUOT, VE_LUOT_2024, VE_THANG_*, MIEN_PHI_DOI_TUONG) |
| SO_TIEN | INTEGER | x |  | Giá (VND, số nguyên ≥ 0) |

## KET_NOI_DI_BO (LÕI)

Liên kết đi bộ có hướng giữa điểm dừng

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_KET_NOI | INTEGER | x | PK | Mã liên kết đi bộ |
| MA_DIEM_DAU | INTEGER | x |  FK→DIEM_DUNG(MA_DIEM_DUNG) | Điểm dừng xuất phát |
| MA_DIEM_CUOI | INTEGER | x |  FK→DIEM_DUNG(MA_DIEM_DUNG) | Điểm dừng đích |
| KHOANG_CACH_MET | REAL | x |  | KhoangCachDiBo (m) |
| THOI_GIAN_GIAY | REAL | x |  | ThoiGianDiBo (giây) = KhoangCachDiBo / VanTocDiBo |
| DA_KIEM_CHUNG | INTEGER | x |  | Đã kiểm chứng thực địa (boolean) |
| PHUONG_PHAP | TEXT | x |  | Cách lấy/ước lượng giá trị |
| KHOANG_CACH_THANG_MET | REAL |  |  | Khoảng cách chim bay (m) |
| CANH_BAO | TEXT |  |  | Cờ cảnh báo |
| TRANG_THAI | TEXT | x |  | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## THONG_TIN_BO_DU_LIEU (BỔ SUNG)

Khóa–giá trị mô tả chế độ dữ liệu, niên đại, giấy phép

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| KHOA | TEXT | x | PK |  |
| GIA_TRI | TEXT | x |  |  |

## KHUNG_GIO (BỔ SUNG)

Định nghĩa khung giờ

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_KHUNG_GIO | TEXT | x | PK |  |
| TEN_KHUNG_GIO | TEXT | x |  |  |
| GIAY_BAT_DAU | INTEGER | x |  | Giây từ 00:00 ngày dịch vụ |
| GIAY_KET_THUC | INTEGER | x |  | Giây từ 00:00 ngày dịch vụ |
| NGUON_KHUNG | TEXT | x |  |  |

## LICH_DICH_VU (BỔ SUNG)

Lịch dịch vụ GTFS (calendar)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_DICH_VU | TEXT | x | PK |  |
| THU_2 | INTEGER | x |  |  |
| THU_3 | INTEGER | x |  |  |
| THU_4 | INTEGER | x |  |  |
| THU_5 | INTEGER | x |  |  |
| THU_6 | INTEGER | x |  |  |
| THU_7 | INTEGER | x |  |  |
| CHU_NHAT | INTEGER | x |  |  |
| NGAY_BAT_DAU | TEXT | x |  |  |
| NGAY_KET_THUC | TEXT | x |  |  |
| LA_LICH_SU | INTEGER | x |  |  |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |
| GHI_CHU | TEXT |  |  |  |

## NGOAI_LE_LICH (BỔ SUNG)

Ngoại lệ lịch (calendar_dates)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_DICH_VU | TEXT | x | PK FK→LICH_DICH_VU(MA_DICH_VU) |  |
| NGAY | TEXT | x | PK |  |
| LOAI_NGOAI_LE | INTEGER | x |  |  |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## CHUYEN_XE (BỔ SUNG)

Chuyến xe (trip) – giữ để kiểm tra khả thi theo giờ

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_CHUYEN | INTEGER | x | PK |  |
| MA_HUONG | INTEGER | x |  FK→HUONG_TUYEN(MA_HUONG) | Mã hướng tuyến (mẫu dừng) |
| KHONG_GIAN_MA | TEXT | x |  | Không gian tên của mã gốc (WB2018 / MO_PHONG) |
| MA_CHUYEN_GOC | TEXT | x |  |  |
| MA_DICH_VU | TEXT | x |  FK→LICH_DICH_VU(MA_DICH_VU) |  |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |
| GIAY_KHOI_HANH | INTEGER | x |  |  |

## GIO_DUNG_CHUYEN (BỔ SUNG)

Giờ đến/rời từng điểm của từng chuyến (stop_times)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_CHUYEN | INTEGER | x | PK FK→CHUYEN_XE(MA_CHUYEN) |  |
| THU_TU | INTEGER | x | PK | Thứ tự điểm trong hướng (1..n, giữ thứ tự gốc) |
| GIAY_DEN | INTEGER | x |  |  |
| GIAY_DI | INTEGER | x |  |  |
| THU_TU_GOC | INTEGER | x |  |  |

## DIEM_DUNG_CHI_TIET (BỔ SUNG)

Mã/tên gốc, vị trí so với VĐ3, nguồn tên

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_DIEM_DUNG | INTEGER | x | PK FK→DIEM_DUNG(MA_DIEM_DUNG) | Mã điểm dừng |
| KHONG_GIAN_MA | TEXT | x |  | Không gian tên của mã gốc (WB2018 / MO_PHONG) |
| MA_GOC | TEXT | x |  |  |
| TEN_GOC | TEXT |  |  |  |
| VI_TRI_PHAM_VI | TEXT | x |  |  |
| TEN_DUONG_GAN_NHAT | TEXT |  |  |  |
| KHOANG_CACH_DEN_DUONG_M | REAL |  |  |  |
| TRANG_THAI_TEN | TEXT | x |  |  |
| TRANG_THAI_TOA_DO | TEXT | x |  |  |

## GIA_VE_CHI_TIET (BỔ SUNG)

Hiệu lực, căn cứ, điều kiện, trạng thái của từng giá vé

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_GIA_VE | INTEGER | x | PK FK→BANG_GIA_VE(MA_GIA_VE) | Mã giá vé |
| DON_VI_TIEN | TEXT | x |  |  |
| PHAM_VI_TINH | TEXT | x |  |  |
| HIEU_LUC_TU | TEXT | x |  |  |
| HIEU_LUC_DEN | TEXT |  |  |  |
| DIEU_KIEN | TEXT |  |  |  |
| CAN_CU | TEXT | x |  |  |
| CU_LY_TUYEN_KM | REAL |  |  |  |
| TRANG_THAI | TEXT | x |  | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| DO_TIN_CAY | TEXT |  |  |  |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## GIA_VE_TOAN_MANG (BỔ SUNG)

Vé tháng liên tuyến (không gắn tuyến)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| MA_GIA_VE_MANG | INTEGER | x | PK |  |
| LOAI_VE | TEXT | x |  | Loại vé (VE_LUOT, VE_LUOT_2024, VE_THANG_*, MIEN_PHI_DOI_TUONG) |
| SO_TIEN | INTEGER | x |  | Giá (VND, số nguyên ≥ 0) |
| DON_VI_TIEN | TEXT | x |  |  |
| PHAM_VI_TINH | TEXT | x |  |  |
| HIEU_LUC_TU | TEXT | x |  |  |
| HIEU_LUC_DEN | TEXT |  |  |  |
| CAN_CU | TEXT | x |  |  |
| TRANG_THAI | TEXT | x |  | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| MA_NGUON | INTEGER | x |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |

## PHAM_VI_TUYEN (BỔ SUNG)

Kiểm toán phạm vi cho MỌI tuyến phát hiện

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| SO_HIEU_TUYEN | TEXT | x | PK | Số hiệu tuyến gốc, giữ chữ-số (vd 03A) |
| MA_TUYEN | INTEGER |  |  FK→TUYEN_DUONG(MA_TUYEN) | Mã tuyến (số nguyên, khóa chính/ngoại) |
| MA_TUYEN_GOC | TEXT | x |  |  |
| TRANG_THAI | TEXT | x |  | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| SO_MAU_DUNG | INTEGER | x |  |  |
| MAU_DAT | TEXT |  |  |  |
| BANG_CHUNG | TEXT | x |  |  |
| DO_TIN_CAY | TEXT | x |  |  |
| SO_DIEM_TRONG | INTEGER | x |  |  |
| SO_DIEM_TREN_BIEN | INTEGER | x |  |  |
| SO_DIEM_NGOAI | INTEGER | x |  |  |
| CHUOI_IO | TEXT |  |  |  |
| SO_LAN_DOI_IO_TOI_DA | INTEGER |  |  |  |
| CAT_BIEN | INTEGER | x |  |  |
| KHOANG_CACH_BIEN_MIN_M | REAL |  |  |  |
| HINH_HOC_DUNG | TEXT |  |  |  |
| LY_DO | TEXT | x |  |  |

## BAN_DO_MA (BỔ SUNG)

Ánh xạ mã mới ↔ mã gốc (kèm không gian tên)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| BANG | TEXT | x | PK |  |
| MA_MOI | INTEGER | x | PK |  |
| KHONG_GIAN_MA | TEXT | x |  | Không gian tên của mã gốc (WB2018 / MO_PHONG) |
| MA_GOC | TEXT | x |  |  |
| GHI_CHU | TEXT |  |  |  |

## NGUON_GOC_TRUONG (BỔ SUNG)

Nguồn gốc ở mức trường (bảng × trường × trạng thái)

| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| BANG | TEXT | x | PK |  |
| TRUONG | TEXT | x | PK |  |
| TRANG_THAI | TEXT | x | PK | DA_XAC_MINH \| TU_NGUON_CONG_KHAI \| UOC_LUONG \| MO_PHONG |
| MA_NGUON | INTEGER |  |  FK→NGUON_DU_LIEU(MA_NGUON) | Nguồn dữ liệu (FK NGUON_DU_LIEU) |
| SO_BAN_GHI | INTEGER | x |  |  |
| PHUONG_PHAP | TEXT |  |  | Cách lấy/ước lượng giá trị |

## sqlite_stat1 (BỔ SUNG)



| Cột | Kiểu | Bắt buộc | Khóa | Mô tả |
|---|---|---|---|---|
| tbl |  |  |  |  |
| idx |  |  |  |  |
| stat |  |  |  |  |

## Cách đọc CSDL để dựng đồ thị có hướng ở pha sau (KHÔNG thực hiện ở pha này)

1. **Nút**: mỗi `DIEM_DUNG`. (Ở pha định tuyến có thể tách thành nút trạng thái theo (điểm, hướng) để đếm lượt lên xe.)
2. **Cạnh đi xe**: với mỗi `HUONG_TUYEN`, nối `DIEM_DUNG_THEO_HUONG` (THU_TU = k) → (k + 1); trọng số thời gian lấy từ `THOI_GIAN_CHANG` cùng `MA_HUONG`, `THU_TU_DAU = k`, `KHUNG_GIO` tương ứng giờ khởi hành.
3. **Lên xe**: thời gian chờ kỳ vọng `ThoiGianChoXe = GianCach / 2` từ `LICH_HOAT_DONG` (chọn dòng có khung giờ chứa thời điểm); hoặc chính xác `ThoiDiemChuyenTiepTheo − ThoiDiemDenTram` từ `CHUYEN_XE` + `GIO_DUNG_CHUYEN` (giờ tại điểm k = giờ chuyến tại THU_TU = k). Giờ trong LICH_HOAT_DONG là giờ tại **điểm đầu**, không phải giờ có xe tại điểm giữa tuyến.
4. **Cạnh đi bộ**: `KET_NOI_DI_BO` (có hướng), trọng số `THOI_GIAN_GIAY`, khoảng cách `KHOANG_CACH_MET` (tiêu chí D).
5. **Giá vé (tiêu chí C)**: mỗi lượt lên xe cộng `BANG_GIA_VE.SO_TIEN` với `LOAI_VE='VE_LUOT'` (biểu giá 2014, khớp niên đại 2018) hoặc `'VE_LUOT_2024'`; vé tháng (`PHAM_VI_TINH='MOI_THANG'`) KHÔNG cộng theo lượt.
6. **Số lần chuyển tuyến (tiêu chí N)**: `N = max(SoLuotLenXe − 1, 0)`. Trong dữ liệu WB 2018 không có điểm dừng dùng chung giữa các tuyến; chuyển tuyến luôn qua `KET_NOI_DI_BO` (gồm liên kết 0 m giữa các điểm trùng vị trí).
7. **Tổng thời gian (tiêu chí T)** = đi bộ + chờ + đi xe (+ đệm chuyển tuyến nếu ứng dụng cấu hình) – không cộng hai lần thời gian dừng vì `THOI_GIAN_PHUT` đã bao gồm (dwell = 0 trong nguồn).
