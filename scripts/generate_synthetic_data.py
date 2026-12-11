"""Sinh mạng xe buýt MÔ PHỎNG (tách biệt hoàn toàn với dữ liệu thực/lai) – tất định với hạt giống cố định.

- Mã tuyến MP001…; không gian tên MO_PHONG; mọi trường có TRANG_THAI = MO_PHONG.
- Hành lang tuyến bám mạng đường OSM thật (đường ngắn nhất có trọng số ưu tiên trục chính) giữa các
  "điểm nút" (hub) đặt gần các địa danh Hà Nội (tọa độ XẤP XỈ). Nếu không có cache OSM: hành lang là
  đường gấp khúc giữa các hub (vẫn tất định).
- Điểm dừng cách nhau ~330 m, lệch 12 m sang phải theo hướng chạy → điểm dừng hai chiều là khác nhau;
  các tuyến chạy cùng chiều trên cùng đoạn đường dùng chung điểm dừng (bán kính 60 m).
- Áp dụng CÙNG quy tắc chọn tuyến theo Vành đai 3; có tuyến cố ý cắt biên nhiều lần và tuyến nằm ngoài
  hoàn toàn (để kiểm tra loại bỏ).
"""
from __future__ import annotations

import pickle

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from common import INTERIM, MO_PHONG, LocalProjection, get_logger, haversine_m, hms_to_seconds, load_yaml, seconds_to_hms

log = get_logger("synthetic")
SEED = 20241
PROJ = LocalProjection()

# Hub: (mã, tên, vĩ độ, kinh độ) – tọa độ XẤP XỈ theo hiểu biết chung, chưa đối chiếu nguồn chính thức.
HUBS = [
    ("HG", "Hồ Gươm", 21.0287, 105.8524), ("LB", "Điểm trung chuyển Long Biên", 21.0415, 105.8490),
    ("GB", "Bến xe Giáp Bát", 20.9806, 105.8413), ("MD", "Bến xe Mỹ Đình", 21.0282, 105.7780),
    ("CG", "Công viên Cầu Giấy", 21.0310, 105.7960), ("HD", "Hà Đông", 20.9714, 105.7788),
    ("YN", "Bến xe Yên Nghĩa", 20.9502, 105.7469), ("GL", "Bến xe Gia Lâm", 21.0484, 105.8783),
    ("NN", "Bến xe Nước Ngầm", 20.9645, 105.8425), ("NTL", "Bến xe Nam Thăng Long", 21.0675, 105.7900),
    ("BK", "Đại học Bách khoa Hà Nội", 21.0050, 105.8436), ("QG", "Đại học Quốc gia Hà Nội", 21.0380, 105.7826),
    ("TC", "Times City", 20.9950, 105.8680), ("LD", "Linh Đàm", 20.9680, 105.8290), ("TH", "Tây Hồ", 21.0650, 105.8200),
    ("NTS", "Ngã Tư Sở", 21.0030, 105.8200), ("KM", "Kim Mã", 21.0320, 105.8200), ("AL", "Aeon Long Biên", 21.0270, 105.8990),
    ("DA", "Đông Anh", 21.1370, 105.8480), ("SD", "Sài Đồng", 21.0330, 105.9100), ("TT", "Thanh Trì", 20.9400, 105.8500),
    ("PV", "Pháp Vân", 20.9600, 105.8450), ("CL", "Cầu Diễn", 21.0390, 105.7620), ("VT", "Văn Điển", 20.9480, 105.8440),
]
HUB = {h[0]: h for h in HUBS}

# Danh sách tuyến: chuỗi hub đi qua. Một số tuyến cố ý vào–ra Vành đai 3 nhiều lần; 2 tuyến nằm ngoài hoàn toàn.
ROUTES = [
    ["GL", "LB", "HG", "BK", "NTS", "HD", "YN"], ["HG", "KM", "CG", "MD"], ["GB", "BK", "HG", "LB", "GL"], ["GB", "LD", "HD"],
    ["MD", "CG", "KM", "HG", "TC"], ["NTL", "CG", "NTS", "GB"], ["NN", "GB", "BK", "KM", "TH"], ["QG", "CG", "KM", "HG", "LB"],
    ["YN", "HD", "NTS", "BK", "TC"], ["LB", "AL", "SD"], ["DA", "TH", "KM", "BK", "GB"], ["MD", "QG", "NTL", "TH", "LB"],
    ["HD", "LD", "PV", "VT"], ["TC", "BK", "NTS", "CG", "QG"], ["GL", "SD", "AL", "TC", "GB"], ["CL", "MD", "CG", "KM", "HG"],
    ["NN", "PV", "LD", "NTS", "KM"], ["DA", "GL", "LB", "HG"], ["YN", "HD", "MD", "NTL"], ["TT", "VT", "GB", "BK", "HG"],
    ["MD", "CG", "NTS", "BK", "TC", "AL"], ["TH", "KM", "NTS", "LD"], ["QG", "MD", "HD"], ["GB", "TC", "AL", "GL"],
    ["CL", "QG", "CG", "TH", "LB"], ["HG", "TC", "PV", "NN"], ["LB", "KM", "CG", "MD", "CL"], ["BK", "HG", "LB", "AL", "SD"],
    ["NTL", "TH", "LB", "GL", "SD"], ["HD", "NTS", "KM", "TH", "DA"], ["YN", "HD", "LD", "GB", "TC"], ["VT", "NN", "PV", "TC", "AL"],
    ["MD", "NTS", "BK", "GB", "NN"], ["CG", "NTS", "LD", "PV"], ["QG", "KM", "HG", "BK"], ["GL", "AL", "TC", "LD", "HD"],
    ["DA", "NTL", "MD", "HD"], ["TH", "CG", "HD", "YN"], ["SD", "AL", "LB", "HG", "KM", "CG"], ["TT", "PV", "BK", "KM", "QG"],
    # Tuyến cắt biên nhiều lần (O→I→O→I→O): Cầu Diễn → Cầu Giấy → Hà Đông → Ngã Tư Sở → Yên Nghĩa
    ["CL", "CG", "HD", "NTS", "YN"],
    # Tuyến vòng (loop) trung tâm
    ["HG", "KM", "NTS", "BK", "HG"],
    ["GB", "BK", "NTS", "HD", "LD", "GB"],
    ["MD", "QG", "CG", "MD"],
    ["LB", "HG", "BK", "TC", "AL", "LB"],
    # Hai tuyến nằm ngoài hoàn toàn – phải bị LOẠI theo quy tắc phạm vi
    ["YN", "HD"], ["TT", "VT"],
]


def _road_graph(osm):
    nodes = osm["nodes"]
    w = {"motorway": 1.0, "trunk": 1.0, "primary": 1.0, "secondary": 1.1, "tertiary": 1.3, "unclassified": 1.8,
         "residential": 2.5, "living_street": 4.0}
    idx, coords, rows, cols, data = {}, [], [], [], []
    for way in osm["ways"]:
        hw = way["tags"].get("highway", "")
        f = w.get(hw.replace("_link", ""), 3.0)
        ns = [n for n in way["nodes"] if n in nodes]
        for a, b in zip(ns[:-1], ns[1:]):
            for n in (a, b):
                if n not in idx:
                    idx[n] = len(coords)
                    coords.append(nodes[n])
            d = float(haversine_m(*nodes[a], *nodes[b]))
            rows += [idx[a], idx[b]]; cols += [idx[b], idx[a]]; data += [d * f, d * f]
    n = len(coords)
    return np.array(coords), csr_matrix((data, (rows, cols)), shape=(n, n))


def _corridors(osm):
    """Đường đi theo mạng đường giữa mọi cặp hub dùng tới (tất định)."""
    pairs = sorted({(a, b) for r in ROUTES for a, b in zip(r[:-1], r[1:])})
    if osm is None:
        return {p: np.array([HUB[p[0]][2:], HUB[p[1]][2:]]) for p in pairs}, "DUONG_GAP_KHUC_GIUA_HUB"
    coords, G = _road_graph(osm)
    from sklearn.neighbors import BallTree
    tree = BallTree(np.radians(coords), metric="haversine")
    hub_node = {h: int(tree.query(np.radians([[HUB[h][2], HUB[h][3]]]), k=1)[1][0, 0]) for h in HUB}
    srcs = sorted({a for a, _ in pairs})
    dist, pred = dijkstra(G, directed=False, indices=[hub_node[s] for s in srcs], return_predecessors=True)
    out = {}
    for a, b in pairs:
        i = srcs.index(a)
        path, cur = [], hub_node[b]
        while cur != -9999 and cur != hub_node[a]:
            path.append(cur)
            cur = pred[i, cur]
        path.append(hub_node[a])
        out[(a, b)] = coords[path[::-1]]
    return out, "MANG_DUONG_OSM"


def _place_stops(line_latlon: np.ndarray, spacing: float, rng, offset_m=12.0):
    x, y = PROJ.fwd(line_latlon[:, 0], line_latlon[:, 1])
    xy = np.c_[x, y]
    seg = np.hypot(*np.diff(xy, axis=0).T)
    cum = np.r_[0, np.cumsum(seg)]
    L = cum[-1]
    if L < 1:
        return []
    n = max(1, int(round(L / spacing)))
    targets = np.linspace(0, L, n + 1)
    targets[1:-1] += rng.uniform(-60, 60, size=max(0, len(targets) - 2))
    pts = []
    for t in np.clip(targets, 0, L):
        k = min(np.searchsorted(cum, t, side="right") - 1, len(seg) - 1)
        k = max(k, 0)
        frac = 0 if seg[k] == 0 else (t - cum[k]) / seg[k]
        p = xy[k] + (xy[k + 1] - xy[k]) * frac
        d = xy[k + 1] - xy[k]
        nrm = np.array([d[1], -d[0]]) / (np.hypot(*d) or 1)     # bên phải hướng chạy
        pts.append(p + nrm * offset_m)
    return pts


def build(cfg_est=None) -> dict:
    cfg_est = cfg_est or load_yaml("estimation.yaml")
    rng = np.random.default_rng(SEED)
    from filter_routes_by_scope import load_osm_roads
    from common import RAW
    osm = load_osm_roads() if (INTERIM / "osm_roads.pkl").exists() or any((RAW / "osm").glob("*.json.gz")) else None
    if osm is not None and not osm["ways"]:
        osm = None
    corr, corr_method = _corridors(osm)
    stops_xy, stop_name = [], []
    patterns = []                    # (route_idx, chieu, [stop idx])

    def get_stop(p, label):
        if stops_xy:
            arr = np.array(stops_xy)
            d = np.hypot(*(arr - p).T)
            j = int(np.argmin(d))
            if d[j] <= 60:
                return j
        stops_xy.append(p)
        stop_name.append(label)
        return len(stops_xy) - 1

    for ri, hubs in enumerate(ROUTES):
        for chieu, seq in (("CHIEU_1", hubs), ("CHIEU_2", hubs[::-1])):
            ids = []
            for a, b in zip(seq[:-1], seq[1:]):
                line = corr[(a, b)] if (a, b) in corr else corr[(b, a)][::-1]
                pts = _place_stops(line, 330, rng)
                for k, p in enumerate(pts):
                    if ids and k == 0:
                        continue                                   # điểm đầu đoạn trùng điểm cuối đoạn trước
                    label = HUB[a][1] if k == 0 else (HUB[b][1] if k == len(pts) - 1 else None)
                    j = get_stop(p, label)
                    if not ids or ids[-1] != j:
                        ids.append(j)
            patterns.append((ri, chieu, ids))
    lat, lon = PROJ.inv(*np.array(stops_xy).T)
    # ---- phạm vi
    from filter_routes_by_scope import ScopeTester, build_polygon, load_polygon
    scope_cfg = load_yaml("scope.yaml")
    poly = load_polygon()
    if poly is None:
        poly, _ = build_polygon(osm, scope_cfg["polygon"])
    tester = ScopeTester(poly, scope_cfg["selection"]["boundary_tolerance_m"], scope_cfg["selection"]["uncertain_boundary_band_m"])
    audit, keep = [], set()
    for ri, hubs in enumerate(ROUTES):
        code = f"MP{ri + 1:03d}"
        res = [tester.classify_pattern(lat[ids], lon[ids]) for r, _, ids in patterns if r == ri]
        q = [x for x in res if x["qualifies"]]
        inc = bool(q)
        if inc:
            keep.add(ri)
        audit.append({"SO_HIEU_TUYEN": code, "MA_TUYEN_GOC": code, "TRANG_THAI": "GIU_LAI" if inc else "LOAI_BO", "SO_MAU_DUNG": len(res),
                      "MAU_DAT": ";".join(f"{code}_{i + 1}" for i, x in enumerate(res) if x["qualifies"]),
                      "BANG_CHUNG": "DIEM_DUNG_TRONG_HOAC_TREN_BIEN" if any(x["n_inside"] + x["n_boundary"] for x in q) else ("HINH_HOC_XAP_XI_CAT_DA_GIAC" if q else "KHONG_GIAO"),
                      "DO_TIN_CAY": "CAO", "SO_DIEM_TRONG": sum(x["n_inside"] for x in res), "SO_DIEM_TREN_BIEN": sum(x["n_boundary"] for x in res),
                      "SO_DIEM_NGOAI": sum(x["n_outside"] for x in res), "CHUOI_IO": " | ".join(x["io_sequence"] for x in res),
                      "SO_LAN_DOI_IO_TOI_DA": max(x["n_boundary_transitions"] for x in res),
                      "CAT_BIEN": any(x["n_boundary_transitions"] > 0 for x in res), "KHOANG_CACH_BIEN_MIN_M": round(min(x["min_signed_dist_m"] for x in res), 1),
                      "HINH_HOC_DUNG": f"MO_PHONG_{corr_method}", "LY_DO": ("Đạt quy tắc phạm vi – giữ toàn tuyến" if inc else "Nằm ngoài hoàn toàn – loại (tuyến kiểm thử quy tắc)")})
    audit = pd.DataFrame(audit)
    # ---- bảng lõi
    kept_routes = [ri for ri in range(len(ROUTES)) if ri in keep]
    ma_tuyen = {ri: i + 1 for i, ri in enumerate(kept_routes)}
    kept_pats = [(ri, c, ids) for ri, c, ids in patterns if ri in keep]
    order = []
    for _, _, ids in kept_pats:
        for s in ids:
            if s not in order:
                order.append(s)
    ma_dd = {s: i + 1 for i, s in enumerate(order)}
    flags, _ = tester.point_flags(lat[order], lon[order])
    nguon = pd.DataFrame([
        {"MA_NGUON": 1, "TEN_NGUON": "Bộ sinh mạng mô phỏng (scripts/generate_synthetic_data.py, seed 20241)", "NGAY_CAP_NHAT": cfg_est["ngay_phien_ban_uoc_luong"],
         "GIA_DINH": "Toàn bộ tuyến, điểm dừng, lịch, thời gian là MÔ PHỎNG. Không phải dữ liệu thật."},
        {"MA_NGUON": 2, "TEN_NGUON": "OpenStreetMap – mạng đường (chỉ dùng tạo hành lang/khoảng cách)", "NGAY_CAP_NHAT": "2026-05-18T14:45:00",
         "GIA_DINH": "ODbL 1.0 © OpenStreetMap contributors"},
        {"MA_NGUON": 3, "TEN_NGUON": "Biểu giá vé QĐ 18/2014 & QĐ 5290/2024 (áp cho tuyến mô phỏng theo cự ly)", "NGAY_CAP_NHAT": "2014-01-01T00:00:00",
         "GIA_DINH": "Bậc giá công khai, cự ly tuyến là mô phỏng."}])
    tuyen = pd.DataFrame([{"MA_TUYEN": ma_tuyen[ri], "SO_HIEU_TUYEN": f"MP{ri + 1:03d}",
                           "TEN_TUYEN": f"Tuyến mô phỏng MP{ri + 1:03d}: {HUB[ROUTES[ri][0]][1]} ↔ {HUB[ROUTES[ri][-1]][1] if ROUTES[ri][-1] != ROUTES[ri][0] else HUB[ROUTES[ri][len(ROUTES[ri]) // 2]][1] + ' (vòng)'}",
                           "DON_VI_VAN_HANH": "MÔ PHỎNG", "KHONG_GIAN_MA": "MO_PHONG", "MA_NGUON": 1} for ri in kept_routes])
    diem = pd.DataFrame({"MA_DIEM_DUNG": [ma_dd[s] for s in order],
                         "TEN_DIEM_DUNG": [f"{stop_name[s]} (MP-S{ma_dd[s]:04d})" if stop_name[s] else f"Điểm mô phỏng MP-S{ma_dd[s]:04d}" for s in order],
                         "VI_DO": lat[order], "KINH_DO": lon[order], "MA_NGUON": 1})
    huong, ddth = [], []
    import hashlib
    for i, (ri, c, ids) in enumerate(kept_pats, start=1):
        huong.append({"MA_HUONG": i, "MA_TUYEN": ma_tuyen[ri], "CHIEU_DI": c, "MA_HUONG_GOC": f"MP{ri + 1:03d}_{c[-1]}",
                      "MO_TA": f"{c}: {' → '.join(HUB[h][1] for h in (ROUTES[ri] if c == 'CHIEU_1' else ROUTES[ri][::-1]))}",
                      "LA_VONG": int(ROUTES[ri][0] == ROUTES[ri][-1]), "SO_DIEM_DUNG": len(ids),
                      "CHU_KY_MAU": hashlib.sha1("|".join(map(str, ids)).encode()).hexdigest()[:16], "MA_NGUON": 1})
        ddth += [{"MA_HUONG": i, "THU_TU": k, "MA_DIEM_DUNG": ma_dd[s]} for k, s in enumerate(ids, start=1)]
    huong, ddth = pd.DataFrame(huong), pd.DataFrame(ddth)
    kg = pd.DataFrame([{"MA_KHUNG_GIO": k["ma"], "TEN_KHUNG_GIO": k["ten"].split(" (")[0] + " (mô phỏng)", "GIAY_BAT_DAU": hms_to_seconds(k["bat_dau"]),
                        "GIAY_KET_THUC": hms_to_seconds(k["ket_thuc"]), "NGUON_KHUNG": MO_PHONG} for k in cfg_est["khung_gio"]])
    lich_dv = pd.DataFrame([{"MA_DICH_VU": "MP_HANG_NGAY", "THU_2": 1, "THU_3": 1, "THU_4": 1, "THU_5": 1, "THU_6": 1, "THU_7": 1, "CHU_NHAT": 1,
                             "NGAY_BAT_DAU": "2026-01-01", "NGAY_KET_THUC": "2026-12-31", "LA_LICH_SU": 0, "MA_NGUON": 1,
                             "GHI_CHU": "Lịch MÔ PHỎNG cho demo; không phải lịch thật."}])
    speed = cfg_est["thoi_gian_chang"]["van_toc_trung_binh_kmh"]
    hs = cfg_est["thoi_gian_chang"]["he_so_duong_vong"]
    lich, chang, chuyen, gio = [], [], [], []
    base_hw = {i: float(rng.choice([8, 10, 12, 15, 20])) for i in range(len(ROUTES))}
    hw_factor = {"SOM": 1.5, "SANG": 0.8, "TRUA": 1.0, "CHIEU": 0.8, "TOI": 1.5}
    mc = 0
    for h in huong.itertuples():
        ri = kept_routes[h.MA_TUYEN - 1]
        seq = ddth[ddth.MA_HUONG == h.MA_HUONG].MA_DIEM_DUNG.values
        la, lo = diem.set_index("MA_DIEM_DUNG").loc[seq, ["VI_DO", "KINH_DO"]].values.T
        dkm = haversine_m(la[:-1], lo[:-1], la[1:], lo[1:]) * hs / 1000
        for w in kg.itertuples():
            hw = base_hw[ri] * hw_factor[w.MA_KHUNG_GIO]
            n = int((w.GIAY_KET_THUC - 1 - w.GIAY_BAT_DAU) // (hw * 60)) + 1
            lich.append({"MA_HUONG": h.MA_HUONG, "NGAY_HOAT_DONG": "MP_HANG_NGAY", "KHUNG_GIO": w.MA_KHUNG_GIO, "GIAY_BAT_DAU": int(w.GIAY_BAT_DAU),
                         "GIAY_KET_THUC": int(w.GIAY_BAT_DAU + (n - 1) * hw * 60), "GIAN_CACH_PHUT": hw, "SO_CHUYEN": n, "TRANG_THAI": MO_PHONG,
                         "PHUONG_PHAP": "Giãn cách mô phỏng theo hệ số khung giờ", "MA_NGUON": 1})
            tseg = np.maximum(0.25, 60 * dkm / speed[w.MA_KHUNG_GIO])
            for k, t in enumerate(tseg, start=1):
                chang.append({"MA_HUONG": h.MA_HUONG, "THU_TU_DAU": k, "THU_TU_CUOI": k + 1, "KHUNG_GIO": w.MA_KHUNG_GIO, "THOI_GIAN_PHUT": round(float(t), 3),
                              "CHIEU_DAI_KM": round(float(dkm[k - 1]), 4), "KC_HAVERSINE_M": round(float(dkm[k - 1] * 1000 / hs), 1), "THOI_GIAN_NGUON_PHUT": None,
                              "SO_QUAN_SAT": 0, "TRANG_THAI": MO_PHONG, "PHUONG_PHAP": f"60×ChieuDaiChang/VanTocTrungBinh({speed[w.MA_KHUNG_GIO]} km/h)",
                              "CANH_BAO": None, "MA_NGUON": 1})
            for j in range(n):
                mc += 1
                dep = int(w.GIAY_BAT_DAU + j * hw * 60)
                chuyen.append({"MA_CHUYEN": mc, "MA_HUONG": h.MA_HUONG, "KHONG_GIAN_MA": "MO_PHONG", "MA_CHUYEN_GOC": f"MP:{h.MA_HUONG_GOC}:{dep}",
                               "MA_DICH_VU": "MP_HANG_NGAY", "MA_NGUON": 1, "GIAY_KHOI_HANH": dep})
                t = float(dep)
                for k in range(len(seq)):
                    if k:
                        t += tseg[k - 1] * 60
                    gio.append((mc, k + 1, int(round(t)), int(round(t)), k + 1))
    lich = pd.DataFrame(lich)
    lich.insert(0, "MA_LICH", np.arange(1, len(lich) + 1))
    lich["GIO_BAT_DAU"] = lich.GIAY_BAT_DAU.map(seconds_to_hms)
    lich["GIO_KET_THUC"] = lich.GIAY_KET_THUC.map(seconds_to_hms)
    chang = pd.DataFrame(chang)
    chang.insert(0, "MA_CHANG", np.arange(1, len(chang) + 1))
    gio = pd.DataFrame(gio, columns=["MA_CHUYEN", "THU_TU", "GIAY_DEN", "GIAY_DI", "THU_TU_GOC"])
    # ---- giá vé (bậc giá công khai, cự ly mô phỏng)
    from estimate_missing_data import build_fares
    tmp = {"DIEM_DUNG": diem, "DIEM_DUNG_THEO_HUONG": ddth, "HUONG_TUYEN": huong, "TUYEN_DUONG": tuyen}
    gia, gia_ct, gia_mang = build_fares(tmp, cfg_est)
    gia_ct["TRANG_THAI"] = MO_PHONG
    gia_ct["MA_NGUON"] = 3
    gia_mang["TRANG_THAI"] = MO_PHONG
    gia_mang["MA_NGUON"] = 3
    # ---- đi bộ
    from generate_walking_links import generate
    pats_of = ddth.groupby("MA_DIEM_DUNG").MA_HUONG.apply(frozenset).to_dict()
    if osm is not None:
        walk, wstats = generate(diem, pats_of, osm, cfg_est)
    else:
        walk, wstats = generate(diem, pats_of, {"nodes": {}, "ways": []}, cfg_est)
    walk["TRANG_THAI"] = MO_PHONG
    walk["MA_NGUON"] = np.where(walk.PHUONG_PHAP == "MANG_DUONG_OSM", 2, 1)
    dct = pd.DataFrame({"MA_DIEM_DUNG": diem.MA_DIEM_DUNG, "KHONG_GIAN_MA": "MO_PHONG", "MA_GOC": [f"MP-S{m:04d}" for m in diem.MA_DIEM_DUNG],
                        "TEN_GOC": None, "VI_TRI_PHAM_VI": [{"I": "TRONG", "B": "TREN_BIEN", "O": "NGOAI"}[f] for f in flags],
                        "TEN_DUONG_GAN_NHAT": None, "KHOANG_CACH_DEN_DUONG_M": None, "TRANG_THAI_TEN": MO_PHONG, "TRANG_THAI_TOA_DO": MO_PHONG})
    pv = audit.copy()
    code_to_ma = {f"MP{ri + 1:03d}": ma_tuyen[ri] for ri in kept_routes}
    pv.insert(0, "MA_TUYEN", pv.SO_HIEU_TUYEN.map(code_to_ma).astype("Int64"))
    bdm = pd.concat([pd.DataFrame({"BANG": "TUYEN_DUONG", "MA_MOI": tuyen.MA_TUYEN, "KHONG_GIAN_MA": "MO_PHONG", "MA_GOC": tuyen.SO_HIEU_TUYEN, "GHI_CHU": "mô phỏng"}),
                     pd.DataFrame({"BANG": "DIEM_DUNG", "MA_MOI": dct.MA_DIEM_DUNG, "KHONG_GIAN_MA": "MO_PHONG", "MA_GOC": dct.MA_GOC, "GHI_CHU": "mô phỏng"})])
    ds = {"NGUON_DU_LIEU": nguon, "TUYEN_DUONG": tuyen, "DIEM_DUNG": diem, "HUONG_TUYEN": huong, "DIEM_DUNG_THEO_HUONG": ddth,
          "LICH_HOAT_DONG": lich, "THOI_GIAN_CHANG": chang, "BANG_GIA_VE": gia, "KET_NOI_DI_BO": walk, "KHUNG_GIO": kg,
          "LICH_DICH_VU": lich_dv, "NGOAI_LE_LICH": pd.DataFrame(columns=["MA_DICH_VU", "NGAY", "LOAI_NGOAI_LE", "MA_NGUON"]),
          "CHUYEN_XE": pd.DataFrame(chuyen), "GIO_DUNG_CHUYEN": gio, "DIEM_DUNG_CHI_TIET": dct, "GIA_VE_CHI_TIET": gia_ct,
          "GIA_VE_TOAN_MANG": gia_mang, "PHAM_VI_TUYEN": pv, "BAN_DO_MA": bdm, "_walk_stats": wstats,
          "_info": {"CHE_DO_DU_LIEU": "MO_PHONG", "MO_TA_CHE_DO": f"Mạng mô phỏng tất định (seed {SEED}); hành lang {corr_method}",
                    "NIEN_DAI_DU_LIEU": "Không áp dụng (mô phỏng)", "LA_CSDL_DEMO_MAC_DINH": "0", "KHONG_GIAN_MA": "MO_PHONG",
                    "GIAY_PHEP": "Mã nguồn của nhóm; hành lang dẫn xuất OSM (ODbL 1.0)",
                    "CANH_BAO": "DỮ LIỆU MÔ PHỎNG – KHÔNG phải tuyến xe buýt thật.", "DA_GIAC_PHAM_VI": "data/geojson/ranh_gioi_vanh_dai_3.geojson"}}
    with open(INTERIM / "dataset_synthetic.pkl", "wb") as f:
        pickle.dump(ds, f)
    log.info("Mô phỏng: %d tuyến giữ (%d loại), %d hướng, %d điểm dừng, %d chặng/khung, %d đi bộ",
             len(tuyen), (audit.TRANG_THAI == "LOAI_BO").sum(), len(huong), len(diem), len(chang), len(walk))
    return ds


if __name__ == "__main__":
    import generate_synthetic_data
    generate_synthetic_data.build()
