"""Chuẩn hóa dữ liệu GTFS đã nhập + kết quả phạm vi thành các bảng lõi (chế độ thực/lai).

Chỉ giữ các tuyến cha đạt điều kiện phạm vi; với tuyến được giữ, giữ TOÀN BỘ mẫu dừng, điểm dừng
(kể cả ngoài Vành đai 3) và chuyến hợp lệ. Mã số nguyên mới được cấp tất định; ID gốc được lưu trong
BAN_DO_MA kèm không gian tên.
"""
from __future__ import annotations

import hashlib
import pickle
import re

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from common import (INTERIM, TU_NGUON_CONG_KHAI, UOC_LUONG, get_logger, haversine_m, hms_to_seconds, load_yaml,
                    now_iso, read_json)

log = get_logger("process")
R_EARTH = 6_371_008.8


def route_sort_key(code: str):
    m = re.match(r"(\d+)(.*)", code)
    return (int(m.group(1)), m.group(2)) if m else (10_000, code)


HIGHWAY_RANK = {"trunk": 0, "primary": 0, "secondary": 1, "tertiary": 2, "trunk_link": 3, "primary_link": 3,
                "secondary_link": 3, "tertiary_link": 3, "unclassified": 4, "residential": 5, "living_street": 6}


def nearest_named_road(lat: np.ndarray, lon: np.ndarray, osm: dict, radius_m: float, k: int = 40):
    """Tên đường OSM cho mỗi điểm: trong bán kính, ưu tiên cấp đường cao (xe buýt chạy trên trục chính),
    sau đó gần nhất. Dùng để đặt nhãn MÔ TẢ điểm dừng (ước lượng), không phải tên điểm dừng chính thức."""
    nodes = osm["nodes"]
    pts, names, ranks = [], [], []
    for w in osm["ways"]:
        nm = w["tags"].get("name")
        hw = w["tags"].get("highway")
        if not nm or hw in ("motorway", "motorway_link"):
            continue
        cs = [nodes[i] for i in w["nodes"] if i in nodes]
        for a, b in zip(cs[:-1], cs[1:]):
            d = haversine_m(a[0], a[1], b[0], b[1])
            n = max(1, int(d // 15))
            for t in np.linspace(0, 1, n + 1):
                pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                names.append(nm)
                ranks.append(HIGHWAY_RANK.get(hw, 7))
    tree = BallTree(np.radians(np.array(pts)), metric="haversine")
    dist, idx = tree.query(np.radians(np.c_[lat, lon]), k=k)
    dist = dist * R_EARTH
    out, dout = [], []
    for drow, irow in zip(dist, idx):
        cand = [(ranks[i], d, names[i]) for d, i in zip(drow, irow) if d <= radius_m]
        if cand:
            r, d, nm = min(cand)
            out.append(nm)
            dout.append(d)
        else:
            out.append(None)
            dout.append(float(drow[0]))
    return out, np.array(dout)


def run():
    cfg_src = load_yaml("data_sources.yaml")
    cfg_est = load_yaml("estimation.yaml")
    with open(INTERIM / "gtfs_import.pkl", "rb") as f:
        imp = pickle.load(f)
    with open(INTERIM / "scope.pkl", "rb") as f:
        scope = pickle.load(f)
    with open(INTERIM / "osm_roads.pkl", "rb") as f:
        osm = pickle.load(f)
    attempts = read_json(INTERIM.parent / "metadata" / "source_attempts.json")["attempts"]

    def success_url(key):
        ok = [a for a in attempts if a["source_key"] == key and a["status"] == "downloaded"]
        return ok[-1]["url"] if ok else None

    audit = scope["audit"]
    keep_parents = set(audit[audit.TRANG_THAI == "GIU_LAI"].SO_HIEU_TUYEN)
    base = imp["base"]
    stops_src = base.tables["stops"].set_index("stop_id")
    pats = imp["base_patterns"].copy()
    pats["parent"] = pats.route_id.str.rsplit("_", n=1).str[0]
    pats = pats[pats.parent.isin(keep_parents)].copy()
    pats["sk"] = pats.parent.map(route_sort_key)
    pats = pats.sort_values(["sk", "route_id", "pattern_sig"]).reset_index(drop=True)
    ns = cfg_src["gtfs_feeds"][0]["namespace"]

    # ---------------- NGUON_DU_LIEU
    md_cfg = next(f for f in cfg_src["gtfs_feeds"] if f["key"] == "wb_hanoi_gtfs_md")
    am_cfg = next(f for f in cfg_src["gtfs_feeds"] if f["key"] == "wb_hanoi_gtfs_am")
    nguon = pd.DataFrame([
        {"MA_NGUON": 1, "TEN_NGUON": md_cfg["name"], "NGAY_CAP_NHAT": md_cfg["published"] + "T00:00:00",
         "GIA_DINH": f"Feed nền. Giấy phép {md_cfg['license']}. Lịch FULLW 2018-01-01→2018-12-31 (LỊCH SỬ, không phải lịch hiện hành). "
                     f"Tải qua bản sao: {success_url('wb_hanoi_gtfs_md')}. Không có agency/shapes/fare/frequencies; tên điểm dừng là mã giữ chỗ."},
        {"MA_NGUON": 2, "TEN_NGUON": am_cfg["name"], "NGAY_CAP_NHAT": am_cfg["published"] + "T00:00:00",
         "GIA_DINH": f"Feed bổ sung khung sáng. Giấy phép {am_cfg['license']}. Chỉ nhận chuyến có chuỗi điểm dừng trùng khớp feed MD và khởi hành trước "
                     f"{cfg_est['am_md_cutoff']}. Tải qua bản sao: {success_url('wb_hanoi_gtfs_am')}."},
        {"MA_NGUON": 3, "TEN_NGUON": cfg_src["osm"]["name"], "NGAY_CAP_NHAT": cfg_src["osm"]["osm_base_timestamp"].replace("Z", ""),
         "GIA_DINH": f"{cfg_src['osm']['license']}. Dùng cho đa giác Vành đai 3, tên đường gần điểm dừng, khoảng cách đi bộ theo mạng đường (mạng 'drive', không có vỉa hè/lối bộ riêng)."},
        {"MA_NGUON": 4, "TEN_NGUON": "Biểu giá vé xe buýt Hà Nội – QĐ 18/2014/QĐ-UBND (theo hoatieu.vn, các báo)", "NGAY_CAP_NHAT": "2014-01-01T00:00:00",
         "GIA_DINH": "Giá theo cự ly tuyến; cự ly tuyến được ƯỚC LƯỢNG từ tọa độ điểm dừng × hệ số đường vòng. Phù hợp niên đại dữ liệu 2018."},
        {"MA_NGUON": 5, "TEN_NGUON": "Biểu giá vé xe buýt Hà Nội – QĐ 5290/QĐ-UBND ngày 09/10/2024", "NGAY_CAP_NHAT": "2024-11-01T00:00:00",
         "GIA_DINH": "Giá lượt theo cự ly áp dụng từ 01/11/2024; dùng làm tham khảo hiện hành, KHÔNG khớp niên đại lộ trình 2018."},
        {"MA_NGUON": 6, "TEN_NGUON": "Ước lượng nội bộ của pipeline (config/estimation.yaml)", "NGAY_CAP_NHAT": cfg_est["ngay_phien_ban_uoc_luong"],
         "GIA_DINH": "Công thức tất định, tham số cấu hình được; mọi bản ghi ước lượng có TRANG_THAI = UOC_LUONG."},
    ])

    # ---------------- TUYEN_DUONG
    parents = sorted(keep_parents, key=route_sort_key)
    ma_tuyen = {p: i + 1 for i, p in enumerate(parents)}

    # ---------------- DIEM_DUNG: thứ tự xuất hiện tất định
    stop_order = []
    seen = set()
    for r in pats.itertuples():
        for s in r.stop_ids:
            if s not in seen:
                seen.add(s)
                stop_order.append(s)
    ma_dd = {s: i + 1 for i, s in enumerate(stop_order)}
    sdf = stops_src.loc[stop_order].reset_index()
    road, road_d = nearest_named_road(sdf.stop_lat.values, sdf.stop_lon.values, osm, cfg_est["ten_diem_dung"]["ban_kinh_tim_duong_met"])
    sdf["road"] = pd.Series(road, dtype=object).where(pd.notna(road), None).values
    sdf["road_d"] = road_d
    sdf["TEN_DIEM_DUNG"] = [f"{r} [{s}]" if isinstance(r, str) else f"Điểm dừng {s}" for r, s in zip(sdf.road, sdf.stop_id)]
    diem_dung = pd.DataFrame({"MA_DIEM_DUNG": sdf.stop_id.map(ma_dd), "TEN_DIEM_DUNG": sdf.TEN_DIEM_DUNG,
                              "VI_DO": sdf.stop_lat, "KINH_DO": sdf.stop_lon, "MA_NGUON": 1})
    flag = scope["stop_flag"]
    diem_ct = pd.DataFrame({"MA_DIEM_DUNG": diem_dung.MA_DIEM_DUNG, "KHONG_GIAN_MA": ns, "MA_GOC": sdf.stop_id,
                            "TEN_GOC": sdf.stop_name,
                            "VI_TRI_PHAM_VI": sdf.stop_id.map(lambda s: {"I": "TRONG", "B": "TREN_BIEN", "O": "NGOAI"}[flag[s]]),
                            "TEN_DUONG_GAN_NHAT": sdf.road, "KHOANG_CACH_DEN_DUONG_M": sdf.road_d.round(1),
                            "TRANG_THAI_TEN": UOC_LUONG,
                            "TRANG_THAI_TOA_DO": TU_NGUON_CONG_KHAI})

    first_road = {k: (v if isinstance(v, str) else None) for k, v in zip(sdf.stop_id, sdf.road)}

    # ---------------- TUYEN_DUONG names
    tuyen_rows = []
    for p in parents:
        pp = pats[pats.parent == p]
        d1 = pp.iloc[0].stop_ids
        a, b = first_road.get(d1[0]) or d1[0], first_road.get(d1[-1]) or d1[-1]
        tuyen_rows.append({"MA_TUYEN": ma_tuyen[p], "SO_HIEU_TUYEN": p, "TEN_TUYEN": f"Tuyến {p}: {a} ↔ {b}",
                           "DON_VI_VAN_HANH": "Chưa xác định (feed GTFS World Bank 2018 không có agency.txt)",
                           "KHONG_GIAN_MA": ns, "MA_NGUON": 1})
    tuyen = pd.DataFrame(tuyen_rows)

    # ---------------- HUONG_TUYEN + DIEM_DUNG_THEO_HUONG
    huong_rows, ddth_rows = [], []
    for i, r in enumerate(pats.itertuples(), start=1):
        sid = r.stop_ids
        la = stops_src.loc[list(sid)]
        loop = haversine_m(la.stop_lat.iloc[0], la.stop_lon.iloc[0], la.stop_lat.iloc[-1], la.stop_lon.iloc[-1]) <= 50
        chieu = "CHIEU_" + r.route_id.rsplit("_", 1)[1]
        a, b = first_road.get(sid[0]) or sid[0], first_road.get(sid[-1]) or sid[-1]
        huong_rows.append({"MA_HUONG": i, "MA_TUYEN": ma_tuyen[r.parent], "CHIEU_DI": chieu, "MA_HUONG_GOC": r.route_id,
                           "MO_TA": f"{chieu}: {a} → {b}", "LA_VONG": int(loop), "SO_DIEM_DUNG": len(sid),
                           "CHU_KY_MAU": hashlib.sha1("|".join(sid).encode()).hexdigest()[:16], "MA_NGUON": 1})
        for k, s in enumerate(sid, start=1):
            ddth_rows.append({"MA_HUONG": i, "THU_TU": k, "MA_DIEM_DUNG": ma_dd[s]})
    huong = pd.DataFrame(huong_rows)
    ddth = pd.DataFrame(ddth_rows)
    ma_huong = {(h.MA_HUONG_GOC, h.CHU_KY_MAU): h.MA_HUONG for h in huong.itertuples()}
    sig_to_huong = {(r.route_id, r.pattern_sig): ma_huong[(r.route_id, hashlib.sha1("|".join(r.stop_ids).encode()).hexdigest()[:16])]
                    for r in pats.itertuples()}

    # ---------------- LICH_DICH_VU
    cal = base.tables["calendar"]
    lich_dv = pd.DataFrame([{"MA_DICH_VU": c.service_id, "THU_2": int(c.monday), "THU_3": int(c.tuesday), "THU_4": int(c.wednesday),
                             "THU_5": int(c.thursday), "THU_6": int(c.friday), "THU_7": int(c.saturday), "CHU_NHAT": int(c.sunday),
                             "NGAY_BAT_DAU": f"{c.start_date[:4]}-{c.start_date[4:6]}-{c.start_date[6:]}",
                             "NGAY_KET_THUC": f"{c.end_date[:4]}-{c.end_date[4:6]}-{c.end_date[6:]}",
                             "LA_LICH_SU": 1, "MA_NGUON": 1,
                             "GHI_CHU": "Lịch của feed 2018; đã hết hiệu lực. Không đổi ngày dữ liệu."} for c in cal.itertuples()])
    ngoai_le = pd.DataFrame(columns=["MA_DICH_VU", "NGAY", "LOAI_NGOAI_LE", "MA_NGUON"])  # feed không có calendar_dates.txt

    # ---------------- KHUNG_GIO
    kg = pd.DataFrame([{"MA_KHUNG_GIO": k["ma"], "TEN_KHUNG_GIO": k["ten"], "GIAY_BAT_DAU": hms_to_seconds(k["bat_dau"]),
                        "GIAY_KET_THUC": hms_to_seconds(k["ket_thuc"]), "NGUON_KHUNG": k["nguon"]} for k in cfg_est["khung_gio"]])

    # ---------------- CHUYEN_XE + GIO_DUNG_CHUYEN (chuyến hợp lệ của tuyến được giữ)
    trips = imp["all_trips"]
    trips = trips[trips.route_id.str.rsplit("_", n=1).str[0].isin(keep_parents)].copy()
    trips["MA_HUONG"] = [sig_to_huong[(r, p)] for r, p in zip(trips.route_id, trips.pattern_sig)]
    trips = trips.sort_values(["MA_HUONG", "dep_first", "feed", "trip_id"]).reset_index(drop=True)
    trips["MA_CHUYEN"] = np.arange(1, len(trips) + 1)
    chuyen = pd.DataFrame({"MA_CHUYEN": trips.MA_CHUYEN, "MA_HUONG": trips.MA_HUONG, "KHONG_GIAN_MA": ns,
                           "MA_CHUYEN_GOC": trips.feed + ":" + trips.trip_id, "MA_DICH_VU": trips.service_id,
                           "MA_NGUON": trips.feed.map({"MD": 1, "AM": 2}), "GIAY_KHOI_HANH": trips.dep_first.astype(int)})
    st_frames = []
    for label in ("MD", "AM"):
        fd = imp["base"] if label == "MD" else imp.get(f"feed_{label}")
        if fd is None:
            continue
        sub = trips[trips.feed == label][["trip_id", "MA_CHUYEN"]]
        st = fd.tables["stop_times"].merge(sub, on="trip_id")
        st = st.sort_values(["MA_CHUYEN", "stop_sequence"])
        st["THU_TU"] = st.groupby("MA_CHUYEN").cumcount() + 1
        st_frames.append(st[["MA_CHUYEN", "THU_TU", "arr_s", "dep_s", "stop_sequence"]])
    gio = pd.concat(st_frames).rename(columns={"arr_s": "GIAY_DEN", "dep_s": "GIAY_DI", "stop_sequence": "THU_TU_GOC"})
    gio = gio.sort_values(["MA_CHUYEN", "THU_TU"]).reset_index(drop=True)

    # ---------------- PHAM_VI_TUYEN (toàn bộ tuyến phát hiện, kể cả bị loại)
    pv = audit.copy()
    pv.insert(0, "MA_TUYEN", pv.SO_HIEU_TUYEN.map(ma_tuyen).astype("Int64"))

    # ---------------- BAN_DO_MA
    bdm = pd.concat([
        pd.DataFrame({"BANG": "TUYEN_DUONG", "MA_MOI": tuyen.MA_TUYEN, "KHONG_GIAN_MA": ns, "MA_GOC": tuyen.SO_HIEU_TUYEN,
                      "GHI_CHU": "Tuyến cha = phần route_id trước dấu '_' cuối"}),
        pd.DataFrame({"BANG": "HUONG_TUYEN", "MA_MOI": huong.MA_HUONG, "KHONG_GIAN_MA": ns, "MA_GOC": huong.MA_HUONG_GOC + "#" + huong.CHU_KY_MAU,
                      "GHI_CHU": "route_id GTFS + chữ ký chuỗi điểm dừng"}),
        pd.DataFrame({"BANG": "DIEM_DUNG", "MA_MOI": diem_ct.MA_DIEM_DUNG, "KHONG_GIAN_MA": ns, "MA_GOC": diem_ct.MA_GOC, "GHI_CHU": "stop_id GTFS"}),
        pd.DataFrame({"BANG": "CHUYEN_XE", "MA_MOI": chuyen.MA_CHUYEN, "KHONG_GIAN_MA": ns, "MA_GOC": chuyen.MA_CHUYEN_GOC, "GHI_CHU": "feed:trip_id"}),
    ], ignore_index=True)

    ds = {"NGUON_DU_LIEU": nguon, "TUYEN_DUONG": tuyen, "DIEM_DUNG": diem_dung, "HUONG_TUYEN": huong,
          "DIEM_DUNG_THEO_HUONG": ddth, "KHUNG_GIO": kg, "LICH_DICH_VU": lich_dv, "NGOAI_LE_LICH": ngoai_le,
          "CHUYEN_XE": chuyen, "GIO_DUNG_CHUYEN": gio, "DIEM_DUNG_CHI_TIET": diem_ct, "PHAM_VI_TUYEN": pv,
          "BAN_DO_MA": bdm}
    ds["_info"] = {
        "CHE_DO_DU_LIEU": "THUC_LAI_LICH_SU",
        "MO_TA_CHE_DO": "Lai (hybrid): cấu trúc tuyến/điểm dừng/lịch từ GTFS World Bank 2018 (lịch sử) + ước lượng có ghi nhãn",
        "NIEN_DAI_DU_LIEU": "2018 (lịch GTFS FULLW 2018-01-01→2018-12-31; tài nguyên công bố 2020-06-12)",
        "LA_CSDL_DEMO_MAC_DINH": "1",
        "KHONG_GIAN_MA": ns,
        "GIAY_PHEP": "GTFS: CC BY 4.0 (World Bank). Dữ liệu dẫn xuất OSM: ODbL 1.0 © OpenStreetMap contributors.",
        "CANH_BAO": "KHÔNG phải dữ liệu xe buýt chính thức hiện hành của Hà Nội.",
        "DA_GIAC_PHAM_VI": "data/geojson/ranh_gioi_vanh_dai_3.geojson (xấp xỉ)",
    }
    with open(INTERIM / "dataset_real.pkl", "wb") as f:
        pickle.dump(ds, f)
    log.info("Tuyến %d, hướng %d, điểm dừng %d, chuyến %d, giờ dừng %d", len(tuyen), len(huong), len(diem_dung), len(chuyen), len(gio))
    return ds


if __name__ == "__main__":
    run()
