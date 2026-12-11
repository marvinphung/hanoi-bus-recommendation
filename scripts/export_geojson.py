"""Xuất GeoJSON (WGS84): điểm dừng (Point), hướng tuyến đầy đủ không cắt (LineString), liên kết đi bộ (LineString).

GTFS nguồn không có shapes.txt → hình học hướng tuyến là đường gấp khúc nối các điểm dừng liên tiếp,
được gắn nhãn LOAI_HINH_HOC = XAP_XI_DUONG_THANG_NOI_DIEM_DUNG; KHÔNG phải hình học đường phố thật.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from common import metadata_dir, DB_REAL, DB_SYNTHETIC, GEOJSON, SYNTHETIC, connect, get_logger

log = get_logger("geojson")
CRS = {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}}


def _dump(path: Path, name: str, feats: list, note: str | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fc = {"type": "FeatureCollection", "name": name, "crs": CRS}
    if note:
        fc["ghi_chu"] = note
    fc["features"] = feats
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False, separators=(",", ":"))


def run(db: Path, outdir: Path):
    con = connect(db)
    dd = pd.read_sql_query("""SELECT d.MA_DIEM_DUNG, d.TEN_DIEM_DUNG, d.VI_DO, d.KINH_DO, d.VI_TRI_PHAM_VI,
                              (SELECT COUNT(*) FROM DIEM_DUNG_THEO_HUONG x WHERE x.MA_DIEM_DUNG=d.MA_DIEM_DUNG) SO_LUOT_HUONG
                              FROM DIEM_DUNG d ORDER BY d.MA_DIEM_DUNG""", con)
    mapping = pd.read_csv(metadata_dir(db)/"ban_do_ma.csv", dtype={"MA_GOC":str})
    dd["MA_GOC"] = dd.MA_DIEM_DUNG.map(mapping[mapping.BANG=="DIEM_DUNG"].set_index("MA_MOI").MA_GOC)
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.KINH_DO, 7), round(r.VI_DO, 7)]},
              "properties": {"MA_DIEM_DUNG": int(r.MA_DIEM_DUNG), "TEN_DIEM_DUNG": r.TEN_DIEM_DUNG, "MA_GOC": r.MA_GOC,
                             "VI_TRI_PHAM_VI": r.VI_TRI_PHAM_VI, "SO_LUOT_HUONG": int(r.SO_LUOT_HUONG)}} for r in dd.itertuples()]
    _dump(outdir / "diem_dung.geojson", "diem_dung", feats)
    pos = dd.set_index("MA_DIEM_DUNG")[["KINH_DO", "VI_DO"]]
    h = pd.read_sql_query("""SELECT h.MA_HUONG, h.CHIEU_DI, h.MA_HUONG_GOC, h.MO_TA, h.LA_VONG, t.MA_TUYEN, t.SO_HIEU_TUYEN, t.TEN_TUYEN FROM HUONG_TUYEN h JOIN TUYEN_DUONG t USING (MA_TUYEN)
                             ORDER BY h.MA_HUONG""", con)
    scope = pd.read_csv(metadata_dir(db)/"pham_vi_tuyen.csv").dropna(subset=["MA_TUYEN"])
    h["CAT_BIEN"] = h.MA_TUYEN.map(scope.set_index("MA_TUYEN").CAT_BIEN)
    seq = pd.read_sql_query("SELECT MA_HUONG, THU_TU, MA_DIEM_DUNG FROM DIEM_DUNG_THEO_HUONG ORDER BY MA_HUONG, THU_TU", con)
    feats = []
    for r in h.itertuples():
        s = seq[seq.MA_HUONG == r.MA_HUONG].MA_DIEM_DUNG
        coords = [[round(x, 7), round(y, 7)] for x, y in pos.loc[s].values]
        feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
                      "properties": {"MA_HUONG": int(r.MA_HUONG), "MA_TUYEN": int(r.MA_TUYEN), "SO_HIEU_TUYEN": r.SO_HIEU_TUYEN,
                                     "TEN_TUYEN": r.TEN_TUYEN, "CHIEU_DI": r.CHIEU_DI, "MA_HUONG_GOC": r.MA_HUONG_GOC, "MO_TA": r.MO_TA,
                                     "SO_DIEM_DUNG": len(coords), "LA_VONG": int(r.LA_VONG),
                                     "CAT_BIEN_VANH_DAI_3": None if pd.isna(r.CAT_BIEN) else int(r.CAT_BIEN),
                                     "LOAI_HINH_HOC": "XAP_XI_DUONG_THANG_NOI_DIEM_DUNG", "DA_CAT_THEO_RANH_GIOI": 0}})
    _dump(outdir / "tuyen_duong.geojson", "tuyen_duong", feats, "Mỗi feature là MỘT hướng tuyến đầy đủ, không cắt theo Vành đai 3. Hình học xấp xỉ: đường gấp khúc nối điểm dừng (nguồn không có shapes.txt).")
    w = pd.read_sql_query("SELECT MA_KET_NOI, MA_DIEM_DAU, MA_DIEM_CUOI, KHOANG_CACH_MET, THOI_GIAN_GIAY, DA_KIEM_CHUNG, PHUONG_PHAP FROM KET_NOI_DI_BO ORDER BY 1", con)
    a, b = pos.loc[w.MA_DIEM_DAU].values, pos.loc[w.MA_DIEM_CUOI].values
    feats = [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[round(a[i, 0], 6), round(a[i, 1], 6)], [round(b[i, 0], 6), round(b[i, 1], 6)]]},
              "properties": {"MA_KET_NOI": int(r.MA_KET_NOI), "MA_DIEM_DAU": int(r.MA_DIEM_DAU), "MA_DIEM_CUOI": int(r.MA_DIEM_CUOI),
                             "KHOANG_CACH_MET": r.KHOANG_CACH_MET, "DA_KIEM_CHUNG": int(r.DA_KIEM_CHUNG), "PHUONG_PHAP": r.PHUONG_PHAP}}
             for i, r in enumerate(w.itertuples())]
    _dump(outdir / "ket_noi_di_bo.geojson", "ket_noi_di_bo", feats, "Hình học là ĐOẠN THẲNG biểu diễn (không phải lối đi thật); khoảng cách đi bộ thật/ước lượng nằm ở KHOANG_CACH_MET, thời gian ở bảng KET_NOI_DI_BO.")
    con.close()
    log.info("GeoJSON → %s: %d điểm, %d hướng, %d liên kết đi bộ", outdir, len(dd), len(h), len(w))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["real", "synthetic"], default="real")
    a = ap.parse_args()
    run(DB_REAL, GEOJSON) if a.mode == "real" else run(DB_SYNTHETIC, SYNTHETIC / "geojson")
