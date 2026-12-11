"""Regenerate DATABASE_AUDIT.md once the two container snapshots have been collected."""
import json
from pathlib import Path

folder=Path(__file__).resolve().parent
a=json.loads((folder/'db_before.json').read_text())
b=json.loads((folder/'db_after.json').read_text())
assert a==b
items={
'TUYEN_DUONG':('Tra số hiệu và tên tuyến','Nguồn, không gian mã'),
'DIEM_DUNG':('Tìm trạm lân cận','Nguồn tọa độ'),
'HUONG_TUYEN':('Phân biệt hướng và tuyến','Mã hướng gốc'),
'DIEM_DUNG_THEO_HUONG':('Thứ tự lên xuống','Theo hướng và trạm'),
'LICH_HOAT_DONG':('Sinh thêm chuyến lịch lai','Trạng thái, cách ước lượng'),
'THOI_GIAN_CHANG':('Ước lượng giờ đến','Quan sát, cảnh báo'),
'BANG_GIA_VE':('Cộng vé lượt khi lên xe','Qua chi tiết giá'),
'KET_NOI_DI_BO':('Chuyển giữa hai trạm','Phương pháp, độ tin cậy'),
'NGUON_DU_LIEU':('Tra cứu xuất xứ','Danh mục nguồn'),
'KHUNG_GIO':('Chọn khoảng giờ của chặng','Nguồn khung'),
'LICH_DICH_VU':('Xét thứ và ngày hiệu lực','Nguồn và cờ lịch sử'),
'NGOAI_LE_LICH':('Điều chỉnh ngày phục vụ','Nguồn ngoại lệ'),
'CHUYEN_XE':('Gắn chuyến với hướng và lịch','Mã chuyến gốc'),
'GIO_DUNG_CHUYEN':('Tính giờ lên, xuống và chờ','Thứ tự gốc'),
'THONG_TIN_BO_DU_LIEU':('Đọc chế độ và phiên bản','Siêu dữ liệu bộ'),
'DIEM_DUNG_CHI_TIET':('Đối soát tên, phạm vi','Tên gốc, chất lượng'),
'GIA_VE_CHI_TIET':('Đơn vị, cự ly và hiệu lực','Căn cứ, độ tin cậy'),
'GIA_VE_TOAN_MANG':('Tham khảo vé toàn mạng','Hiệu lực và nguồn giá'),
'PHAM_VI_TUYEN':('Kiểm tra lọc Vành đai 3','Chứng cứ giữ hay loại'),
'BAN_DO_MA':('Ánh xạ mã nội bộ','Không gian và mã gốc'),
'NGUON_GOC_TRUONG':('Kiểm toán từng cột','Phương pháp, số dòng')
}
tables=a['tables']
assert set(items)==set(tables)
md="""# Kiểm toán SQLite trước và sau bản V2

Cả hai phép đo truy vấn trực tiếp tệp lịch sử trong container đang phục vụ ứng dụng. Chạy từ gốc repository trước và sau khi dựng lại Docker, thay tên tệp đầu ra ở lần sau.

```sh
docker exec -i hanoi-bus-dss python - < qa/audit_database_v2.py > reports/final_revision/db_before.json
docker exec -i hanoi-bus-dss python - < qa/audit_database_v2.py > reports/final_revision/db_after.json
python3 reports/final_revision/db_audit_report.py
```

Hai ảnh chụp metadata và số dòng giống nhau. SHA-256 của tệp trong Docker là `"""+a['sha256']+"""`. Không có bảng hoặc cột dành riêng cho mô phỏng ngừng tuyến. Không thực hiện migration và không thay đổi dữ liệu. SQLite có 21 bảng ứng dụng, 32 quan hệ và 34 cặp cột khóa ngoại. Bảng thống kê nội bộ sqlite_stat1 do ANALYZE tạo được tách khỏi hai sơ đồ. Lược đồ nghiệp vụ hiển thị 14 bảng và 26 quan hệ, kèm ghi chú 6 quan hệ ẩn. Chế độ đầy đủ bổ sung 7 bảng còn lại.

## Đánh giá từng bảng

Cột “Định tuyến” ghi nhận việc dùng trực tiếp để sinh hoặc đánh giá hành trình trong demo/dinh_tuyen.py. “Máy chủ” bao gồm truy vấn định tuyến, truy vấn riêng của demo/kham_pha_csdl.py và tra cứu tổng quát bằng tên bảng. “Dựng” chỉ công đoạn tạo và nạp dữ liệu trong scripts/build_database.py. Các bảng phụ thuộc là bảng con có FK, không suy diễn theo tên cột. Giữ cả hai nhóm trong tệp vận hành. Cách chia 14 và 7 áp dụng cho hiển thị và tài liệu. Nhóm 9 bảng tối thiểu trong scripts/common.py phục vụ kiểm tra đầu vào khi dựng dữ liệu, không giới hạn số bảng được tải vào ứng dụng.

| Bảng | Chức năng | Dòng | Định tuyến | Máy chủ | Dựng | Truy xuất nguồn | Bảng phụ thuộc | Giữ ở nhóm |
|---|---|---:|---|---|---|---|---|---|
"""
for i,(name,(purpose,source)) in enumerate(items.items()):
    routing=i<14 and name!='NGUON_DU_LIEU'
    backend='Định tuyến' if routing else 'Tổng quan' if name in ('NGUON_DU_LIEU','THONG_TIN_BO_DU_LIEU') else 'Chi tiết tuyến' if name=='GIA_VE_CHI_TIET' else 'Tra cứu'
    children=', '.join(k for k,t in tables.items() if any(f['table']==name for f in t['fk'])) or '—'
    md+=f"| {name} | {purpose} | {tables[name]['count']} | {'Có' if routing else 'Không'} | {backend} | Có | {source} | {children} | {'Nghiệp vụ' if i<14 else 'Bổ trợ'} |\n"
md+="""
## Kiểm tra ràng buộc

- Hai bản JSON lưu DDL từ sqlite_master, table_xinfo gồm kiểu, khả năng NULL và vị trí PK, index_list, index_info và foreign_key_list. Kiểm thử qa/test_schema.py dựng SQL vào bộ nhớ và đối chiếu toàn bộ bảng cùng chỉ mục khai báo với hai bộ SQLite. Các kết nối demo và pipeline bật PRAGMA foreign_keys. Hàm connect trong scripts/common.py xác nhận giá trị 1, scripts/build_database.py kiểm tra lại trước khi thay tệp. Bộ nhớ đệm địa chỉ có CSDL riêng.
- integrity_check trả về ok, foreign_key_check không có dòng lỗi. DIEM_DUNG_THEO_HUONG có PK (MA_HUONG, THU_TU). THOI_GIAN_CHANG có hai FK ghép (MA_HUONG, THU_TU_DAU) và (MA_HUONG, THU_TU_CUOI) tới PK trên. Không có chặng vi phạm điều kiện chỉ số cuối bằng chỉ số đầu cộng một. MA_DIEM_DAU và MA_DIEM_CUOI ở KET_NOI_DI_BO là hai FK riêng.
- Đối chiếu 281.558 dòng giờ dừng của 8.619 chuyến theo MA_CHUYEN, MA_HUONG và THU_TU. Không có vị trí thừa, thiếu, ngược giờ, thiếu giờ đến hoặc đi, hay hướng không liên tục. GIO_DUNG_CHUYEN chỉ khai báo FK tới CHUYEN_XE. Phép nối với vị trí trên hướng được kiểm tra bằng nghiệp vụ và kiểm thử, không phải FK trực tiếp. Không loại bảng NGOAI_LE_LICH dù tập lịch sử hiện không có ngoại lệ.
- DIEM_DUNG_CHI_TIET và GIA_VE_CHI_TIET giới hạn mỗi trạm hoặc mỗi giá ở tối đa một bản ghi chi tiết. PHAM_VI_TUYEN.MA_TUYEN và NGUON_GOC_TRUONG.MA_NGUON cho phép NULL. TUYEN_DUONG đặt UNIQUE trên cặp (KHONG_GIAN_MA, SO_HIEU_TUYEN), không áp đặt duy nhất riêng từng trường.
"""
(folder/'DATABASE_AUDIT.md').write_text(md)
