# Hà Nội Bus DSS — IT4341, Nhóm 4

**Đại học Bách khoa Hà Nội · Hệ trợ giúp quyết định · GV Trần Đình Khang**  
Nguyễn Quang Dũng · Trương Nguyên Minh · Trần Sỹ Nguyên · Phùng Minh Vũ.

## Chạy demo bằng Docker Compose

Từ thư mục gốc dự án, chạy:

```bash
docker compose up -d --build
docker compose ps
```

Mở [Tìm lộ trình](http://localhost:8000/), [Quy trình xử lý](http://localhost:8000/workflow) hoặc [Cơ sở dữ liệu](http://localhost:8000/database). Docker chỉ công bố cổng trên 127.0.0.1. Nếu cổng bận, đặt `HANOIBUS_PORT=8001` trong `.env` rồi dùng cổng tương ứng. Các giá trị mẫu nằm trong `.env.example`.

```bash
docker compose logs -f
docker compose restart
docker compose down
docker compose --profile test run --build --rm tests
```

Lần build đầu có thể cần Internet để tải ảnh nền Python. Ảnh runtime gồm Python chuẩn, hai SQLite, thư viện frontend vendored, nền đường và nét tuyến. SQLite chỉ đọc gồm 12 bảng. Danh sách bảng và sơ đồ quan hệ lấy trực tiếp từ SQLite. Thông tin nguồn được lưu ngoài CSDL trong thư mục `data/metadata/`. Volume `cache` lưu riêng cache Photon. `docker compose down` giữ volume; thêm `-v` sẽ xóa cache. Cơ sở dữ liệu gốc ở thư mục dự án và bản sao trong ảnh.

Nền chi tiết mặc định dùng tile từ OpenStreetMap Deutschland có ghi công. Khi mạng chậm hoặc không khả dụng, Leaflet vẫn hiển thị nền đường cục bộ và nét tuyến. Có thể tắt nền trực tuyến trong **Lớp bản đồ** hoặc để trống `HANOIBUS_TILE_URL`. Autocomplete dùng dữ liệu cục bộ. Nút **Tìm địa chỉ trực tuyến** mới gửi truy vấn đến Photon. Lịch xe mô phỏng dùng ngày 12/06/2018.

### Chạy trực tiếp trong môi trường phát triển

Python 3.10 trở lên. Từ thư mục gốc chạy `python3 -m demo.may_chu` hoặc `bash khoi_chay_demo.sh`. Mở cổng 8000, dừng bằng Ctrl+C. Có thể chỉ định `--port 8080`.

### Kịch bản bảo vệ bài tập lớn (3–5 phút)

1. Mở [Bách khoa → UET](http://localhost:8000/?kich_ban=HUST_UET) lúc 07:30. Với trọng số cân bằng, hệ thống đề xuất tuyến 26.
2. Bấm **Ưu tiên thời gian** để dành 90% trọng số cho thời gian. Thử tiếp 100% thời gian và 0% cho ba tiêu chí còn lại để thấy đề xuất chuyển sang 25 → 32.
3. Mở **Điều kiện nâng cao & kịch bản**, chọn KB14 (Ngã Tư Sở → Hồ Tây, đường Thanh Niên) và bấm tìm. Chọn một phương án có chuyển tuyến, xem từng chặng, các trạm, thời gian chờ và đệm chuyển tuyến. Bấm vào phương án để hiển thị tuyến tương ứng trên bản đồ.
4. Chọn lại HUST_UET, đặt trọng số cân bằng. Bật **Lọc Pareto** để so sánh số hành trình được giữ với khi tắt.
5. Chọn KB11 (23:30) và tìm lại: không có hành trình thỏa điều kiện. KB08 không có trạm đích trong bán kính 600 m với tọa độ mẫu; KB14 là kịch bản thay thế.
6. Chuyển sang tab **Quy trình xử lý**, bấm từng nút để xem dữ liệu thực thi. Bấm **Chạy lại quy trình** để theo dõi lại các bước; chọn nút TOPSIS để xem trọng số chuẩn hóa, chuẩn cột, nghiệm lý tưởng, ma trận có trọng số và S+/S-/q. Có thể xuất CSV. Có thể chọn điểm A/B bất kỳ bằng nút cạnh ô địa điểm rồi bấm bản đồ.

## Thuật toán

- Nạp toàn bộ CSDL `database/xe_buyt_ha_noi.sqlite3` ở chế độ chỉ đọc. Giữ nguyên 102 tuyến, 204 hướng và 6.864 điểm dừng, bao gồm các phần tuyến ngoài Vành đai 3. Không cần chạy lại bộ thu thập dữ liệu.
- Đồ thị trạng thái: mỗi điểm dừng ngoài xe và mỗi vị trí theo hướng tuyến là một đỉnh. Cạnh đi bộ lấy từ bảng `KET_NOI_DI_BO`; cạnh đi xe theo thứ tự `DIEM_DUNG_THEO_HUONG`. Cạnh lên/xuống và cạnh theo từng chuyến được biểu diễn ngầm khi duyệt.
- Định tuyến theo vòng, mỗi vòng là một lượt lên xe. Nhãn gồm thời điểm đến, tổng quãng đường đi bộ, tổng tiền và dấu vết hành trình. Số vòng xác định số lần chuyển tuyến. Với một vị trí lên xe và thời điểm sẵn sàng, tìm chuyến khởi hành không sớm hơn thời điểm đó, chọn chuyến đến sớm nhất ở mỗi vị trí xuống xe phía sau (có xử lý chuyến sau đến trước).
- Sử dụng lịch chi tiết `CHUYEN_XE`, `GIO_DUNG_CHUYEN`, `LICH_DICH_VU`. Ngày phục vụ dùng khoảng ngày hiệu lực và thứ trong tuần, không xử lý ngày lễ hoặc ngày đặc biệt. Chế độ lịch lai bổ sung các chuyến xuất phát cách nhau `GIAN_CACH_PHUT` trong các cửa sổ ước lượng; giờ đến trạm sau tính bằng `THOI_GIAN_CHANG` theo khung giờ. Chế độ chỉ GTFS không sinh thêm chuyến. Không dùng h/2 để khẳng định bắt kịp chuyến cuối.
- Lọc các nhãn bị vượt trội, giữ tối đa 10 nhãn khi giao diện gửi loc_pareto (5 với API cũ) tại mỗi điểm dừng mỗi vòng; sau khi xuống xe cho phép đi bộ qua tối đa một liên kết trước lượt lên xe tiếp theo. Đệm chuyển tuyến 60 giây. Tính điểm đi/đến bằng bán kính tìm trạm và khoảng cách Haversine × 1,3; vận tốc đi bộ 1,33 m/s.
- Lọc giới hạn T, N, D, C; lọc Pareto khi bật trên tập ứng viên tìm được. TOPSIS chuẩn hóa vector, nhân trọng số, lấy min/max theo từng tiêu chí chi phí, tính khoảng cách Euclid và q. Cột toàn 0 đóng góp 0; nếu các phương án đồng nhất trên tiêu chí có trọng số, q=0,5 và đồng hạng về điểm (thứ tự hiển thị phụ theo T,N,D,C).
- API thường có bộ nhớ đệm tập ứng viên. Giao diện dùng API luồng sự kiện, tái sử dụng tối đa bốn tập ứng viên khi đổi trọng số hoặc bật tắt Pareto. Tập ứng viên không phụ thuộc trọng số.

## Cấu trúc demo

| Tệp | Chức năng |
|---|---|
| `demo/dinh_tuyen.py` | Đồ thị, lịch chuyến, thuật toán theo vòng, Pareto và TOPSIS |
| `demo/may_chu.py` | HTTP API cục bộ và phục vụ giao diện |
| `demo/static/` | HTML/CSS/JS, Leaflet, Cytoscape, nền đường và nét tuyến OSM |
| `demo/tao_ban_do.py` | Tạo nền từ cache OSM (chỉ bản đầy đủ có cache gốc) |
| `demo/kiem_thu.py` | 12 bài kiểm thử và chạy 13 kịch bản KB |
| `reports/final_v3/TEST_RESULTS.md` | Kết quả thực nghiệm trên CSDL |
| `reports/final_v3/FINAL_REPORT.md` | Tóm tắt kết quả, quyết định thiết kế và hạn chế |
| `database/xe_buyt_ha_noi.sqlite3` | CSDL lai lịch sử đã có dữ liệu |
| `database/schema_sqlite.sql` / `so_do_ERD.mmd` | Lược đồ và ERD nguồn |
| `reports/final_v3/DATABASE_MIGRATION.md` | Kiểm toán cấu trúc và toàn vẹn SQLite |

API: GET `/api/health`, GET `/api/init`, POST `/api/search`, POST `/api/search-stream` (NDJSON). Ví dụ:

```bash
curl -X POST http://127.0.0.1:8000/api/search \
  -H 'Content-Type: application/json' \
  -d '{"diem_di":[21.005,105.8436],"diem_den":[20.9806,105.8413],"gio":"07:30","loc_pareto":false,"trong_so":[40,20,25,15],"chuyen_tuyen":2,"di_bo":1600,"ngan_sach":35000}'
```

Các tham số tùy chọn: `ban_kinh` (100–1500 m), `thoi_gian` (15–360 phút), `loc_pareto` (Boolean), `che_do` (`lai` hoặc `nguon`).

## Kiểm thử

```bash
python3 -m demo.kiem_thu
```

Dữ liệu SQLite đã sẵn sàng để chạy demo. Xem README.md và requirements.txt khi cần chạy lại quy trình xây dựng dữ liệu.

## Giới hạn (cần nói khi bảo vệ)

- Đây là dữ liệu lịch sử World Bank Hanoi GTFS 2018 + ước lượng, không phải xe buýt hiện hành. Mốc ngày dịch vụ mặc định 12/06/2018, giá vé lượt lịch sử theo CSDL. Không tự động chuyển lịch 2018 thành lịch hiện tại. Tên trạm và hình học tuyến là xấp xỉ.
- Lịch lai là lịch mô hình, không dự báo GPS hay thời gian thực. Giá vé, thời gian chặng, liên kết đi bộ có dữ liệu ước lượng. Đường đi bộ từ tọa độ đến trạm dùng Haversine × 1,3, không phải định tuyến đường bộ chính xác. Hình học xe buýt khớp mạng đường OSM khi khả thi. Nét đứt biểu thị chặng dự phòng giữa hai điểm dừng. Các đoạn đi bộ vẫn là ước lượng.
- Giới hạn nhãn và số lần chuyển tuyến giúp demo nhanh, không bảo đảm duyệt mọi phương án Pareto tối ưu toàn cục. Không cho nối chuỗi nhiều cạnh đi bộ giữa hai lượt xe. Không hỗ trợ hành trình hoàn toàn đi bộ, lịch thời gian thực, vé tháng hay định tuyến liên ngày. Thời điểm hiển thị dựa trên ngày dịch vụ cố định.
- Nguồn: [World Bank Hanoi GTFS](https://datacatalog.worldbank.org/search/dataset/0038236/hanoi-vietnam-general-transit-feed-specification-gtfs) (CC BY 4.0); [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL; cache 18/05/2026). Xem báo cáo và metadata nguồn gốc đi kèm để biết chi tiết.

## Quy trình xử lý

Mỗi yêu cầu giao diện gọi `POST /api/search-stream`, nhận từng dòng JSON theo trình tự thực thi. Các sự kiện có `nut`, `trang_thai`, `du_lieu`, `ms` (thời gian tính từ đầu yêu cầu). Bước tìm đường phát thêm một sự kiện `progress` mỗi vòng; thời gian từng vòng ghi tại điểm hoàn tất duyệt xe và thu ứng viên, chưa tính việc chuẩn bị liên kết đi bộ cho vòng sau. Khi thiếu trạm hoặc không có hành trình, các bước không cần thực hiện được đánh dấu bỏ qua. Bước CSDL sử dụng đồ thị đã nạp, không giả lập đọc lại DB.

Bấm **Xuất nhật ký** để lưu các sự kiện JSON của lần chạy cuối. Đây là workflow quan sát và phân tích, không phải một bản cài n8n hay trình thiết kế luồng tùy ý.

## Bằng chứng nghiệm thu

Xem [kết quả kiểm tra](reports/final_v3/TEST_RESULTS.md) và [tổng kết nghiệm thu](reports/final_v3/FINAL_REPORT.md) để tái lập kết quả đã đo trên ngày lịch sử 12/06/2018. Demo ngoại tuyến chỉ cần Python chuẩn; cài phụ thuộc phát triển khi chạy kiểm tra pipeline hoặc Chrome E2E.

## Thử độ đa dạng và lọc Pareto

Mở [Bách khoa → UET, 07:30](http://localhost:8000/?kich_ban=HUST_UET). Công tắc **Lọc Pareto** mặc định tắt. Tắt sẽ xếp hạng toàn bộ ứng viên khả thi sau loại trùng. Bật chỉ xếp hạng các ứng viên không bị vượt trội. Công tắc giữ tọa độ và điều kiện, dùng lại ứng viên nếu còn trong cache. Thẻ ban đầu ưu tiên chuỗi tuyến khác nhau, hạng TOPSIS đầy đủ vẫn có trong workflow.

`POST /api/search` và `POST /api/search-stream` nhận Boolean `loc_pareto`. Gửi rõ `false` hoặc `true` để dùng mô hình mới. Bỏ trường giữ hành vi API cũ. Đặt `HANOIBUS_DISPLAY_DETOUR_RATIO` trong `.env` để chỉnh ngưỡng thời gian của thẻ bổ sung, giá trị mặc định 1,6. [Nghiệm thu](reports/final_v3/FINAL_REPORT.md).
