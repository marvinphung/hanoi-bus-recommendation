"""Kiểm toán liên thông mạng (CHỈ kiểm định chất lượng dữ liệu – KHÔNG phải bộ tìm đường của ứng dụng).

- Đồ thị tĩnh: nút = điểm dừng; cạnh = chặng liên tiếp theo thứ tự (có hướng) + liên kết đi bộ (có hướng).
- Báo cáo thành phần liên thông yếu/mạnh, điểm cô lập, khả năng chuyển tuyến (điểm dùng chung, liên kết đi bộ),
  khả năng đến được (tĩnh, không xét thời gian) giữa các khu vực đại diện.
- Sinh kịch bản demo data/demo/test_scenarios.json. Khả thi theo thời gian: NOT_TESTED.
LƯU Ý: liên thông đồ thị ≠ hành trình khả thi theo giờ chạy.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from common import DB_REAL, DB_SYNTHETIC, DEMO, REPORTS, SYNTHETIC, connect, get_logger, haversine_m, load_yaml, now_iso, write_json

log = get_logger("network")

# Tọa độ XẤP XỈ theo hiểu biết chung (chưa đối chiếu nguồn chính thức) – accuracy ghi trong kịch bản.
PLACES = {
    "DHBK": ("Đại học Bách khoa Hà Nội", 21.0050, 105.8436),
    "BX_MY_DINH": ("Bến xe Mỹ Đình", 21.0282, 105.7780),
    "BX_GIAP_BAT": ("Bến xe Giáp Bát", 20.9806, 105.8413),
    "HO_GUOM": ("Hồ Gươm", 21.0287, 105.8524),
    "BX_GIA_LAM": ("Bến xe Gia Lâm", 21.0484, 105.8783),
    "CAU_GIAY": ("Cầu Giấy (công viên Cầu Giấy)", 21.0310, 105.7960),
    "HA_DONG": ("Hà Đông (trung tâm)", 20.9714, 105.7788),
    "BX_YEN_NGHIA": ("Bến xe Yên Nghĩa", 20.9502, 105.7469),
    "DONG_DA": ("Đống Đa (Ô Chợ Dừa)", 21.0181, 105.8292),
    "LONG_BIEN": ("Long Biên (Aeon Mall Long Biên)", 21.0270, 105.8990),
    "THANH_XUAN": ("Thanh Xuân (Ngã Tư Sở)", 21.0030, 105.8200),
    "TAY_HO": ("Tây Hồ (đường Lạc Long Quân – Âu Cơ)", 21.0650, 105.8200),
    "BX_NUOC_NGAM": ("Bến xe Nước Ngầm", 20.9645, 105.8425),
    "DHQG": ("Đại học Quốc gia Hà Nội (Xuân Thủy)", 21.0380, 105.7826),
    "DONG_ANH": ("Đông Anh (thị trấn)", 21.1370, 105.8480),
    "TIMES_CITY": ("Times City", 20.9950, 105.8680),
    "HO_TAY_THANH_NIEN": ("Hồ Tây – đường Thanh Niên", 21.0465, 105.8375),
}
SCENARIOS = [
    ("KB01", "DHBK", "BX_MY_DINH", "08:00:00", ["TRUC_TIEP_HOAC_CHUYEN_TUYEN", "NHIEU_GIO_KHOI_HANH"], ["07:00:00", "08:00:00", "12:00:00", "17:30:00"]),
    ("KB02", "DHBK", "BX_GIAP_BAT", "07:30:00", ["TRUC_TIEP"], None),
    ("KB03", "DHBK", "HO_GUOM", "09:00:00", ["PHUONG_AN_THAY_THE"], None),
    ("KB04", "BX_MY_DINH", "BX_GIA_LAM", "10:00:00", ["CHUYEN_TUYEN"], None),
    ("KB05", "CAU_GIAY", "HA_DONG", "17:00:00", ["CAT_BIEN_VANH_DAI_3"], None),
    ("KB06", "HO_GUOM", "BX_YEN_NGHIA", "14:00:00", ["CAT_BIEN_VANH_DAI_3", "DIEM_DEN_NGOAI_VANH_DAI_3"], None),
    ("KB07", "DONG_DA", "LONG_BIEN", "08:30:00", ["CHUYEN_TUYEN", "QUA_SONG_HONG"], None),
    ("KB08", "THANH_XUAN", "TAY_HO", "11:00:00", ["PHUONG_AN_THAY_THE"], None),
    ("KB09", "BX_NUOC_NGAM", "CAU_GIAY", "06:45:00", ["CHUYEN_TUYEN"], None),
    ("KB10", "DHQG", "DHBK", "16:30:00", ["TRUC_TIEP_HOAC_CHUYEN_TUYEN"], None),
    ("KB11", "DHBK", "BX_MY_DINH", "23:30:00", ["NGOAI_GIO_PHUC_VU"], None),
    ("KB12", "DONG_ANH", "HO_GUOM", "07:00:00", ["CAT_BIEN_VANH_DAI_3", "DIEM_DI_NGOAI_VANH_DAI_3"], None),
    ("KB14", "THANH_XUAN", "HO_TAY_THANH_NIEN", "11:00:00", ["THAY_THE_KB08"], None),
]


def build_graph(con):
    seq = pd.read_sql_query("SELECT MA_HUONG, THU_TU, MA_DIEM_DUNG FROM DIEM_DUNG_THEO_HUONG ORDER BY MA_HUONG, THU_TU", con)
    nxt = seq.groupby("MA_HUONG").MA_DIEM_DUNG.shift(-1)
    ride = seq.assign(b=nxt).dropna()
    walk = pd.read_sql_query("SELECT MA_DIEM_DAU, MA_DIEM_CUOI FROM KET_NOI_DI_BO", con)
    G = nx.DiGraph()
    G.add_nodes_from(pd.read_sql_query("SELECT MA_DIEM_DUNG FROM DIEM_DUNG", con).MA_DIEM_DUNG.tolist())
    G.add_edges_from(zip(ride.MA_DIEM_DUNG.astype(int), ride.b.astype(int)), kind="ride")
    G.add_edges_from(zip(walk.MA_DIEM_DAU, walk.MA_DIEM_CUOI), kind="walk")
    return G, seq, walk


def run(db: Path, mode: str) -> dict:
    cfg = load_yaml("estimation.yaml")
    con = connect(db)
    G, seq, walk = build_graph(con)
    stops = pd.read_sql_query("SELECT d.MA_DIEM_DUNG, d.TEN_DIEM_DUNG, d.VI_DO, d.KINH_DO, c.VI_TRI_PHAM_VI FROM DIEM_DUNG d JOIN DIEM_DUNG_CHI_TIET c USING (MA_DIEM_DUNG)", con)
    huong = pd.read_sql_query("SELECT h.MA_HUONG, t.SO_HIEU_TUYEN FROM HUONG_TUYEN h JOIN TUYEN_DUONG t USING (MA_TUYEN)", con)
    wcc = sorted((len(c) for c in nx.weakly_connected_components(G)), reverse=True)
    scc = sorted((len(c) for c in nx.strongly_connected_components(G)), reverse=True)
    isolated = [n for n in G if G.degree(n) == 0]
    per_stop = seq.groupby("MA_DIEM_DUNG").MA_HUONG.nunique()
    walk_out = walk.groupby("MA_DIEM_DAU").size()
    # Liên thông cấp tuyến: hai hướng "nối" nếu dùng chung điểm dừng hoặc có liên kết đi bộ giữa điểm của chúng
    stop_pats = seq.groupby("MA_DIEM_DUNG").MA_HUONG.apply(set)
    H = nx.Graph()
    H.add_nodes_from(huong.MA_HUONG)
    for pats in stop_pats:
        pats = sorted(pats)
        for a, b in zip(pats[:-1], pats[1:]):
            H.add_edge(a, b)
    for a, b in zip(walk.MA_DIEM_DAU, walk.MA_DIEM_CUOI):
        for pa in stop_pats.get(a, ()):
            for pb in stop_pats.get(b, ()):
                if pa != pb:
                    H.add_edge(pa, pb)
    pcc = sorted((len(c) for c in nx.connected_components(H)), reverse=True)
    largest_scc = max(nx.strongly_connected_components(G), key=len)
    stats = {
        "so_nut": G.number_of_nodes(), "so_canh": G.number_of_edges(),
        "so_canh_chay_xe": sum(1 for *_, d in G.edges(data=True) if d["kind"] == "ride"),
        "so_canh_di_bo": len(walk),
        "tplt_yeu": {"so_thanh_phan": len(wcc), "lon_nhat": wcc[0], "kich_thuoc_top5": wcc[:5]},
        "tplt_manh": {"so_thanh_phan": len(scc), "lon_nhat": scc[0], "ty_le_lon_nhat": round(scc[0] / G.number_of_nodes(), 4), "kich_thuoc_top5": scc[:5]},
        "diem_co_lap": len(isolated),
        "diem_dung_chung_nhieu_huong": int((per_stop > 1).sum()),
        "diem_co_lien_ket_di_bo": int(walk_out.size), "ty_le_diem_co_di_bo": round(walk_out.size / G.number_of_nodes(), 4),
        "lien_thong_cap_huong": {"so_thanh_phan": len(pcc), "lon_nhat": pcc[0], "tong_huong": H.number_of_nodes()},
        "huong_bi_tach": int(H.number_of_nodes() - pcc[0]),
    }
    # khả năng đến được giữa các khu vực đại diện
    r = cfg["demo"]["ban_kinh_diem_dung_gan_met"]

    def near(code):
        _, la, lo = PLACES[code]
        d = haversine_m(stops.VI_DO.values, stops.KINH_DO.values, la, lo)
        idx = np.argsort(d)
        return stops.iloc[idx][d[idx] <= r].assign(d=d[idx][d[idx] <= r])

    reach_cache = {}

    def reachable(srcs, dsts):
        hit = False
        for s in srcs:
            if s not in reach_cache:
                reach_cache[s] = nx.descendants(G, s) | {s}
            if reach_cache[s] & dsts:
                hit = True
                break
        return hit

    pos_in_pat = seq.groupby(["MA_HUONG", "MA_DIEM_DUNG"]).THU_TU.min()
    scenarios = []
    for sid, o, d, tm, tags, multi in SCENARIOS:
        no, nd = near(o), near(d)
        so, sd = set(no.MA_DIEM_DUNG), set(nd.MA_DIEM_DUNG)
        status = "NO_NEARBY_STOP" if not so or not sd else ("REACHABLE_STATIC" if reachable(so, sd) else "NOT_REACHABLE_STATIC")
        # Hướng tuyến đi qua (điểm gần O) trước (điểm gần D) – kiểm tra tĩnh, KHÔNG phải tìm đường
        direct = []
        if so and sd:
            for mh, g in seq[seq.MA_DIEM_DUNG.isin(so | sd)].groupby("MA_HUONG"):
                po = g[g.MA_DIEM_DUNG.isin(so)].THU_TU
                pd_ = g[g.MA_DIEM_DUNG.isin(sd)].THU_TU
                if len(po) and len(pd_) and po.min() < pd_.max():
                    direct.append(huong.set_index("MA_HUONG").loc[mh, "SO_HIEU_TUYEN"] + f"#H{mh}")
        sc = {"ma_kich_ban": sid, "loai": tags,
              "diem_di": {"ma": o, "ten": PLACES[o][0], "vi_do": PLACES[o][1], "kinh_do": PLACES[o][2]},
              "diem_den": {"ma": d, "ten": PLACES[d][0], "vi_do": PLACES[d][1], "kinh_do": PLACES[d][2]},
              "do_chinh_xac_toa_do": "XAP_XI (hiểu biết chung, sai số ước ~100–300 m; chưa đối chiếu nguồn chính thức)",
              "ngay_dich_vu_du_kien": cfg["demo"]["ngay_dich_vu_mau"] if mode == "real" else "2026-06-15",
              "gio_khoi_hanh_du_kien": tm, "cac_gio_khoi_hanh_thu": multi or [tm],
              "ban_kinh_tim_diem_dung_m": r,
              "diem_dung_gan_diem_di": [{"MA_DIEM_DUNG": int(x.MA_DIEM_DUNG), "TEN": x.TEN_DIEM_DUNG, "KHOANG_CACH_M": round(float(x.d), 1)} for x in no.head(6).itertuples()],
              "diem_dung_gan_diem_den": [{"MA_DIEM_DUNG": int(x.MA_DIEM_DUNG), "TEN": x.TEN_DIEM_DUNG, "KHOANG_CACH_M": round(float(x.d), 1)} for x in nd.head(6).itertuples()],
              "so_diem_dung_gan": {"di": len(no), "den": len(nd)},
              "qa_lien_thong_tinh": status,
              "huong_tuyen_qua_ca_hai_dau_tinh": sorted(direct)[:15],
              "kha_thi_theo_thoi_gian": "NOT_TESTED",
              "ghi_chu": "Không tính trước hành trình hay điểm TOPSIS. Liên thông tĩnh ≠ khả thi theo giờ."}
        if "NGOAI_GIO_PHUC_VU" in tags:
            sc["ghi_chu"] += " Giờ 23:30 nằm ngoài mọi KHUNG_GIO (05:00–21:00) → ứng dụng cần trả 'không có chuyến'."
        scenarios.append(sc)
    con.close()
    out = {"mode": mode, "db": db.name, "thoi_diem": now_iso(), "thong_ke": stats,
           "kich_ban": [{k: s[k] for k in ("ma_kich_ban", "qa_lien_thong_tinh", "so_diem_dung_gan")} | {"so_huong_truc_tiep_tinh": len(s["huong_tuyen_qua_ca_hai_dau_tinh"])} for s in scenarios],
           "luu_y": "Kiểm toán đồ thị tĩnh cho QA dữ liệu; không phải bộ tìm đường; không xét giờ chạy."}
    write_json(REPORTS / f"network_{mode}.json", out)
    target = DEMO / "test_scenarios.json" if mode == "real" else SYNTHETIC / "demo" / "test_scenarios.json"
    write_json(target, {"bo_du_lieu": mode, "csdl": f"database/{db.name}", "tao_luc": now_iso(), "kich_ban": scenarios})
    log.info("[%s] SCC lớn nhất %d/%d; kịch bản: %s", mode, scc[0], G.number_of_nodes(), [s["qa_lien_thong_tinh"] for s in scenarios])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["real", "synthetic"], default="real")
    a = ap.parse_args()
    run(DB_REAL if a.mode == "real" else DB_SYNTHETIC, a.mode)
