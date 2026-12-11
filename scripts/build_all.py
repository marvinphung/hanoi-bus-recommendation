"""Chạy toàn bộ pipeline dữ liệu.

  python scripts/build_all.py                 # online: thu thập (dùng cache nếu có) → chuẩn hóa → … → báo cáo
  python scripts/build_all.py --offline       # không truy cập mạng: dựng lại từ cache cục bộ (hoặc mô phỏng)
  python scripts/build_all.py --refresh       # tải lại nguồn, bỏ qua cache
  python scripts/build_all.py --skip-synthetic
  python scripts/build_all.py --synthetic-only

Nếu không có feed GTFS nền trong cache, pipeline tự chuyển sang bộ dữ liệu MÔ PHỎNG làm demo mặc định.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import traceback

import pandas as pd
import yaml

import collect_data
from common import (CONFIG, DATABASE, DB_REAL, DB_SYNTHETIC, METADATA, PROCESSED, RAW, REPORTS, ROOT, SYNTHETIC, connect,
                    get_logger, load_yaml, now_iso, read_json, rel, sha256_file, write_json)

log = get_logger("build_all")


def step(name, fn, *a, **k):
    t = time.time()
    log.info("▶ %s", name)
    r = fn(*a, **k)
    log.info("✔ %s (%.1fs)", name, time.time() - t)
    return r


# ------------------------------------------------------------------ ERD
def write_erd(db=DB_REAL):
    con = connect(db)
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid")]
    lines = ["%% Sơ đồ ERD sinh tự động từ CSDL thực tế (scripts/build_all.py::write_erd).",
             "%% Khóa ngoại phức hợp được ghi rõ nhóm cột trong nhãn quan hệ và trong chú thích %% bên dưới.",
             "erDiagram"]
    rels, comp_notes = [], []
    for t in tables:
        fks = {}
        for r in con.execute(f"PRAGMA foreign_key_list({t})"):
            fks.setdefault(r[0], []).append((r[2], r[3], r[4]))
        fk_cols = {c for v in fks.values() for _, c, _ in v}
        lines.append(f"    {t} {{")
        for _, name, typ, notnull, _, pk in con.execute(f"PRAGMA table_info({t})"):
            keys = ",".join(k for k, f in (("PK", pk), ("FK", name in fk_cols)) if f)
            lines.append(f"        {(typ or 'TEXT').split('(')[0].replace(' ', '_')} {name}{(' ' + keys) if keys else ''}")
        lines.append("    }")
        for v in fks.values():
            ref = v[0][0]
            cols = ", ".join(c for _, c, _ in v)
            rcols = ", ".join(rc for *_, rc in v)
            rels.append(f'    {ref} ||--o{{ {t} : "({cols}) -> ({rcols})"')
            if len(v) > 1:
                comp_notes.append(f"%% FK PHỨC HỢP: {t}({cols}) REFERENCES {ref}({rcols})")
    con.close()
    (DATABASE / "so_do_ERD.mmd").write_text("\n".join(lines + sorted(set(rels)) + comp_notes) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ metadata
def write_metadata(real_ok: bool, synth_ok: bool, default: str):
    cfg = load_yaml("data_sources.yaml")
    attempts = read_json(METADATA / "source_attempts.json")["attempts"] if (METADATA / "source_attempts.json").exists() else []
    summ = read_json(ROOT / "data/interim/gtfs_summary.json") if (ROOT / "data/interim/gtfs_summary.json").exists() else {}

    def att(key):
        return [a for a in attempts if a["source_key"] == key]

    def status(key):
        a = att(key)
        if any(x["status"] == "downloaded" for x in a):
            return "downloaded"
        if (ROOT / next((f["local_dir"] for f in cfg["gtfs_feeds"] if f["key"] == key), "/nonexistent")).exists():
            return "cached"
        return "unavailable"

    srcs = []
    for f in cfg["gtfs_feeds"]:
        lab = f["key"].rsplit("_", 1)[-1].upper()
        s = summ.get(lab, {})
        lim = ["Lịch FULLW 2018-01-01→2018-12-31 (lịch sử)", "Không có agency/shapes/fare/frequencies/calendar_dates",
               "stop_name là mã giữ chỗ STOP_*", "Không có điểm dừng dùng chung giữa các route_id (stop_id gắn theo route_id)",
               "Giờ chạy đều, không có thời gian dừng, thời gian chuyến giống hệt nhau → nhiều khả năng sinh từ mô hình",
               "Tải qua bản sao bên thứ ba; không đối chiếu được sha256 với tệp gốc World Bank (máy build không truy cập được datacatalogfiles.worldbank.org)"]
        if lab == "AM":
            lim.append(f"{len(s.get('route_dirs_rejected', []))} route_id có stop_times tham chiếu điểm dừng của route khác (lỗi dữ liệu) – chuyến của chúng bị loại")
        srcs.append({
            "ten_nguon": f["name"], "trang_url": f["page_url"], "url_tai_that": next((a["url"] for a in att(f["key"]) if a["status"] == "downloaded"), None),
            "nha_cung_cap_goc": f["provider"], "giay_phep": f["license"], "thuoc_tinh_trich_dan": "© World Bank Group, CC BY 4.0",
            "ngay_truy_xuat": next((a["time"] for a in att(f["key"]) if a["status"] == "downloaded"), None),
            "ngay_cong_bo": f["published"], "hieu_luc_dich_vu": "2018-01-01 → 2018-12-31" if s else None,
            "truong_co_san": s.get("files_present"), "pham_vi_dia_ly": {"vi_do": s.get("lat_range"), "kinh_do": s.get("lon_range")},
            "so_tuyen_route_id": s.get("n_routes"), "so_diem_dung": s.get("n_stops"), "so_chuyen": s.get("n_trips"),
            "trang_thai": {"wb_hanoi_gtfs_md": "downloaded (qua bản sao)", "wb_hanoi_gtfs_am": "partial (qua bản sao; 31 route_id lỗi)",
                           "wb_hanoi_gtfs_pm": "unavailable"}[f["key"]] if s or f["key"] == "wb_hanoi_gtfs_pm" else status(f["key"]),
            "han_che": lim if s else ["URL gốc bị chặn từ máy build; không tìm thấy bản sao công khai"],
            "nhat_ky_thu": att(f["key"])})
    srcs += [
        {"ten_nguon": cfg["osm"]["name"], "trang_url": "https://github.com/dung06coder/hanoi-bus-routing", "url_tai_that": cfg["osm"]["base_url"],
         "nha_cung_cap_goc": "OpenStreetMap contributors", "giay_phep": cfg["osm"]["license"], "ngay_cong_bo": cfg["osm"]["osm_base_timestamp"],
         "trang_thai": "downloaded (bản cache Overpass do bên thứ ba lưu)", "pham_vi_dia_ly": "Toàn TP Hà Nội (4 ô), network_type=drive",
         "han_che": ["Chỉ có mạng đường cho xe (không có footway/vỉa hè riêng) → khoảng cách đi bộ thiên lớn (bảo thủ)",
                     "Không có quan hệ tuyến buýt (route=bus) và nút bus_stop trong bản cache"],
         "nhat_ky_thu": att(cfg["osm"]["key"]) + att("overpass_live")},
        {"ten_nguon": "TUMI Datahub – gtfs-hanoi", "trang_url": "https://hub.tumidata.org/dataset/gtfs-hanoi", "giay_phep": "Không ghi rõ trên TUMI; nguồn gốc World Bank (CC BY 4.0)",
         "trang_thai": "inaccessible (từ máy build: proxy từ chối kết nối)", "ghi_chu": "Trang đọc được qua công cụ web; tệp tải về không truy cập được từ shell."},
        {"ten_nguon": "BusMaps – Hanoi GTFS", "trang_url": "https://busmaps.com/en/vietnam/Transport-Hanoi/hanoi-gtfs",
         "trang_thai": "paid (chỉ 'Request this dataset' / báo giá – bỏ qua theo ngân sách 0 đồng)",
         "ghi_chu": "Trang công bố lịch 2026-07-09→2027-12-31, 164 tuyến, 4.794 điểm dừng (bus + metro) – mới hơn nhiều so với dữ liệu dùng ở đây."},
        {"ten_nguon": "timbus.vn (Transerco)", "trang_url": "https://timbus.vn/", "trang_thai": "unavailable",
         "ghi_chu": "Chỉ có giao diện tra cứu; không có tệp tải/API công khai được công bố; shell bị chặn. Không thu thập tự động."},
        {"ten_nguon": "transerco.com.vn", "trang_url": "https://transerco.com.vn/", "trang_thai": "inaccessible (shell bị chặn)", "ghi_chu": "Không thu thập."},
        {"ten_nguon": "Geofabrik Vietnam extract", "trang_url": "https://download.geofabrik.de/asia/vietnam.html", "trang_thai": "inaccessible (shell bị chặn)"},
        {"ten_nguon": "Biểu giá vé QĐ 18/2014/QĐ-UBND và QĐ 5290/QĐ-UBND (09/10/2024)", "trang_url": "https://hoatieu.vn/phap-luat/gia-ve-xe-bus-ha-noi-210942",
         "nguon_doi_chieu": ["https://vnexpress.net/ha-noi-tang-gia-ve-xe-buyt-4802553.html", "https://thoibaotaichinhvietnam.vn/gia-ve-xe-buyt-ha-noi-tang-tu-14-den-55-161455.html",
                             "https://tapchitoaan.vn/ha-noi-tang-gia-ve-xe-buyt-co-tro-gia-tu-ngay-11112098.html"],
         "trang_thai": "downloaded (đọc qua công cụ web; số liệu nhập tay vào config/estimation.yaml)", "giay_phep": "Văn bản hành chính/tin báo – chỉ trích số liệu",
         "han_che": ["Chưa đối chiếu bản gốc quyết định trên cổng văn bản pháp luật", "Giá vé tháng 2024 chỉ ghi các mức tìm thấy trong tin báo"]},
        {"ten_nguon": "Mô tả hướng tuyến Vành đai 3 (CT.37, ~65 km)", "trang_url": "https://en.wikipedia.org/wiki/Ringway_3_(Hanoi)",
         "nguon_doi_chieu": ["https://thuviennhadat.vn/bat-dong-san/thoi-gian-thu-phi-vanh-dai-3-va-dai-lo-thang-long-da-co-hay-khong-17698.html"],
         "trang_thai": "downloaded (đọc qua công cụ web; dùng để chọn đoạn OSM và kiểm tra chu vi)"},
        {"ten_nguon": "Kho GitHub khác đã khảo sát (không dùng)", "trang_url": ["https://github.com/daivuongktx13/DSA.HanoiBusRoute", "https://github.com/LeVDuan/Hanoi_bus",
                                                                               "https://github.com/solibia/bus_network"],
         "trang_thai": "incompatible", "ghi_chu": "Không rõ giấy phép/niên đại hoặc định dạng không phải GTFS; không đưa vào để tránh trộn snapshot không tương thích."},
    ]
    write_json(METADATA / "sources.json", {"cap_nhat": now_iso(), "so_nguon_da_thu": len(srcs), "nguon": srcs})
    if real_ok:
        con = connect(DB_REAL)
        pd.read_sql_query("SELECT * FROM NGUON_GOC_TRUONG ORDER BY 1,2,3", con).to_csv(METADATA / "provenance.csv", index=False, encoding="utf-8")
        pd.read_sql_query("SELECT * FROM BAN_DO_MA ORDER BY 1,2", con).to_csv(METADATA / "id_mapping.csv", index=False, encoding="utf-8")
        con.close()
    write_json(METADATA / "assumptions.json", {
        "estimation": load_yaml("estimation.yaml"), "scope": load_yaml("scope.yaml"),
        "cong_thuc": {
            "GianCach": "trung vị(ThoiDiemKhoiHanh[i+1] − ThoiDiemKhoiHanh[i]) theo hướng × khung giờ (phút)",
            "ThoiGianChoXe": "GianCach / 2 (kỳ vọng, khách đến ngẫu nhiên); với lịch chính xác: ThoiDiemChuyenTiepTheo − ThoiDiemDenTram",
            "ThoiGianChang": "trung vị(ThoiDiemDenTramKe − ThoiDiemRoiTram); khi thiếu/≤0: 60 × ChieuDaiChang / VanTocTrungBinh",
            "ChieuDaiChang": "KhoangCachHaversine × HeSoDuongVong (km)",
            "KhoangCachDiBo": "dGan(A) + dMangDuong(A,B) + dGan(B) theo mạng đường OSM; hoặc KhoangCachHaversine × HeSoHieuChinh",
            "ThoiGianDiBo": "KhoangCachDiBo / VanTocDiBo (giây)",
            "GiaVeLuot": "Bậc giá theo CuLyTuyen (km) trong biểu giá áp dụng; CuLyTuyen = max_hướng Σ ChieuDaiChang",
            "SoLanChuyenTuyen": "N = max(SoLuotLenXe − 1, 0)"}})
    manifest = {"tao_luc": now_iso(), "csdl_demo_mac_dinh": rel(DB_REAL if default == "real" else DB_SYNTHETIC),
                "che_do_mac_dinh": "THUC_LAI_LICH_SU" if default == "real" else "MO_PHONG", "bo_du_lieu": {}}
    for key, db, csv_dir, ok in (("thuc_lai", DB_REAL, PROCESSED, real_ok), ("mo_phong", DB_SYNTHETIC, SYNTHETIC, synth_ok)):
        if not ok or not db.exists():
            continue
        con = connect(db)
        info = dict(con.execute("SELECT KHOA, GIA_TRI FROM THONG_TIN_BO_DU_LIEU").fetchall())
        tabs = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tabs}
        con.close()
        manifest["bo_du_lieu"][key] = {"csdl": rel(db), "kich_thuoc_byte": db.stat().st_size, "sha256": sha256_file(db), "thu_muc_csv": rel(csv_dir),
                                       "thong_tin": info, "so_dong": counts}
    manifest["duong_dan"] = {"geojson": "data/geojson", "metadata": "data/metadata", "demo": "data/demo/test_scenarios.json", "bao_cao": "reports",
                             "schema_sqlite": "database/schema_sqlite.sql", "schema_postgresql": "database/schema_postgresql.sql",
                             "seed_postgresql": "database/seed_postgresql.sql", "erd": "database/so_do_ERD.mmd"}
    manifest["lenh"] = ["python scripts/build_all.py", "python scripts/build_all.py --offline", "python -m pytest -q"]
    write_json(METADATA / "dataset_manifest.json", manifest)


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--probe", action="store_true", help="thử truy cập thêm các nguồn tham khảo (online)")
    ap.add_argument("--skip-synthetic", action="store_true")
    ap.add_argument("--synthetic-only", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    import build_database, estimate_missing_data, export_geojson, filter_routes_by_scope, generate_synthetic_data
    import generate_walking_links, import_gtfs, process_data, validate_data, validate_network, write_reports
    if a.offline:
        step("Kiểm tra cache offline", collect_data.main, ["--offline"])
    else:
        args = (["--refresh"] if a.refresh else []) + (["--probe"] if a.probe else [])
        try:
            step("Thu thập dữ liệu", collect_data.main, args)
        except Exception:                                             # noqa: BLE001
            log.error("Thu thập thất bại – tiếp tục với cache/mô phỏng\n%s", traceback.format_exc())
    real_ok = False
    if not a.synthetic_only:
        try:
            step("Nhập GTFS", import_gtfs.run)
            step("Đa giác VĐ3 + chọn tuyến", filter_routes_by_scope.run)
            step("Chuẩn hóa bảng lõi", process_data.run)
            step("Ước lượng biến thiếu", estimate_missing_data.run)
            step("Liên kết đi bộ", generate_walking_links.run)
            step("Dựng CSDL thực/lai", build_database.run, "real")
            step("GeoJSON thực/lai", export_geojson.run, DB_REAL, ROOT / "data/geojson")
            real_ok = True
        except FileNotFoundError as e:
            log.warning("Không dựng được bộ dữ liệu thực/lai (%s) → dùng MÔ PHỎNG làm mặc định", e)
    synth_ok = False
    if not a.skip_synthetic or not real_ok:
        step("Sinh mạng mô phỏng", generate_synthetic_data.build)
        step("Dựng CSDL mô phỏng", build_database.run, "synthetic")
        step("GeoJSON mô phỏng", export_geojson.run, DB_SYNTHETIC, SYNTHETIC / "geojson")
        synth_ok = True
    default = "real" if real_ok else "synthetic"
    results = {}
    for mode, ok, db in (("real", real_ok, DB_REAL), ("synthetic", synth_ok, DB_SYNTHETIC)):
        if ok:
            results[mode] = step(f"Kiểm tra dữ liệu [{mode}]", validate_data.run, db, mode)
            step(f"Kiểm toán liên thông [{mode}]", validate_network.run, db, mode)
    step("ERD", write_erd, DB_REAL if real_ok else DB_SYNTHETIC)
    step("Metadata", write_metadata, real_ok, synth_ok, default)
    step("Báo cáo", write_reports.run)
    hard = sum(r["tong_hop"]["fail_hard"] for r in results.values())
    log.info("Hoàn tất trong %.0fs. CSDL mặc định: %s. Lỗi cứng: %d", time.time() - t0, DB_REAL if default == "real" else DB_SYNTHETIC, hard)
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
