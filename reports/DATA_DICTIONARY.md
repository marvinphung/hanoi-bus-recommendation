# Từ điển dữ liệu

## Lịch sử và ước lượng

### KHUNG_GIO (5 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_KHUNG_GIO | TEXT | Có | 1 |  |
| TEN_KHUNG_GIO | TEXT | Có |  |  |
| GIAY_BAT_DAU | INTEGER | Có |  |  |
| GIAY_KET_THUC | INTEGER | Có |  |  |
| NGUON_KHUNG | TEXT | Có |  |  |

### LICH_DICH_VU (1 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_DICH_VU | TEXT | Có | 1 |  |
| THU_2 | INTEGER | Có |  |  |
| THU_3 | INTEGER | Có |  |  |
| THU_4 | INTEGER | Có |  |  |
| THU_5 | INTEGER | Có |  |  |
| THU_6 | INTEGER | Có |  |  |
| THU_7 | INTEGER | Có |  |  |
| CHU_NHAT | INTEGER | Có |  |  |
| NGAY_BAT_DAU | TEXT | Có |  |  |
| NGAY_KET_THUC | TEXT | Có |  |  |
| LA_LICH_SU | INTEGER | Có |  |  |

### TUYEN_DUONG (102 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_TUYEN | INTEGER | Có | 1 |  |
| SO_HIEU_TUYEN | TEXT | Có |  |  |
| TEN_TUYEN | TEXT | Có |  |  |
| DON_VI_VAN_HANH | TEXT | Có |  |  |
| KHONG_GIAN_MA | TEXT | Có |  |  |

### DIEM_DUNG (6864 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_DIEM_DUNG | INTEGER | Có | 1 |  |
| TEN_DIEM_DUNG | TEXT | Có |  |  |
| VI_DO | REAL | Có |  |  |
| KINH_DO | REAL | Có |  |  |
| VI_TRI_PHAM_VI | TEXT | Có |  |  |
| TRANG_THAI_TEN | TEXT | Có |  |  |
| TRANG_THAI_TOA_DO | TEXT | Có |  |  |

### HUONG_TUYEN (204 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_HUONG | INTEGER | Có | 1 |  |
| MA_TUYEN | INTEGER | Có |  | TUYEN_DUONG.MA_TUYEN |
| CHIEU_DI | TEXT | Có |  |  |
| MA_HUONG_GOC | TEXT | Có |  |  |
| MO_TA | TEXT | Không |  |  |
| LA_VONG | INTEGER | Có |  |  |
| SO_DIEM_DUNG | INTEGER | Có |  |  |
| CHU_KY_MAU | TEXT | Có |  |  |

### DIEM_DUNG_THEO_HUONG (6864 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_HUONG | INTEGER | Có | 1 | HUONG_TUYEN.MA_HUONG |
| THU_TU | INTEGER | Có | 2 |  |
| MA_DIEM_DUNG | INTEGER | Có |  | DIEM_DUNG.MA_DIEM_DUNG |

### LICH_HOAT_DONG (1220 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_LICH | INTEGER | Có | 1 |  |
| MA_HUONG | INTEGER | Có |  | HUONG_TUYEN.MA_HUONG |
| NGAY_HOAT_DONG | TEXT | Có |  | LICH_DICH_VU.MA_DICH_VU |
| GIO_BAT_DAU | TEXT | Có |  |  |
| GIO_KET_THUC | TEXT | Có |  |  |
| GIAN_CACH_PHUT | REAL | Có |  |  |
| KHUNG_GIO | TEXT | Có |  | KHUNG_GIO.MA_KHUNG_GIO |
| GIAY_BAT_DAU | INTEGER | Có |  |  |
| GIAY_KET_THUC | INTEGER | Có |  |  |
| SO_CHUYEN | INTEGER | Có |  |  |
| TRANG_THAI | TEXT | Có |  |  |
| PHUONG_PHAP | TEXT | Có |  |  |

### THOI_GIAN_CHANG (33300 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_CHANG | INTEGER | Có | 1 |  |
| MA_HUONG | INTEGER | Có |  | HUONG_TUYEN.MA_HUONG |
| THU_TU_DAU | INTEGER | Có |  | DIEM_DUNG_THEO_HUONG.THU_TU |
| THU_TU_CUOI | INTEGER | Có |  | DIEM_DUNG_THEO_HUONG.THU_TU |
| KHUNG_GIO | TEXT | Có |  | KHUNG_GIO.MA_KHUNG_GIO |
| THOI_GIAN_PHUT | REAL | Có |  |  |
| CHIEU_DAI_KM | REAL | Không |  |  |
| TRANG_THAI | TEXT | Có |  |  |
| PHUONG_PHAP | TEXT | Có |  |  |

### BANG_GIA_VE (612 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_GIA_VE | INTEGER | Có | 1 |  |
| MA_TUYEN | INTEGER | Có |  | TUYEN_DUONG.MA_TUYEN |
| LOAI_VE | TEXT | Có |  |  |
| SO_TIEN | INTEGER | Có |  |  |
| PHAM_VI_TINH | TEXT | Có |  |  |
| HIEU_LUC_TU | TEXT | Có |  |  |
| HIEU_LUC_DEN | TEXT | Không |  |  |
| TRANG_THAI | TEXT | Có |  |  |

### KET_NOI_DI_BO (114854 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_KET_NOI | INTEGER | Có | 1 |  |
| MA_DIEM_DAU | INTEGER | Có |  | DIEM_DUNG.MA_DIEM_DUNG |
| MA_DIEM_CUOI | INTEGER | Có |  | DIEM_DUNG.MA_DIEM_DUNG |
| KHOANG_CACH_MET | REAL | Có |  |  |
| THOI_GIAN_GIAY | REAL | Có |  |  |
| DA_KIEM_CHUNG | INTEGER | Có |  |  |
| PHUONG_PHAP | TEXT | Có |  |  |
| TRANG_THAI | TEXT | Có |  |  |

### CHUYEN_XE (8619 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_CHUYEN | INTEGER | Có | 1 |  |
| MA_HUONG | INTEGER | Có |  | HUONG_TUYEN.MA_HUONG |
| KHONG_GIAN_MA | TEXT | Có |  |  |
| MA_CHUYEN_GOC | TEXT | Có |  |  |
| MA_DICH_VU | TEXT | Có |  | LICH_DICH_VU.MA_DICH_VU |
| GIAY_KHOI_HANH | INTEGER | Có |  |  |

### GIO_DUNG_CHUYEN (281558 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_CHUYEN | INTEGER | Có | 1 | CHUYEN_XE.MA_CHUYEN |
| THU_TU | INTEGER | Có | 2 |  |
| GIAY_DEN | INTEGER | Có |  |  |
| GIAY_DI | INTEGER | Có |  |  |

## Mô phỏng

### KHUNG_GIO (5 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_KHUNG_GIO | TEXT | Có | 1 |  |
| TEN_KHUNG_GIO | TEXT | Có |  |  |
| GIAY_BAT_DAU | INTEGER | Có |  |  |
| GIAY_KET_THUC | INTEGER | Có |  |  |
| NGUON_KHUNG | TEXT | Có |  |  |

### LICH_DICH_VU (1 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_DICH_VU | TEXT | Có | 1 |  |
| THU_2 | INTEGER | Có |  |  |
| THU_3 | INTEGER | Có |  |  |
| THU_4 | INTEGER | Có |  |  |
| THU_5 | INTEGER | Có |  |  |
| THU_6 | INTEGER | Có |  |  |
| THU_7 | INTEGER | Có |  |  |
| CHU_NHAT | INTEGER | Có |  |  |
| NGAY_BAT_DAU | TEXT | Có |  |  |
| NGAY_KET_THUC | TEXT | Có |  |  |
| LA_LICH_SU | INTEGER | Có |  |  |

### TUYEN_DUONG (45 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_TUYEN | INTEGER | Có | 1 |  |
| SO_HIEU_TUYEN | TEXT | Có |  |  |
| TEN_TUYEN | TEXT | Có |  |  |
| DON_VI_VAN_HANH | TEXT | Có |  |  |
| KHONG_GIAN_MA | TEXT | Có |  |  |

### DIEM_DUNG (873 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_DIEM_DUNG | INTEGER | Có | 1 |  |
| TEN_DIEM_DUNG | TEXT | Có |  |  |
| VI_DO | REAL | Có |  |  |
| KINH_DO | REAL | Có |  |  |
| VI_TRI_PHAM_VI | TEXT | Có |  |  |
| TRANG_THAI_TEN | TEXT | Có |  |  |
| TRANG_THAI_TOA_DO | TEXT | Có |  |  |

### HUONG_TUYEN (90 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_HUONG | INTEGER | Có | 1 |  |
| MA_TUYEN | INTEGER | Có |  | TUYEN_DUONG.MA_TUYEN |
| CHIEU_DI | TEXT | Có |  |  |
| MA_HUONG_GOC | TEXT | Có |  |  |
| MO_TA | TEXT | Không |  |  |
| LA_VONG | INTEGER | Có |  |  |
| SO_DIEM_DUNG | INTEGER | Có |  |  |
| CHU_KY_MAU | TEXT | Có |  |  |

### DIEM_DUNG_THEO_HUONG (4546 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_HUONG | INTEGER | Có | 1 | HUONG_TUYEN.MA_HUONG |
| THU_TU | INTEGER | Có | 2 |  |
| MA_DIEM_DUNG | INTEGER | Có |  | DIEM_DUNG.MA_DIEM_DUNG |

### LICH_HOAT_DONG (450 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_LICH | INTEGER | Có | 1 |  |
| MA_HUONG | INTEGER | Có |  | HUONG_TUYEN.MA_HUONG |
| NGAY_HOAT_DONG | TEXT | Có |  | LICH_DICH_VU.MA_DICH_VU |
| GIO_BAT_DAU | TEXT | Có |  |  |
| GIO_KET_THUC | TEXT | Có |  |  |
| GIAN_CACH_PHUT | REAL | Có |  |  |
| KHUNG_GIO | TEXT | Có |  | KHUNG_GIO.MA_KHUNG_GIO |
| GIAY_BAT_DAU | INTEGER | Có |  |  |
| GIAY_KET_THUC | INTEGER | Có |  |  |
| SO_CHUYEN | INTEGER | Có |  |  |
| TRANG_THAI | TEXT | Có |  |  |
| PHUONG_PHAP | TEXT | Có |  |  |

### THOI_GIAN_CHANG (22280 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_CHANG | INTEGER | Có | 1 |  |
| MA_HUONG | INTEGER | Có |  | HUONG_TUYEN.MA_HUONG |
| THU_TU_DAU | INTEGER | Có |  | DIEM_DUNG_THEO_HUONG.THU_TU |
| THU_TU_CUOI | INTEGER | Có |  | DIEM_DUNG_THEO_HUONG.THU_TU |
| KHUNG_GIO | TEXT | Có |  | KHUNG_GIO.MA_KHUNG_GIO |
| THOI_GIAN_PHUT | REAL | Có |  |  |
| CHIEU_DAI_KM | REAL | Không |  |  |
| TRANG_THAI | TEXT | Có |  |  |
| PHUONG_PHAP | TEXT | Có |  |  |

### BANG_GIA_VE (270 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_GIA_VE | INTEGER | Có | 1 |  |
| MA_TUYEN | INTEGER | Có |  | TUYEN_DUONG.MA_TUYEN |
| LOAI_VE | TEXT | Có |  |  |
| SO_TIEN | INTEGER | Có |  |  |
| PHAM_VI_TINH | TEXT | Có |  |  |
| HIEU_LUC_TU | TEXT | Có |  |  |
| HIEU_LUC_DEN | TEXT | Không |  |  |
| TRANG_THAI | TEXT | Có |  |  |

### KET_NOI_DI_BO (4082 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_KET_NOI | INTEGER | Có | 1 |  |
| MA_DIEM_DAU | INTEGER | Có |  | DIEM_DUNG.MA_DIEM_DUNG |
| MA_DIEM_CUOI | INTEGER | Có |  | DIEM_DUNG.MA_DIEM_DUNG |
| KHOANG_CACH_MET | REAL | Có |  |  |
| THOI_GIAN_GIAY | REAL | Có |  |  |
| DA_KIEM_CHUNG | INTEGER | Có |  |  |
| PHUONG_PHAP | TEXT | Có |  |  |
| TRANG_THAI | TEXT | Có |  |  |

### CHUYEN_XE (7146 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_CHUYEN | INTEGER | Có | 1 |  |
| MA_HUONG | INTEGER | Có |  | HUONG_TUYEN.MA_HUONG |
| KHONG_GIAN_MA | TEXT | Có |  |  |
| MA_CHUYEN_GOC | TEXT | Có |  |  |
| MA_DICH_VU | TEXT | Có |  | LICH_DICH_VU.MA_DICH_VU |
| GIAY_KHOI_HANH | INTEGER | Có |  |  |

### GIO_DUNG_CHUYEN (370626 dòng)

| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |
|---|---|---|---|---|
| MA_CHUYEN | INTEGER | Có | 1 | CHUYEN_XE.MA_CHUYEN |
| THU_TU | INTEGER | Có | 2 |  |
| GIAY_DEN | INTEGER | Có |  |  |
| GIAY_DI | INTEGER | Có |  |  |
