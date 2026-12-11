"""Dựng đa giác Vành đai 3 và chọn tuyến theo quy tắc CẤP TUYẾN.

Đa giác: lấy các đoạn đường OSM cấu thành Vành đai 3 (ref chứa CT.37 hoặc tên các đoạn thành phần),
làm dày điểm, quét theo góc quanh tâm (bin 0,5°) và lấy trung vị bán kính trong mỗi bin (khử đường
đôi/làn song hành); bin trống được nội suy tuyến tính theo góc. Một đoạn phía Bắc (Đông Anh) không có
ref CT.37 trong bản cache được nối thẳng và gắn nhãn XẤP XỈ.

Chọn tuyến: một tuyến (cấp cha) được giữ nếu ÍT NHẤT MỘT mẫu dừng có điểm dừng nằm trong/trên biên đa
giác HOẶC hình học của mẫu cắt đa giác. GTFS nguồn không có shapes.txt nên hình học là đường gấp khúc
nối các điểm dừng liên tiếp (xấp xỉ, ghi rõ). Khi đã giữ, toàn bộ tuyến (mọi hướng, mọi điểm, mọi chặng)
được giữ nguyên – không cắt tại ranh giới.
"""
from __future__ import annotations

import gzip
import json
import pickle

import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.validation import explain_validity

from common import (GEOJSON, INTERIM, METADATA, RAW, LocalProjection, get_logger, load_yaml, now_iso, write_json)

log = get_logger("scope")
PROJ = LocalProjection()


# ------------------------------------------------------------------ OSM
def load_osm_roads(cache=True):
    pk = INTERIM / "osm_roads.pkl"
    if cache and pk.exists():
        with open(pk, "rb") as f:
            return pickle.load(f)
    nodes, ways, meta = {}, [], []
    for p in sorted((RAW / "osm").glob("*.json.gz")):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            d = json.load(f)
        meta.append({"file": p.name, "osm_base": d.get("osm3s", {}).get("timestamp_osm_base")})
        for e in d["elements"]:
            if e["type"] == "node":
                nodes[e["id"]] = (e["lat"], e["lon"])
            elif e["type"] == "way":
                ways.append({"id": e["id"], "nodes": e["nodes"], "tags": e.get("tags", {})})
    # loại way trùng (các ô cache chồng lấn)
    seen, uniq = set(), []
    for w in ways:
        if w["id"] not in seen:
            seen.add(w["id"])
            uniq.append(w)
    out = {"nodes": nodes, "ways": uniq, "meta": meta}
    INTERIM.mkdir(parents=True, exist_ok=True)
    with open(pk, "wb") as f:
        pickle.dump(out, f)
    return out


def _densify(xy: np.ndarray, step: float) -> np.ndarray:
    out = [xy[0]]
    for a, b in zip(xy[:-1], xy[1:]):
        d = np.hypot(*(b - a))
        n = max(1, int(np.ceil(d / step)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    return np.array(out)


def build_polygon(osm=None, cfg=None) -> tuple[Polygon, dict]:
    cfg = cfg or load_yaml("scope.yaml")["polygon"]
    osm = osm or load_osm_roads()
    nodes, bb = osm["nodes"], cfg["component_bbox"]
    comps, used = [], {}
    for w in osm["ways"]:
        t = w["tags"]
        if t.get("highway") not in cfg["component_highways"]:
            continue
        by_ref = any(r in t.get("ref", "") for r in cfg["component_ref_contains"])
        by_name = t.get("name") in cfg["component_names"]
        if not (by_ref or by_name):
            continue
        pts = [nodes[i] for i in w["nodes"] if i in nodes]
        if len(pts) < 2:
            continue
        lat = np.array([p[0] for p in pts]); lon = np.array([p[1] for p in pts])
        inside = (lat >= bb["min_lat"]) & (lat <= bb["max_lat"]) & (lon >= bb["min_lon"]) & (lon <= bb["max_lon"])
        if inside.mean() < 0.5:
            continue
        x, y = PROJ.fwd(lat, lon)
        comps.append(_densify(np.c_[x, y], cfg["densify_meters"]))
        key = f"{t.get('name', '(không tên)')} | ref={t.get('ref', '')}"
        used[key] = used.get(key, 0) + 1
    gaps = []
    for g in cfg.get("gap_fill_segments", []):
        x, y = PROJ.fwd(np.array([g["from"][0], g["to"][0]]), np.array([g["from"][1], g["to"][1]]))
        comps.append(_densify(np.c_[x, y], cfg["densify_meters"]))
        gaps.append(g)
    pts = np.vstack(comps)
    cx, cy = PROJ.fwd(cfg["center_lat"], cfg["center_lon"])
    ang = np.degrees(np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)) % 360
    rad = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    nb = int(round(360 / cfg["angular_bin_degrees"]))
    b = np.minimum((ang / cfg["angular_bin_degrees"]).astype(int), nb - 1)
    med = np.full(nb, np.nan)
    spread = np.zeros(nb)
    for i in range(nb):
        r = rad[b == i]
        if len(r):
            med[i] = np.median(r)
            spread[i] = np.percentile(r, 90) - np.percentile(r, 10)
    empty = int(np.isnan(med).sum())
    centers = (np.arange(nb) + 0.5) * cfg["angular_bin_degrees"]
    ok = ~np.isnan(med)
    med_f = np.interp(centers, np.r_[centers[ok] - 360, centers[ok], centers[ok] + 360], np.r_[med[ok], med[ok], med[ok]])
    xs = cx + med_f * np.cos(np.radians(centers))
    ys = cy + med_f * np.sin(np.radians(centers))
    poly_xy = Polygon(np.c_[xs, ys]).simplify(cfg["simplify_meters"])
    lat, lon = PROJ.inv(*np.array(poly_xy.exterior.coords).T)
    poly = Polygon(np.c_[lon, lat])
    info = {
        "method": "Quét góc 0,5° quanh tâm (21.03, 105.85); trung vị bán kính các điểm đã làm dày của đoạn đường OSM cấu thành Vành đai 3; bin trống nội suy tuyến tính.",
        "components_used": used, "gap_fill_segments": gaps,
        "n_bins": nb, "empty_bins_interpolated": empty,
        "bins_with_spread_gt_500m": int((spread > 500).sum()),
        "valid": poly.is_valid, "validity": explain_validity(poly),
        "area_km2": round(poly_xy.area / 1e6, 2), "perimeter_km": round(poly_xy.length / 1000, 2),
        "n_vertices": len(poly.exterior.coords),
        "crs": "EPSG:4326",
    }
    lo, hi = cfg["expected_perimeter_km"]
    info["perimeter_plausible"] = lo <= info["perimeter_km"] <= hi
    return poly, info


def save_polygon(poly: Polygon, info: dict, osm_meta: list):
    fc = {"type": "FeatureCollection", "name": "ranh_gioi_vanh_dai_3",
          "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
          "features": [{"type": "Feature", "geometry": mapping(poly), "properties": {
              "ten": "Vùng bên trong Vành đai 3 Hà Nội (gồm cả biên)",
              "loai": "XAP_XI_TU_DUONG_OSM",
              "nguon": "OpenStreetMap contributors (ODbL) – bản cache Overpass", "osm_base": [m["osm_base"] for m in osm_meta],
              "ngay_tao": now_iso(), **{k: v for k, v in info.items() if k not in ("components_used",)},
              "components_used": json.dumps(info["components_used"], ensure_ascii=False),
              "gap_fill_segments": json.dumps(info["gap_fill_segments"], ensure_ascii=False),
              "ghi_chu": "Đường biên là trung tuyến xấp xỉ của Vành đai 3, không phải ranh giới hành chính. Đoạn Đông Anh (Hoàng Sa → cầu Thạc Quả) là nội suy thẳng."}}]}
    GEOJSON.mkdir(parents=True, exist_ok=True)
    write_json(GEOJSON / "ranh_gioi_vanh_dai_3.geojson", fc, indent=1)


def load_polygon() -> Polygon | None:
    """Đọc đa giác đã lưu (dùng khi chạy offline không có cache OSM)."""
    p = GEOJSON / "ranh_gioi_vanh_dai_3.geojson"
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as f:
        g = json.load(f)["features"][0]["geometry"]
    return Polygon(g["coordinates"][0])


# ------------------------------------------------------------------ phân loại
class ScopeTester:
    def __init__(self, poly: Polygon, tol_m: float, band_m: float):
        lat, lon = np.array(poly.exterior.coords)[:, 1], np.array(poly.exterior.coords)[:, 0]
        self.poly_xy = Polygon(np.c_[PROJ.fwd(lat, lon)])
        self.boundary = self.poly_xy.exterior
        self.tol, self.band = tol_m, band_m

    def point_flags(self, lat, lon):
        x, y = PROJ.fwd(np.asarray(lat), np.asarray(lon))
        flags, dists = [], []
        for a, b in zip(np.atleast_1d(x), np.atleast_1d(y)):
            p = Point(a, b)
            d = self.boundary.distance(p)
            inside = self.poly_xy.contains(p)
            flags.append("B" if d <= self.tol else ("I" if inside else "O"))
            dists.append(d if not inside else -d)
        return flags, dists

    def classify_pattern(self, lat, lon) -> dict:
        flags, dists = self.point_flags(lat, lon)
        x, y = PROJ.fwd(np.asarray(lat), np.asarray(lon))
        n_i = sum(f in "IB" for f in flags)
        crosses = False
        if len(x) >= 2:
            crosses = LineString(np.c_[x, y]).intersects(self.poly_xy)
        # chuỗi I/O rút gọn (B tính là I)
        comp = []
        for f in flags:
            c = "I" if f in "IB" else "O"
            if not comp or comp[-1] != c:
                comp.append(c)
        crossings = sum(1 for a, b in zip(comp[:-1], comp[1:]) if a != b)
        if n_i > 0:
            evidence, conf = "DIEM_DUNG_TRONG_HOAC_TREN_BIEN", ("CAO" if n_i >= 2 else "TRUNG_BINH")
        elif crosses:
            evidence, conf = "HINH_HOC_XAP_XI_CAT_DA_GIAC", "THAP"
        else:
            evidence, conf = "KHONG_GIAO", ("THAP" if min(dists) <= self.band else "CAO")
        return {"qualifies": bool(n_i > 0 or crosses), "n_inside": int(sum(f == "I" for f in flags)),
                "n_boundary": int(sum(f == "B" for f in flags)), "n_outside": int(sum(f == "O" for f in flags)),
                "io_sequence": "→".join(comp), "n_boundary_transitions": crossings, "line_intersects": bool(crosses),
                "evidence": evidence, "confidence": conf, "min_signed_dist_m": float(min(dists)), "flags": flags}


def run(imp=None):
    cfg = load_yaml("scope.yaml")
    osm = load_osm_roads()
    poly, info = build_polygon(osm, cfg["polygon"])
    if not info["valid"]:
        raise RuntimeError(f"Đa giác không hợp lệ: {info['validity']}")
    save_polygon(poly, info, osm["meta"])
    log.info("Đa giác VĐ3: diện tích %.1f km², chu vi %.1f km, hợp lệ=%s", info["area_km2"], info["perimeter_km"], info["valid"])
    if imp is None:
        with open(INTERIM / "gtfs_import.pkl", "rb") as f:
            imp = pickle.load(f)
    stops = imp["base"].tables["stops"].set_index("stop_id")
    pats = imp["base_patterns"].copy()
    tester = ScopeTester(poly, cfg["selection"]["boundary_tolerance_m"], cfg["selection"]["uncertain_boundary_band_m"])
    rows, stop_flag = [], {}
    for r in pats.itertuples():
        s = stops.loc[list(r.stop_ids)]
        c = tester.classify_pattern(s.stop_lat.values, s.stop_lon.values)
        for sid, fl in zip(r.stop_ids, c.pop("flags")):
            stop_flag[sid] = fl
        rows.append({"route_id": r.route_id, "pattern_sig": r.pattern_sig, "n_stops": len(r.stop_ids), **c})
    pat_scope = pd.DataFrame(rows)
    pat_scope["parent_route"] = pat_scope.route_id.str.rsplit("_", n=1).str[0]
    audit = []
    for parent, g in pat_scope.groupby("parent_route", sort=False):
        q = g[g.qualifies]
        inc = len(q) > 0
        if inc:
            ev = "DIEM_DUNG_TRONG_HOAC_TREN_BIEN" if (q.evidence == "DIEM_DUNG_TRONG_HOAC_TREN_BIEN").any() else "HINH_HOC_XAP_XI_CAT_DA_GIAC"
            conf = "CAO" if (q.confidence == "CAO").any() else ("TRUNG_BINH" if (q.confidence == "TRUNG_BINH").any() else "THAP")
            reason = (f"{len(q)}/{len(g)} mẫu dừng đạt; {int(q.n_inside.sum() + q.n_boundary.sum())} lượt điểm dừng trong/trên biên; "
                      "giữ nguyên toàn tuyến, mọi hướng và điểm ngoài VĐ3")
        else:
            ev, conf = "KHONG_GIAO", ("THAP" if (g.confidence == "THAP").any() else "CAO")
            reason = "Không mẫu dừng nào có điểm dừng trong/trên biên và đường nối điểm dừng (xấp xỉ) không cắt đa giác"
        audit.append({
            "SO_HIEU_TUYEN": parent, "MA_TUYEN_GOC": ";".join(g.route_id), "TRANG_THAI": "GIU_LAI" if inc else "LOAI_BO",
            "SO_MAU_DUNG": len(g), "MAU_DAT": ";".join(q.route_id), "BANG_CHUNG": ev, "DO_TIN_CAY": conf,
            "SO_DIEM_TRONG": int(g.n_inside.sum()), "SO_DIEM_TREN_BIEN": int(g.n_boundary.sum()),
            "SO_DIEM_NGOAI": int(g.n_outside.sum()),
            "CHUOI_IO": " | ".join(f"{a}:{b}" for a, b in zip(g.route_id, g.io_sequence)),
            "SO_LAN_DOI_IO_TOI_DA": int(g.n_boundary_transitions.max()),
            "CAT_BIEN": bool((g.n_boundary_transitions > 0).any() or ((g.n_outside > 0) & g.qualifies).any()),
            "KHOANG_CACH_BIEN_MIN_M": round(float(g.min_signed_dist_m.min()), 1),
            "HINH_HOC_DUNG": "DUONG_GAP_KHUC_NOI_DIEM_DUNG_XAP_XI (GTFS không có shapes.txt)", "LY_DO": reason})
    audit = pd.DataFrame(audit)
    METADATA.mkdir(parents=True, exist_ok=True)
    audit.to_csv(METADATA / "scope_audit.csv", index=False, encoding="utf-8")
    pat_scope.to_csv(INTERIM / "pattern_scope.csv", index=False, encoding="utf-8")
    out = {"polygon": poly, "polygon_info": info, "pattern_scope": pat_scope, "audit": audit, "stop_flag": stop_flag}
    with open(INTERIM / "scope.pkl", "wb") as f:
        pickle.dump(out, f)
    log.info("Tuyến: %d phát hiện, %d giữ, %d loại", len(audit), (audit.TRANG_THAI == "GIU_LAI").sum(), (audit.TRANG_THAI == "LOAI_BO").sum())
    return out


if __name__ == "__main__":
    run()
