# Hệ trợ giúp lựa chọn lộ trình xe buýt tại Hà Nội

**Hệ trợ giúp quyết định – IT4341 · Nhóm 4**  
Trường Công nghệ Thông tin và Truyền thông, Đại học Bách khoa Hà Nội  
Giảng viên hướng dẫn Trần Đình Khang

| Họ và tên | MSSV |
|---|---|
| Nguyễn Quang Dũng | 20230020 |
| Trương Nguyên Minh | 20230052 |
| Trần Sỹ Nguyên | 20235181 |
| Phùng Minh Vũ | 20235252 |

Ứng dụng giúp hành khách so sánh thời gian, số lần đổi xe, quãng đi bộ và tiền vé. Mạng xe buýt và lịch phục vụ dựa trên **dữ liệu lịch sử năm 2018**. Kết quả chỉ phục vụ học tập và thực nghiệm.

## Báo cáo nộp cuối cùng

[Bản PDF chính thức, 23 trang](reports/academic_report/Bao_cao_IT4341_Nhom4_FINAL.pdf) · [Tải ZIP Overleaf](reports/academic_report/Bao_cao_IT4341_Nhom4_Overleaf_FINAL.zip) · [Mã nguồn LaTeX](reports/academic_report/main.tex)

## Chạy bằng Docker Compose

**Bản demo chạy ngay sau khi clone, không cần API key, tệp khóa hay tệp `.env`.** Docker Compose đã có cấu hình mặc định cho bản đồ OpenStreetMap, tìm địa điểm bằng Photon và hai cơ sở dữ liệu SQLite.

Cài Docker có Compose, mở terminal và chạy

```bash
git clone https://github.com/marvinphung/hanoi-bus-recommendation.git
cd hanoi-bus-recommendation
docker compose up -d --build
docker compose ps
```

Khi dịch vụ báo healthy, mở [trang chủ](http://localhost:8000). Hai tệp SQLite đã có sẵn. Lần dựng đầu cần mạng để tải ảnh Python. Dừng bằng `docker compose down`.

### Tạo tệp môi trường khi cần đổi cấu hình

Nếu cổng 8000 đang bận hoặc cần đổi dịch vụ bản đồ, hãy sao chép [tệp mẫu](.env.example) trong thư mục chứa `docker-compose.yml`. Bỏ qua bước sao chép nếu đã có `.env`.

- Linux hoặc macOS dùng `cp .env.example .env`.
- Windows PowerShell dùng `Copy-Item .env.example .env`.

Ví dụ, sửa dòng đầu trong `.env` thành `HANOIBUS_PORT=8080`, lưu tệp rồi chạy `docker compose up -d`. Mở [localhost trên cổng 8080](http://localhost:8080) khi dịch vụ báo healthy.

Có thể giữ nguyên các biến còn lại. `HANOIBUS_TILE_URL` và `HANOIBUS_TILE_ATTRIBUTION` đặt địa chỉ và dòng ghi nguồn bản đồ. `HANOIBUS_GEOCODER` đặt địa chỉ tra cứu địa điểm. `HANOIBUS_DISPLAY_DETOUR_RATIO` điều chỉnh cách chọn hành trình hiển thị. Trình duyệt nhận được URL bản đồ, vì vậy tránh đặt khóa bí mật trong URL này.

## Ba ca sử dụng

1. **UC-01 · Tìm và đề xuất hành trình.** Mở [Bách khoa → Đại học Công nghệ](http://localhost:8000/?kich_ban=HUST_UET) lúc 07:30 ngày 12/06/2018. Chọn lịch lai, ưu tiên cân bằng và tắt Pareto.
2. **UC-02 · Điều chỉnh mức độ ưu tiên.** Thử bật lọc Pareto, sau đó tắt và đặt trọng số thời gian 100%, ba trọng số còn lại 0%. Quan sát thay đổi thứ hạng.
3. **UC-03 · Xem chi tiết và so sánh.** Chọn lại cấu hình cân bằng, bật Pareto và so sánh tuyến 26 với hành trình 25 → 32 qua Kim Mã.

![Bản đồ và các phương án](reports/academic_report/figures/demo/uc01_tim_lo_trinh.png)

## Ba giao diện và phương pháp

- [Tìm lộ trình](http://localhost:8000/) hiển thị các chặng và thẻ gợi ý trên bản đồ. Vị trí thẻ có thể khác hạng toàn tập để ưu tiên các chuỗi tuyến khác nhau.
- [Quy trình xử lý](http://localhost:8000/workflow) cho xem từng bước tìm đường, lọc và xếp hạng. Mỗi vòng mở rộng thêm một lượt lên xe. Tại mỗi trạm, thuật toán giữ nhiều nhãn theo giờ đến, đi bộ và chi phí. Giới hạn 10 nhãn mỗi pha và vòng có thể làm mất một số hành trình.
- [Cơ sở dữ liệu](http://localhost:8000/database) hỗ trợ tra cứu chỉ đọc, xem khóa và sơ đồ của 12 bảng nghiệp vụ với 16 quan hệ khóa ngoại.

Pareto loại phương án bị phương án khác vượt trội khi bật lọc. TOPSIS chuẩn hóa lại bốn tiêu chí cần giảm trên tập còn lại và xếp theo độ gần nghiệm lý tưởng. Điểm giữa hai tập khác nhau không cùng hệ quy chiếu.

![Các bước tính](reports/academic_report/figures/demo/workflow_tong_the.png)
![Ma trận TOPSIS](reports/academic_report/figures/demo/workflow_topsis.png)

## Kiểm thử và cấu trúc

```bash
docker compose --profile test run --build --rm tests
```

- `demo/` chứa máy chủ, định tuyến, Pareto, TOPSIS và tài nguyên web trong `static/`.
- `database/` chứa SQLite và lược đồ. `data/` chứa dữ liệu nguồn, dữ liệu xử lý, dữ liệu mô phỏng riêng và kịch bản.
- `scripts/` và `config/` chứa quy trình dựng dữ liệu, cấu hình và giả thiết. Chỉ khi cần tạo lại dữ liệu, cài requirements.txt rồi chạy `python scripts/build_all.py --offline` trong bản sao riêng.
- `tests/` và `qa/` chứa kiểm thử. `reports/academic_report/` chứa mã LaTeX, sơ đồ, ảnh chụp và mã sinh hình. `reports/final_v3/` lưu kết quả kiểm chứng.

## Nguồn và giới hạn

- © World Bank Group, [Hanoi GTFS 0038236](https://datacatalog.worldbank.org/search/dataset/0038236/hanoi-vietnam-general-transit-feed-specification-gtfs), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Nhóm kết hợp lịch sáng và giữa ngày, chọn các tuyến liên quan Vành đai 3 và giữ toàn bộ hành trình của tuyến được chọn.
- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Dữ liệu đường và cơ sở dữ liệu dẫn xuất được phân phối theo [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Bản đồ trực tuyến và tra cứu Photon phụ thuộc mạng. Có nền đường và tìm kiếm địa điểm cục bộ.
- Lịch bổ sung, tiền vé theo cự ly, khoảng cách đi bộ và hình học bám đường có phần ước lượng. Xem [nguồn dữ liệu](reports/DATA_SOURCES.md) và [giả thiết](config/estimation.yaml). Bản đồ có thể mới hơn lịch xe.
- Giấy phép thư viện kèm theo [Leaflet](demo/static/vendor/leaflet/LICENSE) và [Cytoscape.js](demo/static/vendor/cytoscape/LICENSE).

## Dữ liệu V3

Lịch phục vụ dựa trên thứ trong tuần và khoảng hiệu lực. Hệ thống chưa xử lý ngày ngoại lệ. Nguồn, ánh xạ mã, phạm vi tuyến và chi tiết kiểm toán nằm trong `data/metadata/real/` và `data/metadata/synthetic/`. Để chuyển hai tệp V2, sao lưu chúng vào thư mục riêng rồi chạy `python scripts/migrate_v3.py DUONG_DAN_THU_MUC_SAO_LUU` trong bản sao dự án đã cài requirements.txt. Lệnh ghi lại hai tệp đích, CSV và metadata. Bản phân phối đã dùng V3.

Xem [đối chiếu dữ liệu](reports/final_v3/DATABASE_MIGRATION.md) và [kết quả kiểm thử](reports/final_v3/TEST_RESULTS.md).
