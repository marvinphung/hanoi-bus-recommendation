# Kiểm toán SQLite trước và sau bản V2

Cả hai phép đo truy vấn trực tiếp tệp lịch sử trong container đang phục vụ ứng dụng. Chạy từ gốc repository trước và sau khi dựng lại Docker, thay tên tệp đầu ra ở lần sau.

```sh
docker exec -i hanoi-bus-dss python - < qa/audit_database_v2.py > reports/final_revision/db_before.json
docker exec -i hanoi-bus-dss python - < qa/audit_database_v2.py > reports/final_revision/db_after.json
python3 reports/final_revision/db_audit_report.py
```

Hai ảnh chụp metadata và số dòng giống nhau. SHA-256 của tệp trong Docker là `ad403705576c37d47bfedd505b7686b9798876cc08edb7d8d9827a88ba68048b`. Không có bảng hoặc cột dành riêng cho mô phỏng ngừng tuyến. Không thực hiện migration và không thay đổi dữ liệu. SQLite có 21 bảng ứng dụng, 32 quan hệ và 34 cặp cột khóa ngoại. Bảng thống kê nội bộ sqlite_stat1 do ANALYZE tạo được tách khỏi hai sơ đồ. Lược đồ nghiệp vụ hiển thị 14 bảng và 26 quan hệ, kèm ghi chú 6 quan hệ ẩn. Chế độ đầy đủ bổ sung 7 bảng còn lại.

## Đánh giá từng bảng

Cột “Định tuyến” ghi nhận việc dùng trực tiếp để sinh hoặc đánh giá hành trình trong demo/dinh_tuyen.py. “Máy chủ” bao gồm truy vấn định tuyến, truy vấn riêng của demo/kham_pha_csdl.py và tra cứu tổng quát bằng tên bảng. “Dựng” chỉ công đoạn tạo và nạp dữ liệu trong scripts/build_database.py. Các bảng phụ thuộc là bảng con có FK, không suy diễn theo tên cột. Giữ cả hai nhóm trong tệp vận hành. Cách chia 14 và 7 áp dụng cho hiển thị và tài liệu. Nhóm 9 bảng tối thiểu trong scripts/common.py phục vụ kiểm tra đầu vào khi dựng dữ liệu, không giới hạn số bảng được tải vào ứng dụng.

| Bảng | Chức năng | Dòng | Định tuyến | Máy chủ | Dựng | Truy xuất nguồn | Bảng phụ thuộc | Giữ ở nhóm |
|---|---|---:|---|---|---|---|---|---|
| TUYEN_DUONG | Tra số hiệu và tên tuyến | 102 | Có | Định tuyến | Có | Nguồn, không gian mã | BANG_GIA_VE, HUONG_TUYEN, PHAM_VI_TUYEN | Nghiệp vụ |
| DIEM_DUNG | Tìm trạm lân cận | 6864 | Có | Định tuyến | Có | Nguồn tọa độ | DIEM_DUNG_CHI_TIET, DIEM_DUNG_THEO_HUONG, KET_NOI_DI_BO | Nghiệp vụ |
| HUONG_TUYEN | Phân biệt hướng và tuyến | 204 | Có | Định tuyến | Có | Mã hướng gốc | CHUYEN_XE, DIEM_DUNG_THEO_HUONG, LICH_HOAT_DONG, THOI_GIAN_CHANG | Nghiệp vụ |
| DIEM_DUNG_THEO_HUONG | Thứ tự lên xuống | 6864 | Có | Định tuyến | Có | Theo hướng và trạm | THOI_GIAN_CHANG | Nghiệp vụ |
| LICH_HOAT_DONG | Sinh thêm chuyến lịch lai | 1220 | Có | Định tuyến | Có | Trạng thái, cách ước lượng | — | Nghiệp vụ |
| THOI_GIAN_CHANG | Ước lượng giờ đến | 33300 | Có | Định tuyến | Có | Quan sát, cảnh báo | — | Nghiệp vụ |
| BANG_GIA_VE | Cộng vé lượt khi lên xe | 612 | Có | Định tuyến | Có | Qua chi tiết giá | GIA_VE_CHI_TIET | Nghiệp vụ |
| KET_NOI_DI_BO | Chuyển giữa hai trạm | 114854 | Có | Định tuyến | Có | Phương pháp, độ tin cậy | — | Nghiệp vụ |
| NGUON_DU_LIEU | Tra cứu xuất xứ | 6 | Không | Tổng quan | Có | Danh mục nguồn | CHUYEN_XE, DIEM_DUNG, GIA_VE_CHI_TIET, GIA_VE_TOAN_MANG, HUONG_TUYEN, KET_NOI_DI_BO, LICH_DICH_VU, LICH_HOAT_DONG, NGOAI_LE_LICH, NGUON_GOC_TRUONG, THOI_GIAN_CHANG, TUYEN_DUONG | Nghiệp vụ |
| KHUNG_GIO | Chọn khoảng giờ của chặng | 5 | Có | Định tuyến | Có | Nguồn khung | LICH_HOAT_DONG, THOI_GIAN_CHANG | Nghiệp vụ |
| LICH_DICH_VU | Xét thứ và ngày hiệu lực | 1 | Có | Định tuyến | Có | Nguồn và cờ lịch sử | CHUYEN_XE, LICH_HOAT_DONG, NGOAI_LE_LICH | Nghiệp vụ |
| NGOAI_LE_LICH | Điều chỉnh ngày phục vụ | 0 | Có | Định tuyến | Có | Nguồn ngoại lệ | — | Nghiệp vụ |
| CHUYEN_XE | Gắn chuyến với hướng và lịch | 8619 | Có | Định tuyến | Có | Mã chuyến gốc | GIO_DUNG_CHUYEN | Nghiệp vụ |
| GIO_DUNG_CHUYEN | Tính giờ lên, xuống và chờ | 281558 | Có | Định tuyến | Có | Thứ tự gốc | — | Nghiệp vụ |
| THONG_TIN_BO_DU_LIEU | Đọc chế độ và phiên bản | 9 | Không | Tổng quan | Có | Siêu dữ liệu bộ | — | Bổ trợ |
| DIEM_DUNG_CHI_TIET | Đối soát tên, phạm vi | 6864 | Không | Tra cứu | Có | Tên gốc, chất lượng | — | Bổ trợ |
| GIA_VE_CHI_TIET | Đơn vị, cự ly và hiệu lực | 612 | Không | Chi tiết tuyến | Có | Căn cứ, độ tin cậy | — | Bổ trợ |
| GIA_VE_TOAN_MANG | Tham khảo vé toàn mạng | 5 | Không | Tra cứu | Có | Hiệu lực và nguồn giá | — | Bổ trợ |
| PHAM_VI_TUYEN | Kiểm tra lọc Vành đai 3 | 112 | Không | Tra cứu | Có | Chứng cứ giữ hay loại | — | Bổ trợ |
| BAN_DO_MA | Ánh xạ mã nội bộ | 15789 | Không | Tra cứu | Có | Không gian và mã gốc | — | Bổ trợ |
| NGUON_GOC_TRUONG | Kiểm toán từng cột | 21 | Không | Tra cứu | Có | Phương pháp, số dòng | — | Bổ trợ |

## Kiểm tra ràng buộc

- Hai bản JSON lưu DDL từ sqlite_master, table_xinfo gồm kiểu, khả năng NULL và vị trí PK, index_list, index_info và foreign_key_list. Kiểm thử qa/test_schema.py dựng SQL vào bộ nhớ và đối chiếu toàn bộ bảng cùng chỉ mục khai báo với hai bộ SQLite. Các kết nối demo và pipeline bật PRAGMA foreign_keys. Hàm connect trong scripts/common.py xác nhận giá trị 1, scripts/build_database.py kiểm tra lại trước khi thay tệp. Bộ nhớ đệm địa chỉ có CSDL riêng.
- integrity_check trả về ok, foreign_key_check không có dòng lỗi. DIEM_DUNG_THEO_HUONG có PK (MA_HUONG, THU_TU). THOI_GIAN_CHANG có hai FK ghép (MA_HUONG, THU_TU_DAU) và (MA_HUONG, THU_TU_CUOI) tới PK trên. Không có chặng vi phạm điều kiện chỉ số cuối bằng chỉ số đầu cộng một. MA_DIEM_DAU và MA_DIEM_CUOI ở KET_NOI_DI_BO là hai FK riêng.
- Đối chiếu 281.558 dòng giờ dừng của 8.619 chuyến theo MA_CHUYEN, MA_HUONG và THU_TU. Không có vị trí thừa, thiếu, ngược giờ, thiếu giờ đến hoặc đi, hay hướng không liên tục. GIO_DUNG_CHUYEN chỉ khai báo FK tới CHUYEN_XE. Phép nối với vị trí trên hướng được kiểm tra bằng nghiệp vụ và kiểm thử, không phải FK trực tiếp. Không loại bảng NGOAI_LE_LICH dù tập lịch sử hiện không có ngoại lệ.
- DIEM_DUNG_CHI_TIET và GIA_VE_CHI_TIET giới hạn mỗi trạm hoặc mỗi giá ở tối đa một bản ghi chi tiết. PHAM_VI_TUYEN.MA_TUYEN và NGUON_GOC_TRUONG.MA_NGUON cho phép NULL. TUYEN_DUONG đặt UNIQUE trên cặp (KHONG_GIAN_MA, SO_HIEU_TUYEN), không áp đặt duy nhất riêng từng trường.
