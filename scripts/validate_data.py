"""Kiểm tra toàn vẹn, địa lý/phạm vi, thời gian, giá vé, đi bộ. Phân biệt lỗi CỨNG (HARD) và CẢNH BÁO (WARN).

Kết quả: reports/validation_<mode>.json. Mã thoát ≠ 0 nếu có lỗi cứng.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import Polygon
from shapely.validation import explain_validity

from common import (metadata_dir, read_json, CORE_TABLES, DB_REAL, DB_SYNTHETIC, GEOJSON, INTERIM, REPORTS, TRANG_THAI_HOP_LE, connect, get_logger,
                    haversine_m, load_yaml, now_iso, write_json)

log = get_logger("validate")


class Checker:
    def __init__(self):
        self.results = []

    def add(self, cid, cat, sev, ok, detail, value=None):
        self.results.append({"id": cid, "nhom": cat, "muc_do": sev, "ket_qua": "PASS" if ok else ("FAIL" if sev == "HARD" else "WARN"),
                             "chi_tiet": detail, "gia_tri": value})

    def summary(self):
        df = pd.DataFrame(self.results)
        return {"tong": len(df), "pass": int((df.ket_qua == "PASS").sum()), "fail_hard": int((df.ket_qua == "FAIL").sum()),
                "warn": int((df.ket_qua == "WARN").sum())}


def q(con, sql):
    return pd.read_sql_query(sql, con)


def run(db: Path, mode: str) -> dict:
    con = connect(db)
    C = Checker()
    cfg = load_yaml("estimation.yaml")
    # ------------------------------------------------ cấu trúc
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    C.add("S01", "cau_truc", "HARD", not fk, "PRAGMA foreign_key_check rỗng", len(fk))
    ic = con.execute("PRAGMA integrity_check").fetchone()[0]
    C.add("S02", "cau_truc", "HARD", ic == "ok", "PRAGMA integrity_check", ic)
    C.add("S03", "cau_truc", "HARD", con.execute("PRAGMA foreign_keys").fetchone()[0] == 1, "Khóa ngoại được bật trên kết nối kiểm tra")
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in CORE_TABLES}
    C.add("S04", "cau_truc", "HARD", all(v > 0 for v in counts.values()), "Mười hai bảng nghiệp vụ tồn tại và không rỗng", counts)
    d = q(con, "SELECT MA_HUONG, COUNT(*) n, MIN(THU_TU) mn, MAX(THU_TU) mx FROM DIEM_DUNG_THEO_HUONG GROUP BY 1")
    h = q(con, "SELECT MA_HUONG, SO_DIEM_DUNG FROM HUONG_TUYEN").merge(d, on="MA_HUONG", how="left")
    bad = h[(h.n != h.mx) | (h.mn != 1) | (h.n != h.SO_DIEM_DUNG) | (h.n < 2)]
    C.add("S05", "cau_truc", "HARD", bad.empty, "THU_TU liên tục 1..n, khớp SO_DIEM_DUNG, ≥ 2 điểm/hướng", len(bad))
    cov = q(con, """SELECT l.MA_HUONG, l.KHUNG_GIO, h.SO_DIEM_DUNG - 1 can, COUNT(DISTINCT c.THU_TU_DAU) co
                    FROM (SELECT DISTINCT MA_HUONG, KHUNG_GIO FROM LICH_HOAT_DONG) l JOIN HUONG_TUYEN h USING (MA_HUONG)
                    LEFT JOIN THOI_GIAN_CHANG c ON c.MA_HUONG = l.MA_HUONG AND c.KHUNG_GIO = l.KHUNG_GIO GROUP BY 1, 2""")
    C.add("S06", "cau_truc", "HARD", bool((cov.can == cov.co).all()), "Mọi chặng liên tiếp có thời gian cho mọi khung giờ có lịch",
          int((cov.can != cov.co).sum()))
    extra = con.execute("""SELECT COUNT(*) FROM THOI_GIAN_CHANG c WHERE NOT EXISTS (SELECT 1 FROM LICH_HOAT_DONG l
                           WHERE l.MA_HUONG=c.MA_HUONG AND l.KHUNG_GIO=c.KHUNG_GIO)""").fetchone()[0]
    C.add("S07", "cau_truc", "WARN", extra == 0, "Không có thời gian chặng cho khung giờ không có lịch", extra)
    seqs = q(con, "SELECT h.MA_TUYEN, d.MA_HUONG, GROUP_CONCAT(d.MA_DIEM_DUNG, ',') s FROM (SELECT * FROM DIEM_DUNG_THEO_HUONG ORDER BY MA_HUONG, THU_TU) d JOIN HUONG_TUYEN h USING (MA_HUONG) GROUP BY d.MA_HUONG")
    dup_in_route = seqs.duplicated(["MA_TUYEN", "s"]).sum()
    C.add("S08", "cau_truc", "HARD", dup_in_route == 0, "Không có mẫu dừng trùng lặp trong cùng tuyến", int(dup_in_route))
    dup_cross = seqs.duplicated(["s"]).sum()
    C.add("S08b", "cau_truc", "WARN", dup_cross == 0, "Không có hai tuyến khác nhau dùng chuỗi điểm dừng giống hệt", int(dup_cross))
    orphan = con.execute("SELECT COUNT(*) FROM DIEM_DUNG WHERE MA_DIEM_DUNG NOT IN (SELECT MA_DIEM_DUNG FROM DIEM_DUNG_THEO_HUONG)").fetchone()[0]
    C.add("S09", "cau_truc", "HARD", orphan == 0, "Không có điểm dừng mồ côi", orphan)
    r_np = con.execute("SELECT COUNT(*) FROM TUYEN_DUONG WHERE MA_TUYEN NOT IN (SELECT MA_TUYEN FROM HUONG_TUYEN)").fetchone()[0]
    p_nl = con.execute("SELECT COUNT(*) FROM HUONG_TUYEN WHERE MA_HUONG NOT IN (SELECT MA_HUONG FROM LICH_HOAT_DONG)").fetchone()[0]
    r_nf = con.execute("SELECT COUNT(*) FROM TUYEN_DUONG WHERE MA_TUYEN NOT IN (SELECT MA_TUYEN FROM BANG_GIA_VE WHERE LOAI_VE='VE_LUOT')").fetchone()[0]
    C.add("S10", "cau_truc", "HARD", r_np == 0 and p_nl == 0 and r_nf == 0, "Tuyến có hướng; hướng có lịch; tuyến có vé lượt",
          {"tuyen_khong_huong": r_np, "huong_khong_lich": p_nl, "tuyen_khong_ve_luot": r_nf})
    names = [r[0] for r in con.execute("SELECT TEN_DIEM_DUNG FROM DIEM_DUNG UNION ALL SELECT TEN_TUYEN FROM TUYEN_DUONG")]
    viet = sum(any(ord(ch) > 127 for ch in n) for n in names)
    C.add("S11", "cau_truc", "HARD", viet > 0 and all("�" not in n for n in names), "Unicode tiếng Việt được giữ nguyên (không ký tự thay thế)", viet)
    md = metadata_dir(db)
    mapping = pd.read_csv(md/"ban_do_ma.csv", dtype={"MA_GOC":str})
    for t, key in (("DIEM_DUNG", "MA_DIEM_DUNG"), ("TUYEN_DUONG", "MA_TUYEN")):
        miss = len({a[0] for a in con.execute(f"SELECT {key} FROM {t}")} - set(mapping[mapping.BANG==t].MA_MOI))
        C.add(f"S12_{t}", "cau_truc", "HARD", miss == 0, f"Mọi bản ghi {t} có ánh xạ mã gốc trong BAN_DO_MA", miss)
    # ------------------------------------------------ đối chiếu nguồn (chế độ thực)
    if mode == "real":
        from import_gtfs import load_or_run
        imp = load_or_run()
        pats = imp["base_patterns"]
        dbp = q(con, """SELECT h.MA_HUONG_GOC, GROUP_CONCAT(d.MA_DIEM_DUNG, '|') s FROM (SELECT * FROM DIEM_DUNG_THEO_HUONG ORDER BY MA_HUONG, THU_TU) d
                        JOIN HUONG_TUYEN h USING (MA_HUONG) GROUP BY d.MA_HUONG""")
        names = mapping[mapping.BANG=="DIEM_DUNG"].set_index("MA_MOI").MA_GOC.to_dict()
        dbp["s"] = dbp.s.map(lambda seq: "|".join(names[int(i)] for i in seq.split("|")))
        src = dict(zip(pats.route_id, pats.stop_ids.map("|".join)))
        mism = [r.MA_HUONG_GOC for r in dbp.itertuples() if src.get(r.MA_HUONG_GOC) != r.s]
        C.add("G06", "pham_vi", "HARD", not mism, "Chuỗi điểm dừng mỗi hướng khớp HOÀN TOÀN feed nguồn (số điểm, thứ tự, đầu/cuối, chiều)", len(mism))
        kept = set(q(con, "SELECT SO_HIEU_TUYEN FROM TUYEN_DUONG").SO_HIEU_TUYEN)
        src_kept = pats[pats.route_id.str.rsplit("_", n=1).str[0].isin(kept)]
        C.add("G06b", "pham_vi", "HARD", len(src_kept) == len(dbp), "Mọi hướng của tuyến được giữ đều có trong CSDL (không mất hướng)",
              {"nguon": len(src_kept), "csdl": len(dbp)})
        n_src_stops = len({s for x in src_kept.stop_ids for s in x})
        n_db_stops = counts["DIEM_DUNG"]
        C.add("G06c", "pham_vi", "HARD", n_src_stops == n_db_stops, "Không mất điểm dừng nào của tuyến được giữ (kể cả ngoài VĐ3)",
              {"nguon": n_src_stops, "csdl": n_db_stops})
        st = imp["base"].tables["stop_times"]
        md_trips = imp["base_trips"]
        md_trips = md_trips[md_trips.route_id.str.rsplit("_", n=1).str[0].isin(kept)]
        n_md = con.execute("SELECT COUNT(*) FROM CHUYEN_XE WHERE MA_CHUYEN_GOC LIKE 'MD:%'").fetchone()[0]
        C.add("G06d", "pham_vi", "HARD", n_md == len(md_trips), "Mọi chuyến MD của tuyến được giữ có trong CHUYEN_XE", {"nguon": len(md_trips), "csdl": n_md})
    # ------------------------------------------------ địa lý / phạm vi
    dd = q(con, "SELECT * FROM DIEM_DUNG")
    out_bb = dd[(dd.VI_DO < 20.5) | (dd.VI_DO > 21.5) | (dd.KINH_DO < 105.2) | (dd.KINH_DO > 106.2)]
    C.add("G01", "dia_ly", "WARN", out_bb.empty, "Tọa độ nằm trong khung Hà Nội mở rộng (20.5–21.5N, 105.2–106.2E)", len(out_bb))
    far = dd[(haversine_m(dd.VI_DO, dd.KINH_DO, 21.0287, 105.8524) > 35000)]
    C.add("G01b", "dia_ly", "WARN", far.empty, "Điểm dừng ngoại thành xa (> 35 km từ Hồ Gươm) – chỉ gắn cờ, không xóa", len(far))
    dupc = dd.duplicated(["VI_DO", "KINH_DO"], keep=False).sum()
    C.add("G02", "dia_ly", "WARN", True, "Số điểm dừng trùng tọa độ chính xác (điểm khác tuyến cùng vị trí vật lý – giữ nguyên, không gộp)", int(dupc))
    audit = pd.read_csv(md/"kiem_tra_chang.csv")
    seg = audit.groupby(["MA_HUONG","THU_TU_DAU"]).KC_HAVERSINE_M.max().rename("d").reset_index()
    C.add("G03", "dia_ly", "WARN", (seg.d <= 5000).all(), "Khoảng cách chặng liên tiếp ≤ 5 km", int((seg.d > 5000).sum()))
    C.add("G03b", "dia_ly", "WARN", (seg.d > 0).all(), "Không có chặng dài 0 m (hai điểm liên tiếp trùng tọa độ)", int((seg.d <= 0).sum()))
    with open(GEOJSON / "ranh_gioi_vanh_dai_3.geojson", encoding="utf-8") as f:
        gj = json.load(f)
    poly = Polygon(gj["features"][0]["geometry"]["coordinates"][0])
    props = gj["features"][0]["properties"]
    C.add("G04", "pham_vi", "HARD", poly.is_valid and poly.exterior.is_closed and "nguon" in props and "loai" in props,
          "Đa giác VĐ3 hợp lệ, khép kín, có nguồn & nhãn xấp xỉ", explain_validity(poly))
    pv = pd.read_csv(md/"pham_vi_tuyen.csv")
    kept = pv[pv.TRANG_THAI == "GIU_LAI"]
    C.add("G05", "pham_vi", "HARD", bool((kept.BANG_CHUNG != "KHONG_GIAO").all()), "Mọi tuyến giữ lại có bằng chứng giao/điểm trong VĐ3", int((kept.BANG_CHUNG == "KHONG_GIAO").sum()))
    excl = pv[pv.TRANG_THAI == "LOAI_BO"]
    C.add("G05b", "pham_vi", "HARD", bool((excl.SO_DIEM_TRONG + excl.SO_DIEM_TREN_BIEN == 0).all()), "Không tuyến nào có điểm trong VĐ3 bị loại nhầm", len(excl))
    loc = dict(con.execute("SELECT VI_TRI_PHAM_VI, COUNT(*) FROM DIEM_DUNG GROUP BY 1").fetchall())
    C.add("G07", "pham_vi", "INFO", True, "Thống kê phạm vi", {"diem_trong": loc.get("TRONG", 0), "diem_tren_bien": loc.get("TREN_BIEN", 0),
                                                              "diem_ngoai_duoc_giu": loc.get("NGOAI", 0), "tuyen_giu": len(kept), "tuyen_loai": len(excl),
                                                              "tuyen_cat_bien": int(kept.CAT_BIEN.sum())})
    C.add("G08", "pham_vi", "HARD", loc.get("NGOAI", 0) > 0, "Điểm dừng ngoài VĐ3 của tuyến được giữ vẫn được giữ", loc.get("NGOAI", 0))
    # ------------------------------------------------ thời gian
    l = q(con, "SELECT * FROM LICH_HOAT_DONG")
    C.add("T01", "thoi_gian", "HARD", bool((l.GIAN_CACH_PHUT > 0).all() and (l.GIAY_KET_THUC >= l.GIAY_BAT_DAU).all()), "Giãn cách > 0, giờ kết thúc ≥ giờ bắt đầu")
    kg = q(con, "SELECT * FROM KHUNG_GIO").set_index("MA_KHUNG_GIO")
    inwin = l.apply(lambda r: kg.loc[r.KHUNG_GIO, "GIAY_BAT_DAU"] <= r.GIAY_BAT_DAU < kg.loc[r.KHUNG_GIO, "GIAY_KET_THUC"], axis=1)
    C.add("T01b", "thoi_gian", "HARD", bool(inwin.all()), "Giờ bắt đầu nằm trong khung giờ khai báo", int((~inwin).sum()))
    hms_ok = all(int(a.split(":")[0]) * 3600 + int(a.split(":")[1]) * 60 + int(a.split(":")[2]) == b for a, b in zip(l.GIO_BAT_DAU, l.GIAY_BAT_DAU))
    C.add("T01c", "thoi_gian", "HARD", hms_ok, "GIO_BAT_DAU (HH:MM:SS, cho phép >24h) khớp GIAY_BAT_DAU")
    t = q(con, "SELECT MA_CHANG, THOI_GIAN_PHUT, TRANG_THAI FROM THOI_GIAN_CHANG").merge(audit,on="MA_CHANG",how="left",validate="one_to_one")
    C.add("T02", "thoi_gian", "HARD", bool((t.THOI_GIAN_PHUT > 0).all()), "Thời gian chặng > 0")
    C.add("T02b", "thoi_gian", "WARN", t.CANH_BAO.isna().all(), "Không có chặng vận tốc bất thường (giữ giá trị nguồn, gắn cờ)", t.CANH_BAO.value_counts().to_dict())
    g = q(con, "SELECT MA_CHUYEN, THU_TU, GIAY_DEN, GIAY_DI FROM GIO_DUNG_CHUYEN ORDER BY MA_CHUYEN, THU_TU")
    nxt = g.groupby("MA_CHUYEN").GIAY_DEN.shift(-1)
    mono = ((nxt.isna()) | (nxt >= g.GIAY_DI)).all() and (g.GIAY_DI >= g.GIAY_DEN).all()
    C.add("T03", "thoi_gian", "HARD", bool(mono), "Giờ đến/rời theo thứ tự không giảm trong mỗi chuyến")
    ln = q(con, "SELECT c.MA_CHUYEN, h.SO_DIEM_DUNG, (SELECT COUNT(*) FROM GIO_DUNG_CHUYEN g WHERE g.MA_CHUYEN=c.MA_CHUYEN) n FROM CHUYEN_XE c JOIN HUONG_TUYEN h USING (MA_HUONG)")
    C.add("T03b", "thoi_gian", "HARD", bool((ln.SO_DIEM_DUNG == ln.n).all()), "Mỗi chuyến có giờ tại đúng mọi điểm của hướng", int((ln.SO_DIEM_DUNG != ln.n).sum()))
    over24 = int((g.GIAY_DEN >= 86400).sum())
    C.add("T04", "thoi_gian", "INFO", True, "Số mốc giờ ≥ 24:00:00 (lưu dạng giây từ đầu ngày dịch vụ, không cắt)", over24)
    cal = q(con, "SELECT * FROM LICH_DICH_VU")
    mismatched = con.execute("""SELECT COUNT(*) FROM GIO_DUNG_CHUYEN g JOIN CHUYEN_XE c USING(MA_CHUYEN)
        LEFT JOIN DIEM_DUNG_THEO_HUONG d ON c.MA_HUONG=d.MA_HUONG AND g.THU_TU=d.THU_TU
        WHERE d.MA_DIEM_DUNG IS NULL""").fetchone()[0]
    C.add("T03c", "thoi_gian", "HARD", mismatched==0, "Thứ tự giờ dừng thuộc đúng hướng của chuyến", mismatched)
    C.add("T05", "thoi_gian", "WARN", bool((cal.LA_LICH_SU == 0).all()), "Lịch dịch vụ còn hiệu lực (cảnh báo nếu là lịch lịch sử)",
          cal[["MA_DICH_VU", "NGAY_BAT_DAU", "NGAY_KET_THUC", "LA_LICH_SU"]].to_dict("records"))

    est_share = float((l.TRANG_THAI.isin(["UOC_LUONG", "MO_PHONG"])).mean())
    C.add("T06", "thoi_gian", "WARN", est_share < 0.5, "Tỷ lệ dòng lịch là ước lượng/mô phỏng < 50%", round(est_share, 3))
    # ------------------------------------------------ giá vé
    gv = q(con, "SELECT * FROM BANG_GIA_VE")
    C.add("F01", "gia_ve", "HARD", bool((gv.SO_TIEN >= 0).all() and (pd.read_csv(md/"gia_ve_chi_tiet.csv").DON_VI_TIEN=="VND").all()), "Giá ≥ 0, đơn vị VND")
    C.add("F02", "gia_ve", "HARD", bool(gv.TRANG_THAI.notna().all()), "Mọi giá vé có trạng thái nguồn gốc (ước lượng được gắn nhãn)")
    C.add("F03", "gia_ve", "HARD", bool((gv[gv.LOAI_VE.str.startswith("VE_THANG")].PHAM_VI_TINH == "MOI_THANG").all()), "Vé tháng không bị tính theo lượt lên xe")
    # ------------------------------------------------ đi bộ
    w = q(con, "SELECT * FROM KET_NOI_DI_BO").merge(pd.read_csv(md/"kiem_tra_di_bo.csv"),on="MA_KET_NOI",how="left",validate="one_to_one")
    dmax = cfg["di_bo"]["khoang_cach_toi_da_met"]
    v = cfg["di_bo"]["van_toc_di_bo_m_s"]
    C.add("W01", "di_bo", "HARD", bool((w.MA_DIEM_DAU != w.MA_DIEM_CUOI).all() and not w.duplicated(["MA_DIEM_DAU", "MA_DIEM_CUOI"]).any()),
          "Không tự liên kết, không trùng liên kết có hướng")
    C.add("W02", "di_bo", "HARD", bool((w.KHOANG_CACH_MET <= dmax + 1e-6).all() and (w.KHOANG_CACH_MET >= w.KHOANG_CACH_THANG_MET - 1e-6).all()),
          f"Khoảng cách đi bộ ≤ {dmax} m và ≥ khoảng cách chim bay")
    C.add("W03", "di_bo", "HARD", bool(np.allclose(w.THOI_GIAN_GIAY, w.KHOANG_CACH_MET / v, atol=0.11)), f"ThoiGianDiBo = KhoangCachDiBo / {v} m/s")
    C.add("W04", "di_bo", "HARD", bool((w[w.TRANG_THAI != "DA_XAC_MINH"].DA_KIEM_CHUNG == 0).all()), "Liên kết ước lượng/mô phỏng có DA_KIEM_CHUNG = false")
    C.add("W05", "di_bo", "INFO", True, "Phân bố phương pháp tính khoảng cách đi bộ", w.PHUONG_PHAP.value_counts().to_dict())
    # ------------------------------------------------ nguồn gốc
    bad = 0
    for tbl in ("LICH_HOAT_DONG", "THOI_GIAN_CHANG", "KET_NOI_DI_BO", "BANG_GIA_VE"):
        bad += con.execute(f"SELECT COUNT(*) FROM {tbl} WHERE TRANG_THAI NOT IN ({','.join(repr(x) for x in TRANG_THAI_HOP_LE)})").fetchone()[0]
    C.add("P01", "nguon_goc", "HARD", bad == 0, "Mọi bản ghi vận hành có trạng thái nguồn gốc hợp lệ", bad)
    info = read_json(md/"thong_tin_bo_du_lieu.json")
    C.add("P02", "nguon_goc", "HARD", "CHE_DO_DU_LIEU" in info and "LA_CSDL_DEMO_MAC_DINH" in info, "CSDL ghi rõ chế độ dữ liệu và có phải demo mặc định", info.get("CHE_DO_DU_LIEU"))
    con.close()
    out = {"db": str(db.name), "mode": mode, "thoi_diem": now_iso(), "tong_hop": C.summary(), "ket_qua": C.results, "so_dong": counts}
    REPORTS.mkdir(exist_ok=True)
    write_json(REPORTS / f"validation_{mode}.json", out)
    log.info("[%s] %s", mode, out["tong_hop"])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["real", "synthetic"], default="real")
    a = ap.parse_args()
    res = run(DB_REAL if a.mode == "real" else DB_SYNTHETIC, a.mode)
    sys.exit(1 if res["tong_hop"]["fail_hard"] else 0)
