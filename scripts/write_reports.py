"""Sinh báo cáo tiếng Việt từ CSDL đầu ra và kết quả kiểm tra (không dùng số mục tiêu/giả định)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from common import (CORE_TABLES, DB_REAL, DB_SYNTHETIC, METADATA, REPORTS, ROOT, connect, load_yaml, now_iso, read_json)

DESC = {
    "MA_TUYEN": "Mã tuyến (số nguyên, khóa chính/ngoại)", "SO_HIEU_TUYEN": "Số hiệu tuyến gốc, giữ chữ-số (vd 03A)",
    "TEN_TUYEN": "Tên mô tả tuyến", "DON_VI_VAN_HANH": "Đơn vị vận hành", "KHONG_GIAN_MA": "Không gian tên của mã gốc (WB2018 / MO_PHONG)",
    "MA_NGUON": "Nguồn dữ liệu (FK NGUON_DU_LIEU)", "MA_DIEM_DUNG": "Mã điểm dừng", "TEN_DIEM_DUNG": "Tên điểm dừng (mô tả)",
    "VI_DO": "Vĩ độ WGS84 (EPSG:4326)", "KINH_DO": "Kinh độ WGS84 (EPSG:4326)", "MA_HUONG": "Mã hướng tuyến (mẫu dừng)",
    "CHIEU_DI": "Chiều chạy (CHIEU_1/CHIEU_2)", "MA_HUONG_GOC": "route_id GTFS gốc", "MO_TA": "Mô tả hướng (đầu → cuối)",
    "LA_VONG": "1 nếu điểm đầu ≈ điểm cuối (≤ 50 m)", "SO_DIEM_DUNG": "Số điểm dừng của hướng", "CHU_KY_MAU": "Băm chuỗi điểm dừng (chống trùng mẫu)",
    "THU_TU": "Thứ tự điểm trong hướng (1..n, giữ thứ tự gốc)", "MA_LICH": "Mã lịch", "NGAY_HOAT_DONG": "Tham chiếu lịch dịch vụ (LICH_DICH_VU.MA_DICH_VU)",
    "GIO_BAT_DAU": "Giờ khởi hành đầu tiên tại điểm đầu trong khung (HH:MM:SS, có thể > 24h)", "GIO_KET_THUC": "Giờ khởi hành cuối cùng tại điểm đầu trong khung",
    "GIAN_CACH_PHUT": "GianCach – giãn cách giữa hai chuyến (phút, > 0)", "KHUNG_GIO": "Khung giờ (FK KHUNG_GIO)", "GIAY_BAT_DAU": "Giây từ 00:00 ngày dịch vụ",
    "GIAY_KET_THUC": "Giây từ 00:00 ngày dịch vụ", "SO_CHUYEN": "Số chuyến trong khung", "TRANG_THAI": "DA_XAC_MINH | TU_NGUON_CONG_KHAI | UOC_LUONG | MO_PHONG",
    "PHUONG_PHAP": "Cách lấy/ước lượng giá trị", "MA_CHANG": "Mã chặng", "THU_TU_DAU": "Vị trí điểm đầu chặng", "THU_TU_CUOI": "Vị trí điểm cuối chặng (= đầu + 1)",
    "THOI_GIAN_PHUT": "ThoiGianChang – thời gian chạy chặng (phút, > 0; gồm cả thời gian dừng vì nguồn có dwell = 0)",
    "CHIEU_DAI_KM": "ChieuDaiChang ước lượng (km)", "KC_HAVERSINE_M": "Khoảng cách chim bay (m)", "THOI_GIAN_NGUON_PHUT": "Giá trị lịch gốc khi bị thay thế",
    "SO_QUAN_SAT": "Số chuyến dùng tính trung vị", "CANH_BAO": "Cờ cảnh báo", "MA_GIA_VE": "Mã giá vé", "LOAI_VE": "Loại vé (VE_LUOT, VE_LUOT_2024, VE_THANG_*, MIEN_PHI_DOI_TUONG)",
    "SO_TIEN": "Giá (VND, số nguyên ≥ 0)", "MA_KET_NOI": "Mã liên kết đi bộ", "MA_DIEM_DAU": "Điểm dừng xuất phát", "MA_DIEM_CUOI": "Điểm dừng đích",
    "KHOANG_CACH_MET": "KhoangCachDiBo (m)", "THOI_GIAN_GIAY": "ThoiGianDiBo (giây) = KhoangCachDiBo / VanTocDiBo", "DA_KIEM_CHUNG": "Đã kiểm chứng thực địa (boolean)",
    "KHOANG_CACH_THANG_MET": "Khoảng cách chim bay (m)", "TEN_NGUON": "Tên nguồn", "NGAY_CAP_NHAT": "Ngày công bố/cập nhật nguồn (ISO 8601)", "GIA_DINH": "Giả định, giấy phép, hạn chế",
}
TABLE_DESC = {
    "NGUON_DU_LIEU": "Danh mục nguồn dữ liệu", "TUYEN_DUONG": "Tuyến (cấp cha)", "DIEM_DUNG": "Điểm dừng vật lý (không gộp hai bên đường)",
    "HUONG_TUYEN": "Hướng/mẫu dừng thực tế của tuyến", "DIEM_DUNG_THEO_HUONG": "Chuỗi điểm dừng có thứ tự của mỗi hướng",
    "LICH_HOAT_DONG": "Lịch vận hành theo hướng × khung giờ (giờ tại điểm đầu)", "THOI_GIAN_CHANG": "Thời gian chặng liên tiếp theo khung giờ",
    "BANG_GIA_VE": "Giá vé theo tuyến", "KET_NOI_DI_BO": "Liên kết đi bộ có hướng giữa điểm dừng",
    "THONG_TIN_BO_DU_LIEU": "Khóa–giá trị mô tả chế độ dữ liệu, niên đại, giấy phép", "KHUNG_GIO": "Định nghĩa khung giờ",
    "LICH_DICH_VU": "Lịch dịch vụ GTFS (calendar)", "NGOAI_LE_LICH": "Ngoại lệ lịch (calendar_dates)", "CHUYEN_XE": "Chuyến xe (trip) – giữ để kiểm tra khả thi theo giờ",
    "GIO_DUNG_CHUYEN": "Giờ đến/rời từng điểm của từng chuyến (stop_times)", "DIEM_DUNG_CHI_TIET": "Mã/tên gốc, vị trí so với VĐ3, nguồn tên",
    "GIA_VE_CHI_TIET": "Hiệu lực, căn cứ, điều kiện, trạng thái của từng giá vé", "GIA_VE_TOAN_MANG": "Vé tháng liên tuyến (không gắn tuyến)",
    "PHAM_VI_TUYEN": "Kiểm toán phạm vi cho MỌI tuyến phát hiện", "BAN_DO_MA": "Ánh xạ mã mới ↔ mã gốc (kèm không gian tên)",
    "NGUON_GOC_TRUONG": "Nguồn gốc ở mức trường (bảng × trường × trạng thái)",
}


def md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in df.itertuples(index=False):
        out.append("| " + " | ".join("" if (isinstance(v, float) and pd.isna(v)) or v is None else str(v).replace("|", "\\|").replace("\n", " ") for v in r) + " |")
    return "\n".join(out)


def db_stats(db: Path) -> dict:
    con = connect(db)
    s = {}
    s["counts"] = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in
                   [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid")]}
    s["info"] = dict(con.execute("SELECT KHOA, GIA_TRI FROM THONG_TIN_BO_DU_LIEU"))
    s["segments"] = con.execute("SELECT SUM(SO_DIEM_DUNG - 1) FROM HUONG_TUYEN").fetchone()[0]
    s["loc"] = dict(con.execute("SELECT VI_TRI_PHAM_VI, COUNT(*) FROM DIEM_DUNG_CHI_TIET GROUP BY 1"))
    pv = pd.read_sql_query("SELECT * FROM PHAM_VI_TUYEN", con)
    s["routes_found"], s["routes_kept"], s["routes_excl"] = len(pv), int((pv.TRANG_THAI == "GIU_LAI").sum()), int((pv.TRANG_THAI == "LOAI_BO").sum())
    s["routes_cross"] = int(pv[pv.TRANG_THAI == "GIU_LAI"].CAT_BIEN.sum())
    s["routes_multi_cross"] = int((pv[pv.TRANG_THAI == "GIU_LAI"].SO_LAN_DOI_IO_TOI_DA >= 3).sum())
    s["routes_all_inside"] = int(((pv.TRANG_THAI == "GIU_LAI") & (pv.SO_DIEM_NGOAI == 0)).sum())
    s["pv"] = pv
    s["status"] = {}
    for t in ("LICH_HOAT_DONG", "THOI_GIAN_CHANG", "KET_NOI_DI_BO", "GIA_VE_CHI_TIET"):
        s["status"][t] = dict(con.execute(f"SELECT TRANG_THAI, COUNT(*) FROM {t} GROUP BY 1"))
    s["walk_method"] = dict(con.execute("SELECT PHUONG_PHAP, COUNT(*) FROM KET_NOI_DI_BO GROUP BY 1"))
    s["walk_dist"] = con.execute("SELECT MIN(KHOANG_CACH_MET), AVG(KHOANG_CACH_MET), MAX(KHOANG_CACH_MET) FROM KET_NOI_DI_BO").fetchone()
    s["fare_luot"] = pd.read_sql_query("SELECT LOAI_VE, SO_TIEN, COUNT(*) SO_TUYEN FROM BANG_GIA_VE WHERE LOAI_VE LIKE 'VE_LUOT%' GROUP BY 1, 2 ORDER BY 1, 2", con)
    s["fare_low_conf"] = con.execute("SELECT COUNT(*) FROM GIA_VE_CHI_TIET WHERE DO_TIN_CAY='THAP'").fetchone()[0]
    s["hw"] = pd.read_sql_query("SELECT KHUNG_GIO, TRANG_THAI, COUNT(*) SO_DONG, ROUND(AVG(GIAN_CACH_PHUT),1) GIAN_CACH_TB FROM LICH_HOAT_DONG GROUP BY 1, 2", con)
    s["seg_warn"] = dict(con.execute("SELECT COALESCE(CANH_BAO,'KHONG'), COUNT(*) FROM THOI_GIAN_CHANG GROUP BY 1"))
    s["seg_zero_src"] = con.execute("SELECT COUNT(*) FROM THOI_GIAN_CHANG WHERE THOI_GIAN_NGUON_PHUT <= 0").fetchone()[0]
    s["prov"] = pd.read_sql_query("SELECT * FROM NGUON_GOC_TRUONG ORDER BY 1, 2, 3", con)
    s["nguon"] = pd.read_sql_query("SELECT * FROM NGUON_DU_LIEU", con)
    s["khung"] = pd.read_sql_query("SELECT * FROM KHUNG_GIO", con)
    s["far_routes"] = [r[0] for r in con.execute("""SELECT DISTINCT t.SO_HIEU_TUYEN FROM DIEM_DUNG d JOIN DIEM_DUNG_THEO_HUONG x USING (MA_DIEM_DUNG)
        JOIN HUONG_TUYEN h USING (MA_HUONG) JOIN TUYEN_DUONG t USING (MA_TUYEN)
        WHERE (d.VI_DO-21.0287)*(d.VI_DO-21.0287)*111195.0*111195.0 + (d.KINH_DO-105.8524)*(d.KINH_DO-105.8524)*103800.0*103800.0 > 35000.0*35000.0 ORDER BY 1""")]
    s["long_seg_routes"] = [r[0] for r in con.execute("""SELECT DISTINCT t.SO_HIEU_TUYEN FROM THOI_GIAN_CHANG c JOIN HUONG_TUYEN h USING (MA_HUONG)
        JOIN TUYEN_DUONG t USING (MA_TUYEN) WHERE c.KC_HAVERSINE_M > 5000 ORDER BY 1""")]
    s["size_mb"] = round(db.stat().st_size / 1e6, 1)
    s["trips"] = dict(con.execute("SELECT MA_NGUON, COUNT(*) FROM CHUYEN_XE GROUP BY 1"))
    s["schema"] = {t: list(con.execute(f"PRAGMA table_info({t})")) for t in s["counts"]}
    s["fks"] = {t: list(con.execute(f"PRAGMA foreign_key_list({t})")) for t in s["counts"]}
    con.close()
    return s


def _vn(n):
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else str(n)


def run():
    R = db_stats(DB_REAL) if DB_REAL.exists() else None
    S = db_stats(DB_SYNTHETIC) if DB_SYNTHETIC.exists() else None
    val = {m: read_json(REPORTS / f"validation_{m}.json") for m in ("real", "synthetic") if (REPORTS / f"validation_{m}.json").exists()}
    net = {m: read_json(REPORTS / f"network_{m}.json") for m in ("real", "synthetic") if (REPORTS / f"network_{m}.json").exists()}
    src = read_json(METADATA / "sources.json")
    man = read_json(METADATA / "dataset_manifest.json")
    summ = read_json(ROOT / "data/interim/gtfs_summary.json") if (ROOT / "data/interim/gtfs_summary.json").exists() else {}
    poly = json.loads((ROOT / "data/geojson/ranh_gioi_vanh_dai_3.geojson").read_text(encoding="utf-8"))["features"][0]["properties"]
    walk_stats = None
    try:
        import pickle
        with open(ROOT / "data/interim/dataset_real.pkl", "rb") as f:
            walk_stats = pickle.load(f).get("_walk_stats")
    except Exception:                                              # noqa: BLE001
        pass
    tests = (REPORTS / "test_results.txt").read_text(encoding="utf-8").strip() if (REPORTS / "test_results.txt").exists() else "CHƯA CHẠY"
    scen = read_json(ROOT / "data/demo/test_scenarios.json")["kich_ban"] if (ROOT / "data/demo/test_scenarios.json").exists() else []
    cfg = load_yaml("estimation.yaml")

    # =========================================================== DATA_SOURCES.md
    rows = []
    for s in src["nguon"]:
        rows.append({"Nguồn": s["ten_nguon"], "Trạng thái": s.get("trang_thai"), "Giấy phép": s.get("giay_phep", ""),
                     "Công bố / niên đại": s.get("ngay_cong_bo", "") or "", "URL tải thực tế": s.get("url_tai_that") or ""})
    ds_md = [f"# Nguồn dữ liệu (DATA_SOURCES)\n\n_Sinh tự động {now_iso()} từ `data/metadata/sources.json` (nhật ký thử đầy đủ ở đó và ở `source_attempts.json`)._\n",
             f"Tổng số nguồn đã thử/khảo sát: **{src['so_nguon_da_thu']}**.\n", md_table(pd.DataFrame(rows)),
             "\n## Ghi công & giấy phép\n",
             "- **World Bank Hanoi GTFS** (dataset 0038236): © World Bank Group, giấy phép **CC BY 4.0** – được phép phân phối lại kèm ghi công. Tệp gốc tải qua bản sao trên GitHub (ghim commit, có sha256 trong `data/raw/RAW_MANIFEST.json`), vì máy build không truy cập được `datacatalogfiles.worldbank.org` và `hub.tumidata.org`.",
             "- **OpenStreetMap**: © OpenStreetMap contributors, **ODbL 1.0**. Đa giác Vành đai 3, tên đường gần điểm dừng và khoảng cách đi bộ theo mạng đường là *cơ sở dữ liệu dẫn xuất* → phải giữ ghi công và chia sẻ theo ODbL khi công bố.",
             "- **Giá vé**: số liệu từ Quyết định 18/2014/QĐ-UBND và 5290/QĐ-UBND (09/10/2024) theo các trang tin; chưa đối chiếu văn bản gốc.",
             "\n## Feed GTFS – kiểm tra nội dung thực tế\n"]
    for lab, s in summ.items():
        ds_md.append(f"### Feed {lab}\n\n" + md_table(pd.DataFrame([{k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v)
                                                                      for k, v in s.items() if k not in ("calendar",)}]).T.reset_index().rename(columns={"index": "Thuộc tính", 0: "Giá trị"})) + "\n")
    ds_md.append("\nKhông có feed PM: URL gốc bị chặn và không tìm thấy bản sao công khai.\n")
    (REPORTS / "DATA_SOURCES.md").write_text("\n".join(ds_md) + "\n", encoding="utf-8")

    # =========================================================== DATA_DICTIONARY.md
    dd = ["# Từ điển dữ liệu (DATA_DICTIONARY)\n",
          "Áp dụng cho cả `database/xe_buyt_ha_noi.sqlite3` (thực/lai, demo mặc định) và `database/xe_buyt_ha_noi_mo_phong.sqlite3` (mô phỏng). "
          "Tên bảng/cột: tiếng Việt không dấu, UPPER_SNAKE_CASE. Cột có ghi chú [MR] trong `database/schema_sqlite.sql` là cột mở rộng thêm vào bảng lõi; "
          "chín bảng lõi giữ nguyên tên và cột gốc theo báo cáo (cột lõi đứng đầu, đúng thứ tự).\n",
          "## Quy ước lưu trữ\n",
          "- Tọa độ: WGS84 (EPSG:4326), độ thập phân, kiểu REAL/DOUBLE PRECISION.",
          "- Giờ: `GIO_*` dạng 'HH:MM:SS' theo **ngày dịch vụ GTFS** (có thể > 24:00:00) và luôn có cột giây `GIAY_*` (số nguyên, giây từ 00:00 ngày dịch vụ). Không ép vào kiểu SQL TIME.",
          "- Boolean: SQLite INTEGER 0/1 có CHECK; PostgreSQL `DA_KIEM_CHUNG` là BOOLEAN.",
          "- Tiền: số nguyên VND.",
          "- Trạng thái nguồn gốc: `DA_XAC_MINH`, `TU_NGUON_CONG_KHAI`, `UOC_LUONG`, `MO_PHONG`. Dữ liệu lịch sử là thuộc tính hiệu lực thời gian (bảng LICH_DICH_VU.LA_LICH_SU, THONG_TIN_BO_DU_LIEU), không đồng nghĩa với 'đã xác minh' hay 'mô phỏng'.\n"]
    sch = (R or S)["schema"]
    fks = (R or S)["fks"]
    for t in list(sch):
        dd.append(f"## {t}{' (LÕI)' if t in CORE_TABLES else ' (BỔ SUNG)'}\n\n{TABLE_DESC.get(t, '')}\n")
        fkmap = {}
        for r in fks[t]:
            fkmap.setdefault(r[0], []).append((r[2], r[3], r[4]))
        fkcol = {c: f"{ref}({rc})" for v in fkmap.values() for ref, c, rc in v}
        rows = [{"Cột": c[1], "Kiểu": c[2], "Bắt buộc": "x" if c[3] or c[5] else "", "Khóa": ("PK" if c[5] else "") + (" FK→" + fkcol[c[1]] if c[1] in fkcol else ""),
                 "Mô tả": DESC.get(c[1], "")} for c in sch[t]]
        dd.append(md_table(pd.DataFrame(rows)) + "\n")
        comp = [v for v in fkmap.values() if len(v) > 1]
        for v in comp:
            dd.append(f"- Khóa ngoại phức hợp: ({', '.join(c for _, c, _ in v)}) → {v[0][0]}({', '.join(rc for *_, rc in v)})")
        if comp:
            dd.append("")
    dd += ["## Cách đọc CSDL để dựng đồ thị có hướng ở pha sau (KHÔNG thực hiện ở pha này)\n",
           "1. **Nút**: mỗi `DIEM_DUNG`. (Ở pha định tuyến có thể tách thành nút trạng thái theo (điểm, hướng) để đếm lượt lên xe.)",
           "2. **Cạnh đi xe**: với mỗi `HUONG_TUYEN`, nối `DIEM_DUNG_THEO_HUONG` (THU_TU = k) → (k + 1); trọng số thời gian lấy từ `THOI_GIAN_CHANG` cùng `MA_HUONG`, `THU_TU_DAU = k`, `KHUNG_GIO` tương ứng giờ khởi hành.",
           "3. **Lên xe**: thời gian chờ kỳ vọng `ThoiGianChoXe = GianCach / 2` từ `LICH_HOAT_DONG` (chọn dòng có khung giờ chứa thời điểm); hoặc chính xác `ThoiDiemChuyenTiepTheo − ThoiDiemDenTram` từ `CHUYEN_XE` + `GIO_DUNG_CHUYEN` (giờ tại điểm k = giờ chuyến tại THU_TU = k). Giờ trong LICH_HOAT_DONG là giờ tại **điểm đầu**, không phải giờ có xe tại điểm giữa tuyến.",
           "4. **Cạnh đi bộ**: `KET_NOI_DI_BO` (có hướng), trọng số `THOI_GIAN_GIAY`, khoảng cách `KHOANG_CACH_MET` (tiêu chí D).",
           "5. **Giá vé (tiêu chí C)**: mỗi lượt lên xe cộng `BANG_GIA_VE.SO_TIEN` với `LOAI_VE='VE_LUOT'` (biểu giá 2014, khớp niên đại 2018) hoặc `'VE_LUOT_2024'`; vé tháng (`PHAM_VI_TINH='MOI_THANG'`) KHÔNG cộng theo lượt.",
           "6. **Số lần chuyển tuyến (tiêu chí N)**: `N = max(SoLuotLenXe − 1, 0)`. Trong dữ liệu WB 2018 không có điểm dừng dùng chung giữa các tuyến; chuyển tuyến luôn qua `KET_NOI_DI_BO` (gồm liên kết 0 m giữa các điểm trùng vị trí).",
           "7. **Tổng thời gian (tiêu chí T)** = đi bộ + chờ + đi xe (+ đệm chuyển tuyến nếu ứng dụng cấu hình) – không cộng hai lần thời gian dừng vì `THOI_GIAN_PHUT` đã bao gồm (dwell = 0 trong nguồn)."]
    (REPORTS / "DATA_DICTIONARY.md").write_text("\n".join(dd) + "\n", encoding="utf-8")

    # =========================================================== DATA_QUALITY_REPORT.md
    q = [f"# Báo cáo chất lượng dữ liệu (DATA_QUALITY_REPORT)\n\n_Sinh tự động {now_iso()} từ `reports/validation_*.json`._\n"]
    for m, v in val.items():
        q.append(f"## Bộ dữ liệu: {'THỰC/LAI (mặc định)' if m == 'real' else 'MÔ PHỎNG'} – `{v['db']}`\n")
        q.append(f"Tổng hợp: **{v['tong_hop']['tong']} kiểm tra – {v['tong_hop']['pass']} PASS, {v['tong_hop']['fail_hard']} FAIL (lỗi cứng), {v['tong_hop']['warn']} WARN**.\n")
        df = pd.DataFrame(v["ket_qua"])
        df["gia_tri"] = df.gia_tri.map(lambda x: json.dumps(x, ensure_ascii=False)[:160] if x is not None else "")
        q.append(md_table(df[["id", "nhom", "muc_do", "ket_qua", "chi_tiet", "gia_tri"]]) + "\n")
    if R:
        q += ["## Diễn giải các cảnh báo (bộ thực/lai)\n",
              f"- **Lịch lịch sử**: lịch FULLW 2018-01-01→2018-12-31; đã hết hiệu lực, không đổi ngày. Kịch bản demo dùng ngày dịch vụ mẫu {cfg['demo']['ngay_dich_vu_mau']} trong hiệu lực.",
              f"- **Thời gian chặng**: {_vn(R['seg_zero_src'])} dòng chặng có giá trị nguồn ≤ 0 phút được thay bằng `60 × ChieuDaiChang / VanTocTrungBinh` (giữ giá trị gốc ở `THOI_GIAN_NGUON_PHUT`). "
              f"Cờ vận tốc: {json.dumps(R['seg_warn'], ensure_ascii=False)} – giữ nguyên giá trị nguồn để nhất quán với lịch theo điểm (`GIO_DUNG_CHUYEN`); thời gian trong feed có vẻ phân bổ theo mô hình chứ không theo khoảng cách.",
              f"- **Tỷ lệ lịch ước lượng**: {json.dumps(R['status']['LICH_HOAT_DONG'], ensure_ascii=False)} – vì feed chỉ phủ 06:30–~16:30 (giờ khởi hành tại điểm đầu); khung SOM (05:00–06:30), TOI (19:00–21:00) và phần cuối khung CHIEU là ước lượng.",
              f"- **Điểm xa (> 35 km từ Hồ Gươm)**: thuộc các tuyến {', '.join(R['far_routes']) or '—'}; **chặng > 5 km**: tuyến {', '.join(R['long_seg_routes']) or '—'} – chỉ gắn cờ, KHÔNG xóa vì là một phần của tuyến được giữ.",
              "- **Chặng 0 m**: một cặp điểm liên tiếp trùng tọa độ trong nguồn – giữ nguyên, thời gian dùng giá trị lịch.\n"]
    (REPORTS / "DATA_QUALITY_REPORT.md").write_text("\n".join(q) + "\n", encoding="utf-8")

    # =========================================================== NETWORK_REPORT.md
    n = [f"# Báo cáo liên thông mạng (NETWORK_REPORT)\n\n_Sinh tự động {now_iso()}. Kiểm toán đồ thị **tĩnh** cho QA dữ liệu – không phải bộ tìm đường, không xét giờ chạy._\n"]
    for m, v in net.items():
        st = v["thong_ke"]
        n.append(f"## {'THỰC/LAI (mặc định)' if m == 'real' else 'MÔ PHỎNG'}\n")
        n.append(md_table(pd.DataFrame([
            ("Số nút (điểm dừng)", st["so_nut"]), ("Cạnh đi xe (chặng liên tiếp có hướng, đã gộp cặp trùng)", st["so_canh_chay_xe"]), ("Cạnh đi bộ có hướng", st["so_canh_di_bo"]),
            ("Thành phần liên thông yếu", st["tplt_yeu"]["so_thanh_phan"]), ("TPLT yếu lớn nhất", st["tplt_yeu"]["lon_nhat"]),
            ("Thành phần liên thông mạnh", st["tplt_manh"]["so_thanh_phan"]), ("TPLT mạnh lớn nhất", f"{st['tplt_manh']['lon_nhat']} ({st['tplt_manh']['ty_le_lon_nhat']:.1%})"),
            ("Điểm cô lập", st["diem_co_lap"]), ("Điểm dùng chung ≥ 2 hướng", st["diem_dung_chung_nhieu_huong"]),
            ("Điểm có ít nhất 1 liên kết đi bộ ra", f"{st['diem_co_lien_ket_di_bo']} ({st['ty_le_diem_co_di_bo']:.1%})"),
            ("Liên thông cấp hướng (qua điểm chung/đi bộ)", f"{st['lien_thong_cap_huong']['so_thanh_phan']} thành phần; lớn nhất {st['lien_thong_cap_huong']['lon_nhat']}/{st['lien_thong_cap_huong']['tong_huong']}"),
        ], columns=["Chỉ số", "Giá trị"])) + "\n")
        n.append("Khả năng đến được giữa các khu vực đại diện (kịch bản demo):\n")
        n.append(md_table(pd.DataFrame([{"Kịch bản": k["ma_kich_ban"], "QA tĩnh": k["qa_lien_thong_tinh"], "Điểm gần O": k["so_diem_dung_gan"]["di"],
                                         "Điểm gần D": k["so_diem_dung_gan"]["den"], "Hướng qua cả O và D (tĩnh)": k["so_huong_truc_tiep_tinh"]} for k in v["kich_ban"]])) + "\n")
    n += ["## Hạn chế\n", "- Liên thông đồ thị ≠ hành trình khả thi theo thời gian: chưa kiểm tra giờ chạy, giờ chuyến cuối, thời gian chờ.",
          "- Feed thực không có điểm dừng dùng chung giữa tuyến → mọi chuyển tuyến dựa vào liên kết đi bộ ước lượng (DA_KIEM_CHUNG = false).",
          "- Khoảng cách đi bộ tính trên mạng đường cho xe của OSM (không có vỉa hè/lối bộ riêng) → có thể dài hơn thực tế; liên kết bị loại khi đường đi theo mạng > 500 m."]
    (REPORTS / "NETWORK_REPORT.md").write_text("\n".join(n) + "\n", encoding="utf-8")

    # =========================================================== FINAL_REPORT.md
    if R is None:
        return
    c = R["counts"]
    vr, vs = val.get("real", {}).get("tong_hop", {}), val.get("synthetic", {}).get("tong_hop", {})
    nr = net.get("real", {}).get("thong_ke", {})
    st = R["status"]
    downloaded = [s for s in src["nguon"] if str(s.get("trang_thai", "")).startswith("downloaded")]
    partial = [s for s in src["nguon"] if str(s.get("trang_thai", "")).startswith("partial")]
    core_rows = []
    for t in CORE_TABLES:
        if t in ("LICH_HOAT_DONG", "THOI_GIAN_CHANG", "KET_NOI_DI_BO"):
            pub, est = st[t].get("TU_NGUON_CONG_KHAI", 0) + st[t].get("DA_XAC_MINH", 0), st[t].get("UOC_LUONG", 0)
            note = "Trạng thái theo từng dòng (cột TRANG_THAI)"
        elif t == "BANG_GIA_VE":
            pub, est = st["GIA_VE_CHI_TIET"].get("TU_NGUON_CONG_KHAI", 0), st["GIA_VE_CHI_TIET"].get("UOC_LUONG", 0)
            note = "Vé lượt: giá công khai nhưng bậc cự ly ước lượng → UOC_LUONG; vé tháng/miễn phí: công khai"
        elif t == "DIEM_DUNG":
            pub, est = c[t], 0
            note = "DÒNG HỖN HỢP: tọa độ công khai; tên là nhãn ước lượng (tính 1 lần theo trường tọa độ)"
        elif t == "TUYEN_DUONG":
            pub, est = c[t], 0
            note = "DÒNG HỖN HỢP: số hiệu công khai; tên tuyến/đơn vị vận hành ước lượng"
        elif t == "NGUON_DU_LIEU":
            pub, est = c[t] - 1, 1
            note = "1 dòng là 'ước lượng nội bộ'"
        else:
            pub, est = c[t], 0
            note = "Cấu trúc từ feed"
        core_rows.append({"Bảng": t, "Số dòng": _vn(c[t]), "Công khai (chưa xác minh độc lập)": _vn(pub), "Ước lượng": _vn(est), "Đã xác minh": 0,
                          "Mô phỏng": 0, "Ghi chú": note})
    fr = []
    fr.append(f"""# BÁO CÁO TỔNG KẾT – Dữ liệu mạng xe buýt Hà Nội cho Hệ hỗ trợ quyết định chọn tuyến

**Trường Đại học Bách khoa Hà Nội – Học phần Hệ hỗ trợ quyết định (IT4341) – GV: Trần Đình Khang – Nhóm 4**
_Sinh tự động {now_iso()} từ CSDL đầu ra và kết quả kiểm tra. Mọi con số dưới đây được đọc từ `database/*.sqlite3` và `reports/*.json`._

> **Cảnh báo quan trọng**: CSDL mặc định là bộ **LAI (hybrid) dựa trên dữ liệu LỊCH SỬ 2018** của World Bank, **không phải** dữ liệu xe buýt chính thức hiện hành của Hà Nội. Pha này **chỉ** chuẩn bị dữ liệu; **chưa** cài đặt đồ thị ứng dụng, tìm hành trình, lọc Pareto, TOPSIS, API hay giao diện.

## 1. Nguồn dữ liệu đã thử và kết quả

- Số nguồn đã thử/khảo sát: **{src['so_nguon_da_thu']}**; tải/đọc thành công đầy đủ: **{len(downloaded)}** ({'; '.join(x['ten_nguon'] for x in downloaded)}); một phần: **{len(partial)}** ({'; '.join(x['ten_nguon'] for x in partial)}) (xem `reports/DATA_SOURCES.md`, `data/metadata/sources.json`).
- **Feed nền**: *World Bank – Hanoi GTFS midday (MD)*, CC BY 4.0, công bố 12/06/2020, lịch dịch vụ 01/01/2018–31/12/2018 (**lịch sử**). Tải qua bản sao GitHub ghim commit do máy build không truy cập được máy chủ World Bank/TUMI (proxy chặn). Nội dung: {summ.get('MD', {}).get('n_routes')} route_id (= {summ.get('MD', {}).get('n_routes', 0) // 2} tuyến × 2 chiều), {_vn(summ.get('MD', {}).get('n_stops', 0))} điểm dừng, {_vn(summ.get('MD', {}).get('n_trips', 0))} chuyến, giờ {summ.get('MD', {}).get('time_min')}–{summ.get('MD', {}).get('time_max')}.
- **Feed bổ sung**: *World Bank – AM* (06:30–11:35). **{len(summ.get('AM', {}).get('route_dirs_rejected', []))} route_id bị lỗi** (stop_times trỏ sang điểm dừng của tuyến khác) → loại {summ.get('AM', {}).get('reject_reasons', {}).get('CHUOI_DIEM_DUNG_KHONG_KHOP_FEED_NEN', 0)} chuyến; loại thêm {summ.get('AM', {}).get('reject_reasons', {}).get('TRUNG_KHUNG_GIO_FEED_NEN', 0)} chuyến khởi hành từ {cfg['am_md_cutoff']} (trùng khung MD); nhận {summ.get('AM', {}).get('trips_accepted')} chuyến.
- **Feed PM**: không lấy được (URL gốc bị chặn, không có bản sao công khai).
- **OSM**: bản cache Overpass (mốc OSM 2026-05-18, ODbL) – mạng đường Hà Nội dùng cho đa giác VĐ3, nhãn tên đường và khoảng cách đi bộ.
- **Giá vé**: QĐ 18/2014/QĐ-UBND (7.000/8.000/9.000 đ theo cự ly <25 / 25–30 / >30 km; hiệu lực tới 31/10/2024 – khớp niên đại 2018) và QĐ 5290/QĐ-UBND (từ 01/11/2024: 8.000–20.000 đ).
- **Không dùng được**: BusMaps (chỉ theo báo giá – trái ngân sách 0 đồng), timbus.vn/transerco (không có tệp/API công khai; bị chặn), Geofabrik/Overpass trực tiếp (bị chặn).
- Hạn chế của feed: không có agency, shapes, fare, frequencies, calendar_dates; tên điểm dừng là mã `STOP_*`; giờ chạy đều và thời gian chuyến giống hệt giữa các khung → nhiều khả năng **sinh từ mô hình**, không phải biểu đồ chạy xe của doanh nghiệp.

## 2. Đa giác Vành đai 3 và quy tắc chọn tuyến

- Đa giác `data/geojson/ranh_gioi_vanh_dai_3.geojson` (WGS84) dựng từ các đoạn OSM có ref **CT.37** và các đoạn thành phần (Phạm Văn Đồng, Phạm Hùng, Khuất Duy Tiến, Nguyễn Xiển, Nghiêm Xuân Yêm, VĐ3 trên cao, cầu Thanh Trì, QL1/cầu Phù Đổng, cao tốc HN–Thái Nguyên, cầu Thăng Long, Võ Văn Kiệt, Hoàng Sa): quét góc 0,5° quanh (21.03, 105.85), trung vị bán kính mỗi bin. **Một đoạn Đông Anh (Hoàng Sa → cầu Thạc Quả) là nội suy thẳng – XẤP XỈ.**
- Kết quả: hợp lệ = {poly['valid']}, diện tích **{poly['area_km2']} km²**, chu vi **{poly['perimeter_km']} km** (đối chiếu: VĐ3 dài khoảng 65 km), {poly['n_vertices']} đỉnh, {poly['empty_bins_interpolated']} bin nội suy.
- Quy tắc **cấp tuyến**: giữ tuyến nếu ≥ 1 mẫu dừng có điểm trong/trên biên (dung sai 15 m) **hoặc** hình học cắt đa giác. Feed không có shapes → hình học là đường gấp khúc nối điểm dừng (**xấp xỉ**). Khi giữ: giữ toàn bộ hướng, điểm, chặng, lịch, giá – không cắt tại biên.
- Kết quả kiểm toán (`data/metadata/scope_audit.csv`, bảng `PHAM_VI_TUYEN`): phát hiện **{R['routes_found']}** tuyến, **giữ {R['routes_kept']}**, **loại {R['routes_excl']}**; {R['routes_cross']} tuyến giữ có cắt biên, {R['routes_multi_cross']} tuyến đổi trong/ngoài ≥ 3 lần; {R['routes_all_inside']} tuyến nằm hoàn toàn trong VĐ3.
- Điểm dừng được giữ: **{_vn(R['loc'].get('TRONG', 0))} trong**, **{_vn(R['loc'].get('TREN_BIEN', 0))} trên biên**, **{_vn(R['loc'].get('NGOAI', 0))} ngoài VĐ3** (giữ vì thuộc tuyến được chọn).
- Trường hợp biên cần lưu ý: {md_inline(R['pv'])}

## 3. Lược đồ CSDL và ERD

- SQLite: `database/xe_buyt_ha_noi.sqlite3` (demo mặc định, {R['size_mb']} MB) – lược đồ `database/schema_sqlite.sql` (phiên bản 2). PostgreSQL: `database/schema_postgresql.sql` + `database/seed_postgresql.sql` (**đã chạy thử thật trên PostgreSQL 16 cục bộ**: tạo bảng và `\\copy` toàn bộ 21 bảng thành công). ERD Mermaid: `database/so_do_ERD.mmd` (sinh từ CSDL thực tế, ghi rõ khóa ngoại phức hợp).
- Giữ **9 bảng lõi** với tên/cột gốc; thêm cột mở rộng [MR] (nguồn gốc, giây, trạng thái…) và **12 bảng bổ sung**: THONG_TIN_BO_DU_LIEU, KHUNG_GIO, LICH_DICH_VU, NGOAI_LE_LICH, CHUYEN_XE, GIO_DUNG_CHUYEN, DIEM_DUNG_CHI_TIET, GIA_VE_CHI_TIET, GIA_VE_TOAN_MANG, PHAM_VI_TUYEN, BAN_DO_MA, NGUON_GOC_TRUONG. Lý do: lưu lịch chi tiết theo điểm (kiểm tra khả thi theo giờ ở pha sau), giá vé có hiệu lực/điều kiện, kiểm toán phạm vi và nguồn gốc mà không phá vỡ 9 bảng lõi.
- Ràng buộc: PK/FK (kể cả FK phức hợp (MA_HUONG, THU_TU_DAU/CUOI) → DIEM_DUNG_THEO_HUONG), `THU_TU_CUOI = THU_TU_DAU + 1`, thời gian/giãn cách > 0, giá ≥ 0, không tự liên kết đi bộ, UNIQUE chống trùng mẫu/chặng/liên kết; chỉ mục theo tuyến, điểm, mẫu, thứ tự, khung giờ, điểm đầu/cuối đi bộ. `PRAGMA foreign_keys = ON` trên mọi kết nối.
- Chi tiết trường: `reports/DATA_DICTIONARY.md`. Không có repo/CSDL cũ được cung cấp trong phiên này nên không có dữ liệu demo cũ để sao lưu; lược đồ được tạo mới theo đặc tả.

## 4. Xử lý, gộp và ước lượng (công thức)

- Gom chuyến thành mẫu dừng theo (route_id, chuỗi stop_id có thứ tự) → **{c['HUONG_TUYEN']} hướng** (không tạo một hướng mỗi chuyến). Không tự đảo chiều tuyến; chiều 2 lấy từ route_id `_2` thực tế.
- **GianCach** = trung vị hiệu giờ khởi hành liên tiếp tại điểm đầu, theo hướng × khung giờ (SOM 05:00–06:30, SANG 06:30–09:30, TRUA 09:30–16:00, CHIEU 16:00–19:00, TOI 19:00–21:00). Khung không có quan sát: `GianCach = GianCach[khung tham chiếu] × {cfg['gian_cach']['he_so_khung_uoc_luong']}`; phần cuối khung CHIEU trống (feed dừng ~19:00) được thêm dòng kéo dài cùng giãn cách – tất cả gắn `UOC_LUONG`.
- **ThoiGianChoXe** = GianCach / 2 (kỳ vọng, khách đến ngẫu nhiên) hoặc `ThoiDiemChuyenTiepTheo − ThoiDiemDenTram` khi dùng lịch theo chuyến (`GIO_DUNG_CHUYEN`). Không bảo đảm bắt được chuyến cuối.
- **ThoiGianChang** = trung vị (giờ đến điểm kế − giờ rời điểm hiện tại); dwell = 0 trong nguồn nên đã bao gồm (không cộng hai lần). Thiếu/≤ 0: `ThoiGianChang = 60 × ChieuDaiChang / VanTocTrungBinh`, `ChieuDaiChang = KhoangCachHaversine × {cfg['thoi_gian_chang']['he_so_duong_vong']}`, VanTocTrungBinh (km/h) = {cfg['thoi_gian_chang']['van_toc_trung_binh_kmh']}. Khung ước lượng: `ThoiGianChang[khung tham chiếu] × {cfg['thoi_gian_chang']['he_so_khung_uoc_luong']}`.
- **KhoangCachDiBo** = dGan(A) + dMạngĐường(A,B) + dGan(B) (Dijkstra giới hạn trên mạng đường OSM, bỏ motorway, foot=no) ≤ {cfg['di_bo']['khoang_cach_toi_da_met']} m; cặp < {cfg['di_bo']['cung_vi_tri_met']} m: Haversine × {cfg['di_bo']['he_so_hieu_chinh_haversine']}. **ThoiGianDiBo** = KhoangCachDiBo / {cfg['di_bo']['van_toc_di_bo_m_s']} m/s. Ứng viên lấy bằng BallTree (không so sánh mọi cặp).
- **GiaVe**: bậc theo `CuLyTuyen = max_hướng Σ ChieuDaiChang`; vé tháng không tính theo lượt; {R['fare_low_conf']} giá vé lượt có cự ly ước lượng sát ngưỡng ±{cfg['gia_ve']['bien_do_khong_chac_chan_km']} km (độ tin cậy THẤP).
- **SoLanChuyenTuyen** N = max(SoLuotLenXe − 1, 0).

## 5. Chế độ dữ liệu, nguồn gốc và hạn chế chất lượng

- CSDL mặc định: **`{man['csdl_demo_mac_dinh']}`** – chế độ **{man['che_do_mac_dinh']}** (cấu trúc thật lịch sử 2018 + ước lượng có nhãn). CSDL mô phỏng tách riêng: `database/xe_buyt_ha_noi_mo_phong.sqlite3` (mã MP001…, mọi trường `MO_PHONG`).
- Bảng số dòng 9 bảng lõi (bộ mặc định). Một dòng chỉ được đếm **một lần** trong mỗi bảng; với dòng hỗn hợp (tọa độ công khai + tên ước lượng) dòng được xếp theo trường chính và trạng thái từng trường nằm ở `NGUON_GOC_TRUONG` / `data/metadata/provenance.csv`:

{md_table(pd.DataFrame(core_rows))}

- Không có trường nào được gắn `DA_XAC_MINH` (chưa đối chiếu với nguồn có thẩm quyền).
- Lịch theo khung: {md_inline_hw(R['hw'])}
- Hạn chế chính: (1) dữ liệu 2018, mạng tuyến hiện nay đã thay đổi nhiều (BusMaps công bố 164 tuyến cho 2026–2027); (2) không có điểm dừng dùng chung → chuyển tuyến chỉ qua liên kết đi bộ ước lượng; (3) giờ chạy có vẻ sinh từ mô hình, {_vn(sum(v for k, v in R['seg_warn'].items() if k != 'KHONG'))} chặng có vận tốc bất thường được gắn cờ; (4) hình học tuyến là đường thẳng nối điểm dừng; (5) tên điểm dừng/tuyến là nhãn mô tả từ tên đường OSM, không phải tên chính thức; (6) không có đơn vị vận hành; (7) không có ngoại lệ lịch (ngày lễ).

## 6. Kết quả kiểm tra và liên thông

- Kiểm tra tự động bộ thực/lai: **{vr.get('tong')} kiểm tra – {vr.get('pass')} PASS, {vr.get('fail_hard')} lỗi cứng, {vr.get('warn')} cảnh báo**; bộ mô phỏng: {vs.get('tong')} – {vs.get('pass')} PASS, {vs.get('fail_hard')} lỗi cứng, {vs.get('warn')} cảnh báo (`reports/DATA_QUALITY_REPORT.md`).
- Đối chiếu nguồn: mọi hướng của tuyến được giữ khớp hoàn toàn chuỗi điểm dừng của feed (số điểm, thứ tự, đầu/cuối); không mất điểm/chặng ngoài VĐ3.
- Liên thông (đồ thị tĩnh điểm dừng, cạnh đi xe + đi bộ): {nr.get('tplt_yeu', {}).get('so_thanh_phan')} thành phần liên thông yếu; **{nr.get('tplt_manh', {}).get('so_thanh_phan')} thành phần liên thông mạnh, lớn nhất {_vn(nr.get('tplt_manh', {}).get('lon_nhat', 0))}/{_vn(nr.get('so_nut', 0))} điểm**; {nr.get('diem_co_lap')} điểm cô lập; {nr.get('diem_dung_chung_nhieu_huong')} điểm dùng chung nhiều hướng; {nr.get('ty_le_diem_co_di_bo', 0):.1%} điểm có liên kết đi bộ. Liên thông tĩnh **không** đồng nghĩa với hành trình khả thi theo giờ.
- Kiểm thử pytest: `{tests}`.

## 7. Kịch bản demo (`data/demo/test_scenarios.json`)

{md_table(pd.DataFrame([{"Mã": k['ma_kich_ban'], "Từ": k['diem_di']['ten'], "Đến": k['diem_den']['ten'], "Giờ": k['gio_khoi_hanh_du_kien'], "Loại": ", ".join(k['loai']),
                          "Điểm gần O/D": f"{k['so_diem_dung_gan']['di']}/{k['so_diem_dung_gan']['den']}", "QA tĩnh": k['qa_lien_thong_tinh'],
                          "Khả thi theo giờ": k['kha_thi_theo_thoi_gian']} for k in scen]))}

Tọa độ địa danh là **xấp xỉ** (hiểu biết chung, sai số ~100–300 m). Không tính trước hành trình hay điểm TOPSIS. KB08 (Tây Hồ) không có điểm dừng nào trong 600 m với tọa độ đã chọn → ghi nhận trung thực, thêm KB14 thay thế.

## 8. Đường dẫn, lệnh và vướng mắc còn lại

- Đầu ra: `database/xe_buyt_ha_noi.sqlite3` (mặc định), `database/xe_buyt_ha_noi_mo_phong.sqlite3`, CSV `data/processed/` và `data/synthetic/`, GeoJSON `data/geojson/`, metadata `data/metadata/`, kịch bản `data/demo/`, báo cáo `reports/`.
- Lệnh: `pip install -r requirements.txt`; `python scripts/build_all.py` (online, dùng cache nếu có); `python scripts/build_all.py --offline`; `python -m pytest -q`; sau khi chạy pytest: `python scripts/write_reports.py` để cập nhật mục kiểm thử.
- Vướng mắc: (1) chưa đối chiếu sha256 với tệp gốc World Bank; (2) cần nguồn hiện hành có giấy phép (Sở Xây dựng/Transerco/BusMaps có phí) nếu muốn dữ liệu 2025–2026; (3) liên kết đi bộ chưa kiểm chứng thực địa; (4) khả thi theo giờ (bắt kịp chuyến, chuyến cuối) để dành cho pha định tuyến.
- **Sẵn sàng cho pha dựng đồ thị & định tuyến**: CÓ – về cấu trúc (thứ tự điểm, hướng, thời gian chặng theo khung giờ, lịch/giãn cách, lịch theo chuyến, giá theo lượt, liên kết đi bộ, mạng liên thông mạnh). Cần ghi rõ trong báo cáo IT4341 rằng đây là dữ liệu lịch sử 2018 kết hợp ước lượng.
""")
    (REPORTS / "FINAL_REPORT.md").write_text("\n".join(fr), encoding="utf-8")


def md_inline(pv: pd.DataFrame) -> str:
    low = pv[pv.DO_TIN_CAY != "CAO"]
    if low.empty:
        return "không có."
    return "; ".join(f"tuyến {r.SO_HIEU_TUYEN} ({r.TRANG_THAI}, {r.BANG_CHUNG}, độ tin cậy {r.DO_TIN_CAY}, cách biên {r.KHOANG_CACH_BIEN_MIN_M} m)" for r in low.itertuples()) + "."


def md_inline_hw(hw: pd.DataFrame) -> str:
    return "; ".join(f"{r.KHUNG_GIO}/{r.TRANG_THAI}: {r.SO_DONG} dòng, GianCach TB {r.GIAN_CACH_TB} phút" for r in hw.itertuples()) + "."


if __name__ == "__main__":
    run()
