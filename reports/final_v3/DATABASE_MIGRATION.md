# Chuyển đổi SQLite V3

Hai bộ dữ liệu dùng chung lược đồ. Bản V2 nằm ở commit `60fb60cde67f66e7724e3abeccbdf3068fc9a2d9`. Đặt hai tệp SQLite của commit đó trong thư mục riêng, chạy `python scripts/migrate_v3.py THU_MUC_V2` từ gốc dự án đã cài requirements.txt. Chỉ chuyển khi bảng ngoại lệ rỗng.

## Chín bảng đã loại bỏ

Trong data/metadata/real và data/metadata/synthetic, NGUON_DU_LIEU và THONG_TIN_BO_DU_LIEU chuyển thành JSON. BAN_DO_MA, NGUON_GOC_TRUONG, PHAM_VI_TUYEN, GIA_VE_TOAN_MANG, GIA_VE_CHI_TIET và DIEM_DUNG_CHI_TIET lưu dưới dạng CSV cùng tên viết thường. Chỉ các trường cần cho hiển thị và tính vé được nhập lại vào hai bảng chính. NGOAI_LE_LICH rỗng và đã bỏ. Lịch áp dụng theo thứ và thời hạn. Hai tệp kiem_tra_chang.csv và kiem_tra_di_bo.csv lưu thông tin kiểm toán.

## xe_buyt_ha_noi.sqlite3

| Bảng | Trước | Sau | Bỏ cột | Thêm cột |
|---|---:|---:|---|---|
| KHUNG_GIO | 5 | 5 | — | — |
| LICH_DICH_VU | 1 | 1 | GHI_CHU, MA_NGUON | — |
| TUYEN_DUONG | 102 | 102 | MA_NGUON | — |
| DIEM_DUNG | 6864 | 6864 | MA_NGUON | TRANG_THAI_TEN, TRANG_THAI_TOA_DO, VI_TRI_PHAM_VI |
| HUONG_TUYEN | 204 | 204 | MA_NGUON | — |
| DIEM_DUNG_THEO_HUONG | 6864 | 6864 | — | — |
| LICH_HOAT_DONG | 1220 | 1220 | MA_NGUON | — |
| THOI_GIAN_CHANG | 33300 | 33300 | CANH_BAO, KC_HAVERSINE_M, MA_NGUON, SO_QUAN_SAT, THOI_GIAN_NGUON_PHUT | — |
| BANG_GIA_VE | 612 | 612 | — | HIEU_LUC_DEN, HIEU_LUC_TU, PHAM_VI_TINH, TRANG_THAI |
| KET_NOI_DI_BO | 114854 | 114854 | CANH_BAO, KHOANG_CACH_THANG_MET, MA_NGUON | — |
| CHUYEN_XE | 8619 | 8619 | MA_NGUON | — |
| GIO_DUNG_CHUYEN | 281558 | 281558 | THU_TU_GOC | — |

integrity_check trả về ok. Không có vi phạm khóa ngoại, giờ dừng thiếu hoặc sai vị trí trên hướng. Bản dựng ngoại tuyến trùng từng byte. SHA-256 `1a090e43b727cf47769b80353fa36d52f2e589bec7b8bc5fbe1eda4fd10c635e`.

## xe_buyt_ha_noi_mo_phong.sqlite3

| Bảng | Trước | Sau | Bỏ cột | Thêm cột |
|---|---:|---:|---|---|
| KHUNG_GIO | 5 | 5 | — | — |
| LICH_DICH_VU | 1 | 1 | GHI_CHU, MA_NGUON | — |
| TUYEN_DUONG | 45 | 45 | MA_NGUON | — |
| DIEM_DUNG | 873 | 873 | MA_NGUON | TRANG_THAI_TEN, TRANG_THAI_TOA_DO, VI_TRI_PHAM_VI |
| HUONG_TUYEN | 90 | 90 | MA_NGUON | — |
| DIEM_DUNG_THEO_HUONG | 4546 | 4546 | — | — |
| LICH_HOAT_DONG | 450 | 450 | MA_NGUON | — |
| THOI_GIAN_CHANG | 22280 | 22280 | CANH_BAO, KC_HAVERSINE_M, MA_NGUON, SO_QUAN_SAT, THOI_GIAN_NGUON_PHUT | — |
| BANG_GIA_VE | 270 | 270 | — | HIEU_LUC_DEN, HIEU_LUC_TU, PHAM_VI_TINH, TRANG_THAI |
| KET_NOI_DI_BO | 4082 | 4082 | CANH_BAO, KHOANG_CACH_THANG_MET, MA_NGUON | — |
| CHUYEN_XE | 7146 | 7146 | MA_NGUON | — |
| GIO_DUNG_CHUYEN | 370626 | 370626 | THU_TU_GOC | — |

integrity_check trả về ok. Không có vi phạm khóa ngoại, giờ dừng thiếu hoặc sai vị trí trên hướng. Bản dựng ngoại tuyến trùng từng byte. SHA-256 `26573f1d28526dc27648a252f9eb26fc3727dcbc96b86a1549e0caf9f968bb52`.
