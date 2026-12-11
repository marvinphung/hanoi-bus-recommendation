"""Sinh liên kết đi bộ có hướng giữa các điểm dừng được giữ (cả trong và ngoài Vành đai 3).

1. Ứng viên: BallTree (haversine) – mọi cặp trong bán kính thẳng ≤ KhoangCachDiBoToiDa (không so sánh mọi cặp).
2. Khoảng cách đi bộ ưu tiên = dGan(A) + dMang(nútA, nútB) + dGan(B), với dMang là Dijkstra có giới hạn trên mạng
   đường OSM vô hướng, loại motorway/motorway_link và đường cấm người đi bộ (foot=no, access=no). Sông, đường cao tốc,
   đường sắt chỉ vượt được nơi mạng đường có cầu/nút giao, nên cặp "gần nhưng cách sông/cao tốc" sẽ bị loại.
3. Cặp gần như trùng vị trí (< cung_vi_tri_met): Haversine × hệ số. Điểm dừng không gắn được vào mạng đường:
   Haversine × hệ số nếu ≤ ban_kinh_gan_nut_toi_da_met, gắn cờ CHUA_KIEM_TRA_RAO_CAN.
4. ThoiGianDiBo = KhoangCachDiBo / VanTocDiBo (giây). DA_KIEM_CHUNG = 0 cho mọi liên kết (chưa khảo sát thực địa).
"""
from __future__ import annotations

import heapq
import pickle
from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from common import INTERIM, UOC_LUONG, get_logger, haversine_m, load_yaml

log = get_logger("walk")
R = 6_371_008.8


def build_ped_graph(osm: dict, bbox, banned: set):
    nodes = osm["nodes"]
    lat0, lat1, lon0, lon1 = bbox
    idx, coords = {}, []
    adj = defaultdict(list)
    n_edges = 0
    for w in osm["ways"]:
        t = w["tags"]
        if t.get("highway") in banned or t.get("foot") == "no" or t.get("access") in ("no", "private"):
            continue
        ns = [i for i in w["nodes"] if i in nodes]
        for a, b in zip(ns[:-1], ns[1:]):
            pa, pb = nodes[a], nodes[b]
            if not (lat0 <= pa[0] <= lat1 and lon0 <= pa[1] <= lon1):
                continue
            for n in (a, b):
                if n not in idx:
                    idx[n] = len(coords)
                    coords.append(nodes[n])
            d = float(haversine_m(pa[0], pa[1], pb[0], pb[1]))
            ia, ib = idx[a], idx[b]
            adj[ia].append((ib, d))
            adj[ib].append((ia, d))
            n_edges += 1
    return np.array(coords), adj, n_edges


def bounded_dijkstra(adj, src: int, limit: float) -> dict:
    dist = {src: 0.0}
    pq = [(0.0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, np.inf):
            continue
        for v, w in adj.get(u, ()):
            nd = d + w
            if nd <= limit and nd < dist.get(v, np.inf):
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dist


def generate(stops: pd.DataFrame, stop_patterns: dict, osm: dict, cfg: dict) -> tuple[pd.DataFrame, dict]:
    c = cfg["di_bo"]
    dmax, v = c["khoang_cach_toi_da_met"], c["van_toc_di_bo_m_s"]
    lat, lon = stops.VI_DO.values, stops.KINH_DO.values
    pad = 0.02
    coords, adj, n_edges = build_ped_graph(osm, (lat.min() - pad, lat.max() + pad, lon.min() - pad, lon.max() + pad),
                                           set(c["loai_duong_cam_di_bo"]))
    fallback_r = c["ban_kinh_gan_nut_toi_da_met"]
    if len(coords):
        gtree = BallTree(np.radians(coords), metric="haversine")
        sd, si = gtree.query(np.radians(np.c_[lat, lon]), k=1)
        snap_d, snap_n = sd[:, 0] * R, si[:, 0]
    else:                                   # không có mạng đường (offline, thiếu OSM): chỉ Haversine × hệ số, gắn cờ
        snap_d, snap_n = np.full(len(lat), np.inf), np.zeros(len(lat), dtype=int)
        fallback_r = dmax
    snapped = snap_d <= c["ban_kinh_gan_nut_toi_da_met"]
    stree = BallTree(np.radians(np.c_[lat, lon]), metric="haversine")
    nbrs, ndist = stree.query_radius(np.radians(np.c_[lat, lon]), r=dmax / R, return_distance=True, sort_results=True)
    ids = stops.MA_DIEM_DUNG.values
    rows = []
    stats = defaultdict(int)
    cache = {}
    for i in range(len(stops)):
        cand = [(j, dj * R) for j, dj in zip(nbrs[i], ndist[i]) if j != i]
        if c.get("bo_qua_cung_huong", True):
            cand = [(j, dj) for j, dj in cand if stop_patterns[ids[i]] != stop_patterns[ids[j]]]
        if not cand:
            continue
        stats["ung_vien"] += len(cand)
        dist = None
        if snapped[i]:
            key = snap_n[i]
            if key not in cache:
                cache[key] = bounded_dijkstra(adj, key, dmax)
            dist = cache[key]
        for j, straight in cand:
            if straight < c["cung_vi_tri_met"]:
                d, m, note = straight * c["he_so_hieu_chinh_haversine"], "CUNG_VI_TRI_HAVERSINE_X_HE_SO", None
            elif snapped[i] and snapped[j]:
                dn = dist.get(snap_n[j])
                if dn is None:
                    stats["loai_khong_noi_mang_trong_gioi_han"] += 1
                    continue
                d, m, note = snap_d[i] + dn + snap_d[j], "MANG_DUONG_OSM", None
            elif straight <= fallback_r and straight * c["he_so_hieu_chinh_haversine"] <= dmax:
                d, m, note = straight * c["he_so_hieu_chinh_haversine"], "HAVERSINE_X_HE_SO", "CHUA_KIEM_TRA_RAO_CAN"
            else:
                stats["loai_khong_gan_duoc_mang_duong"] += 1
                continue
            d = max(d, straight)                      # quãng đi bộ không thể ngắn hơn đường chim bay
            if d > dmax:
                stats["loai_vuot_nguong_theo_mang"] += 1
                continue
            stats["tao_" + m] += 1
            rows.append((ids[i], ids[j], round(d, 1), round(d / v, 1), 0, m, round(straight, 1), note))
    walk = pd.DataFrame(rows, columns=["MA_DIEM_DAU", "MA_DIEM_CUOI", "KHOANG_CACH_MET", "THOI_GIAN_GIAY", "DA_KIEM_CHUNG",
                                       "PHUONG_PHAP", "KHOANG_CACH_THANG_MET", "CANH_BAO"])
    walk = walk.sort_values(["MA_DIEM_DAU", "MA_DIEM_CUOI"]).reset_index(drop=True)
    walk.insert(0, "MA_KET_NOI", np.arange(1, len(walk) + 1))
    walk["TRANG_THAI"] = UOC_LUONG
    walk["MA_NGUON"] = np.where(walk.PHUONG_PHAP == "MANG_DUONG_OSM", 3, 6)
    stats.update(n_graph_nodes=len(coords), n_graph_edges=n_edges, n_stops=len(stops), n_stops_unsnapped=int((~snapped).sum()),
                 snap_median_m=float(np.median(snap_d)) if len(coords) else None, n_links=len(walk))
    return walk, dict(stats)


def run():
    cfg = load_yaml("estimation.yaml")
    with open(INTERIM / "dataset_real.pkl", "rb") as f:
        ds = pickle.load(f)
    with open(INTERIM / "osm_roads.pkl", "rb") as f:
        osm = pickle.load(f)
    pats = ds["DIEM_DUNG_THEO_HUONG"].groupby("MA_DIEM_DUNG").MA_HUONG.apply(frozenset).to_dict()
    walk, stats = generate(ds["DIEM_DUNG"], pats, osm, cfg)
    ds["KET_NOI_DI_BO"] = walk
    ds["_walk_stats"] = stats
    with open(INTERIM / "dataset_real.pkl", "wb") as f:
        pickle.dump(ds, f)
    log.info("Liên kết đi bộ: %s", stats)
    return walk, stats


if __name__ == "__main__":
    run()
