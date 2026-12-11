"""Bổ sung biến môi trường còn thiếu (giãn cách, khung giờ, thời gian chặng, giá vé) – tất định, có cấu hình.

Công thức (tên biến tiếng Việt đầy đủ):
  GianCach            = trung vị( ThoiDiemKhoiHanh[i+1] − ThoiDiemKhoiHanh[i] )   (phút, theo hướng × khung giờ)
  ThoiGianChoXe       = GianCach / 2  (kỳ vọng, khách đến ngẫu nhiên – CHỈ tài liệu hóa, không dùng tìm đường ở đây)
  ThoiGianChang       = trung vị( ThoiDiemDenTramKe − ThoiDiemRoiTram )            (phút, lịch trình nguồn)
  ThoiGianChang (ước) = 60 × ChieuDaiChang / VanTocTrungBinh                        (ChieuDaiChang km, VanTocTrungBinh km/h)
  ChieuDaiChang       = KhoangCachHaversine × HeSoDuongVong
  GiaVe               = bậc giá theo CuLyTuyen trong biểu giá áp dụng
"""
from __future__ import annotations

import pickle

import numpy as np
import pandas as pd

from common import INTERIM, TU_NGUON_CONG_KHAI, UOC_LUONG, get_logger, haversine_m, load_yaml, seconds_to_hms

log = get_logger("estimate")


def segment_lengths(ds: dict, he_so: float) -> pd.DataFrame:
    dd = ds["DIEM_DUNG"].set_index("MA_DIEM_DUNG")
    d = ds["DIEM_DUNG_THEO_HUONG"].sort_values(["MA_HUONG", "THU_TU"]).copy()
    d["lat"] = d.MA_DIEM_DUNG.map(dd.VI_DO)
    d["lon"] = d.MA_DIEM_DUNG.map(dd.KINH_DO)
    nxt = d.groupby("MA_HUONG").shift(-1)
    seg = d.assign(lat2=nxt.lat, lon2=nxt.lon, THU_TU_CUOI=nxt.THU_TU).dropna(subset=["lat2"])
    seg["KC_HAVERSINE_M"] = haversine_m(seg.lat, seg.lon, seg.lat2, seg.lon2)
    seg["CHIEU_DAI_KM"] = seg.KC_HAVERSINE_M * he_so / 1000
    seg = seg.rename(columns={"THU_TU": "THU_TU_DAU"})
    seg["THU_TU_CUOI"] = seg.THU_TU_CUOI.astype(int)
    return seg[["MA_HUONG", "THU_TU_DAU", "THU_TU_CUOI", "KC_HAVERSINE_M", "CHIEU_DAI_KM"]]


def build_schedule(ds: dict, imp: dict, cfg: dict) -> pd.DataFrame:
    kg = ds["KHUNG_GIO"].set_index("MA_KHUNG_GIO")
    gc = cfg["gian_cach"]
    trips = ds["CHUYEN_XE"]
    huong = ds["HUONG_TUYEN"].set_index("MA_HUONG")
    # Giờ khởi hành AM của chuyến bị loại do chuỗi điểm dừng lỗi: chỉ dùng làm manh mối giãn cách (ước lượng)
    rej = imp["sup_rejected"]
    rej = rej[rej.reject_reason == "CHUOI_DIEM_DUNG_KHONG_KHOP_FEED_NEN"] if len(rej) else rej
    rows = []
    for mh, g in trips.groupby("MA_HUONG"):
        svc = g.MA_DICH_VU.iloc[0]
        obs = {}
        for k, w in kg.iterrows():
            if w.NGUON_KHUNG == UOC_LUONG:
                continue
            dep = np.sort(g.GIAY_KHOI_HANH[(g.GIAY_KHOI_HANH >= w.GIAY_BAT_DAU) & (g.GIAY_KHOI_HANH < w.GIAY_KET_THUC)].values)
            method, status = "TRUNG_VI_HIEU_GIO_KHOI_HANH_LIEN_TIEP", TU_NGUON_CONG_KHAI
            if len(dep) < 2 and k == "SANG" and len(rej):
                alt = rej[(rej.route_id == huong.loc[mh, "MA_HUONG_GOC"])]
                alt = np.sort(alt.dep_first[(alt.dep_first >= w.GIAY_BAT_DAU) & (alt.dep_first < w.GIAY_KET_THUC)].values)
                if len(alt) >= 2:
                    dep, method, status = alt, "GIO_KHOI_HANH_AM_CUA_CHUYEN_BI_LOAI_DO_CHUOI_DIEM_DUNG_LOI", UOC_LUONG
            if len(dep) >= 2:
                hw = float(np.median(np.diff(dep)) / 60)
                obs[k] = dict(start=int(dep[0]), end=int(dep[-1]), hw=hw, n=len(dep), method=method, status=status)
            elif len(dep) == 1:
                obs[k] = dict(start=int(dep[0]), end=int(dep[0]), hw=None, n=1, method="MOT_CHUYEN_DUY_NHAT", status=UOC_LUONG)
        for k, w in kg.iterrows():
            if k in obs and obs[k]["hw"] is not None:
                o = obs[k]
                rows.append(dict(MA_HUONG=mh, NGAY_HOAT_DONG=svc, KHUNG_GIO=k, GIAY_BAT_DAU=o["start"], GIAY_KET_THUC=o["end"],
                                 GIAN_CACH_PHUT=round(o["hw"], 2), SO_CHUYEN=o["n"], TRANG_THAI=o["status"], PHUONG_PHAP=o["method"]))
                # Feed MD chỉ chứa chuyến hoàn thành trước ~19:00 → phần cuối khung bị trống: thêm dòng KÉO DÀI (ước lượng)
                ext_start = o["end"] + o["hw"] * 60
                if w.GIAY_KET_THUC - ext_start >= gc.get("bo_sung_khi_trong_toi_thieu_phut", 30) * 60:
                    n_ext = int((w.GIAY_KET_THUC - 1 - ext_start) // (o["hw"] * 60)) + 1
                    rows.append(dict(MA_HUONG=mh, NGAY_HOAT_DONG=svc, KHUNG_GIO=k, GIAY_BAT_DAU=int(ext_start),
                                     GIAY_KET_THUC=int(ext_start + (n_ext - 1) * o["hw"] * 60), GIAN_CACH_PHUT=round(o["hw"], 2),
                                     SO_CHUYEN=n_ext, TRANG_THAI=UOC_LUONG,
                                     PHUONG_PHAP="KEO_DAI_GIAN_CACH_QUAN_SAT: nguồn không có chuyến khởi hành ở phần cuối khung (feed MD dừng ~19:00)"))
                continue
            ref = gc["khung_tham_chieu"].get(k)
            ref_hw = obs.get(ref, {}).get("hw") if ref else None
            if ref_hw is None:
                cand = [v["hw"] for v in obs.values() if v["hw"] is not None]
                ref_hw = float(np.median(cand)) if cand else 30.0
                ref = "MEDIAN_CAC_KHUNG"
            hw = float(np.clip(ref_hw * gc["he_so_khung_uoc_luong"].get(k, 1.0), gc["gian_cach_toi_thieu_phut"], gc["gian_cach_toi_da_phut"]))
            s, e = (obs[k]["start"], obs[k]["end"]) if k in obs else (int(w.GIAY_BAT_DAU), int(w.GIAY_KET_THUC - hw * 60))
            rows.append(dict(MA_HUONG=mh, NGAY_HOAT_DONG=svc, KHUNG_GIO=k, GIAY_BAT_DAU=s, GIAY_KET_THUC=max(s, e),
                             GIAN_CACH_PHUT=round(hw, 2), SO_CHUYEN=int(obs[k]["n"]) if k in obs else int((max(s, e) - s) // (hw * 60)) + 1,
                             TRANG_THAI=UOC_LUONG,
                             PHUONG_PHAP=f"GianCach = GianCach[{ref}] × {gc['he_so_khung_uoc_luong'].get(k, 1.0)} (giới hạn {gc['gian_cach_toi_thieu_phut']}–{gc['gian_cach_toi_da_phut']} phút)"))
    lich = pd.DataFrame(rows)
    order = {k: i for i, k in enumerate(kg.index)}
    lich["_o"] = lich.KHUNG_GIO.map(order)
    lich = lich.sort_values(["MA_HUONG", "_o", "GIAY_BAT_DAU"]).drop(columns="_o").reset_index(drop=True)
    lich.insert(0, "MA_LICH", np.arange(1, len(lich) + 1))
    lich["GIO_BAT_DAU"] = lich.GIAY_BAT_DAU.map(seconds_to_hms)
    lich["GIO_KET_THUC"] = lich.GIAY_KET_THUC.map(seconds_to_hms)
    lich["MA_NGUON"] = np.where(lich.TRANG_THAI == UOC_LUONG, 6, np.where(lich.KHUNG_GIO == "SANG", 2, 1))
    return lich[["MA_LICH", "MA_HUONG", "NGAY_HOAT_DONG", "GIO_BAT_DAU", "GIO_KET_THUC", "GIAN_CACH_PHUT", "KHUNG_GIO",
                 "GIAY_BAT_DAU", "GIAY_KET_THUC", "SO_CHUYEN", "TRANG_THAI", "PHUONG_PHAP", "MA_NGUON"]]


def build_segment_times(ds: dict, lich: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    c = cfg["thoi_gian_chang"]
    seg = segment_lengths(ds, c["he_so_duong_vong"])
    kg = ds["KHUNG_GIO"].set_index("MA_KHUNG_GIO")
    trips = ds["CHUYEN_XE"][["MA_CHUYEN", "MA_HUONG", "GIAY_KHOI_HANH"]]
    st = ds["GIO_DUNG_CHUYEN"].merge(trips, on="MA_CHUYEN")
    st = st.sort_values(["MA_CHUYEN", "THU_TU"])
    st["DEN_KE"] = st.groupby("MA_CHUYEN").GIAY_DEN.shift(-1)
    st = st.dropna(subset=["DEN_KE"])
    st["PHUT"] = (st.DEN_KE - st.GIAY_DI) / 60
    st["KHUNG_GIO"] = None
    for k, w in kg.iterrows():
        m = (st.GIAY_KHOI_HANH >= w.GIAY_BAT_DAU) & (st.GIAY_KHOI_HANH < w.GIAY_KET_THUC)
        st.loc[m, "KHUNG_GIO"] = k
    obs = (st.dropna(subset=["KHUNG_GIO"]).groupby(["MA_HUONG", "THU_TU", "KHUNG_GIO"])
           .agg(PHUT_NGUON=("PHUT", "median"), SO_QUAN_SAT=("PHUT", "size")).reset_index()
           .rename(columns={"THU_TU": "THU_TU_DAU"}))
    need = lich[["MA_HUONG", "KHUNG_GIO"]].drop_duplicates()
    grid = seg.merge(need, on="MA_HUONG")
    grid = grid.merge(obs, on=["MA_HUONG", "THU_TU_DAU", "KHUNG_GIO"], how="left")
    ref_map = cfg["gian_cach"]["khung_tham_chieu"]
    obs_idx = obs.set_index(["MA_HUONG", "THU_TU_DAU", "KHUNG_GIO"]).PHUT_NGUON
    speed = c["van_toc_trung_binh_kmh"]
    tmin = c["thoi_gian_chang_toi_thieu_phut"]
    out_t, status, method, src_min = [], [], [], []
    for r in grid.itertuples():
        dist_est = max(tmin, 60 * r.CHIEU_DAI_KM / speed[r.KHUNG_GIO])
        if pd.notna(r.PHUT_NGUON):
            if r.PHUT_NGUON > 0:
                out_t.append(r.PHUT_NGUON); status.append(TU_NGUON_CONG_KHAI); src_min.append(r.PHUT_NGUON)
                method.append("TRUNG_VI_LICH_TRINH(den_ke − roi_tram); dwell=0 trong nguồn nên đã bao gồm")
            else:
                out_t.append(dist_est); status.append(UOC_LUONG); src_min.append(r.PHUT_NGUON)
                method.append(f"Lịch nguồn ≤ 0 phút → 60×ChieuDaiChang/VanTocTrungBinh({speed[r.KHUNG_GIO]} km/h)")
            continue
        # khung không có quan sát: dùng khung tham chiếu × hệ số; nếu không có, dùng khoảng cách/vận tốc
        chain = [ref_map.get(r.KHUNG_GIO), "TRUA", "CHIEU", "SANG"]
        val = None
        for ref in chain:
            if ref and (r.MA_HUONG, r.THU_TU_DAU, ref) in obs_idx.index:
                v = obs_idx[(r.MA_HUONG, r.THU_TU_DAU, ref)]
                if v > 0:
                    f = c["he_so_khung_uoc_luong"].get(r.KHUNG_GIO, 1.0)
                    val = (max(tmin, v * f), f"ThoiGianChang[{ref}] × {f}")
                    break
        if val is None:
            val = (dist_est, f"60×ChieuDaiChang/VanTocTrungBinh({speed[r.KHUNG_GIO]} km/h)")
        out_t.append(val[0]); status.append(UOC_LUONG); method.append(val[1]); src_min.append(np.nan)
    grid["THOI_GIAN_PHUT"] = np.round(out_t, 3)
    grid["TRANG_THAI"] = status
    grid["PHUONG_PHAP"] = method
    grid["THOI_GIAN_NGUON_PHUT"] = src_min
    v = grid.CHIEU_DAI_KM / (grid.THOI_GIAN_PHUT / 60)
    lo, hi = c["canh_bao_van_toc_kmh"]["min"], c["canh_bao_van_toc_kmh"]["max"]
    grid["CANH_BAO"] = np.where(v > hi, "VAN_TOC_CAO", np.where(v < lo, "VAN_TOC_THAP", None))
    grid["SO_QUAN_SAT"] = grid.SO_QUAN_SAT.fillna(0).astype(int)
    order = {k: i for i, k in enumerate(kg.index)}
    grid["_o"] = grid.KHUNG_GIO.map(order)
    grid = grid.sort_values(["MA_HUONG", "THU_TU_DAU", "_o"]).reset_index(drop=True)
    grid.insert(0, "MA_CHANG", np.arange(1, len(grid) + 1))
    grid["MA_NGUON"] = np.where(grid.TRANG_THAI == UOC_LUONG, 6, np.where(grid.KHUNG_GIO == "SANG", 2, 1))
    return grid[["MA_CHANG", "MA_HUONG", "THU_TU_DAU", "THU_TU_CUOI", "KHUNG_GIO", "THOI_GIAN_PHUT", "CHIEU_DAI_KM",
                 "KC_HAVERSINE_M", "THOI_GIAN_NGUON_PHUT", "SO_QUAN_SAT", "TRANG_THAI", "PHUONG_PHAP", "CANH_BAO", "MA_NGUON"]]


def build_fares(ds: dict, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    gv = cfg["gia_ve"]
    seg = segment_lengths(ds, gv["he_so_duong_vong"])
    huong = ds["HUONG_TUYEN"]
    length = seg.groupby("MA_HUONG").CHIEU_DAI_KM.sum()
    route_len = huong.assign(L=huong.MA_HUONG.map(length)).groupby("MA_TUYEN").L.max()
    rows, det, net = [], [], []
    ma = 0
    for mt in ds["TUYEN_DUONG"].MA_TUYEN:
        L = float(route_len[mt])
        for bg in gv["bieu_gia"]:
            src = 4 if bg["ma"].startswith("QD18") else 5
            for lo, hi, price in bg["bac_cu_ly"]:
                if lo <= L < hi:
                    near = min(abs(L - lo) if lo > 0 else 1e9, abs(hi - L) if hi < 9999 else 1e9)
                    ma += 1
                    rows.append(dict(MA_GIA_VE=ma, MA_TUYEN=mt, LOAI_VE=bg["loai_ve_luot"], SO_TIEN=int(price)))
                    det.append(dict(MA_GIA_VE=ma, DON_VI_TIEN="VND", PHAM_VI_TINH="MOI_LUOT_LEN_XE", HIEU_LUC_TU=bg["hieu_luc_tu"],
                                    HIEU_LUC_DEN=bg["hieu_luc_den"], DIEU_KIEN=f"Cự ly tuyến ước lượng {L:.1f} km ∈ [{lo}, {hi if hi < 9999 else '∞'}) km",
                                    CAN_CU=bg["can_cu"], CU_LY_TUYEN_KM=round(L, 2), TRANG_THAI=UOC_LUONG,
                                    DO_TIN_CAY="THAP" if near < gv["bien_do_khong_chac_chan_km"] else "TRUNG_BINH", MA_NGUON=src))
            for loai, price in (bg.get("ve_thang_tuyen") or {}).items():
                ma += 1
                rows.append(dict(MA_GIA_VE=ma, MA_TUYEN=mt, LOAI_VE=loai, SO_TIEN=int(price)))
                det.append(dict(MA_GIA_VE=ma, DON_VI_TIEN="VND", PHAM_VI_TINH="MOI_THANG", HIEU_LUC_TU=bg["hieu_luc_tu"],
                                HIEU_LUC_DEN=bg["hieu_luc_den"], DIEU_KIEN="Vé tháng đi 1 tuyến; KHÔNG tính theo lượt lên xe",
                                CAN_CU=bg["can_cu"], CU_LY_TUYEN_KM=round(L, 2), TRANG_THAI=TU_NGUON_CONG_KHAI,
                                DO_TIN_CAY="TRUNG_BINH", MA_NGUON=src))
        ma += 1
        rows.append(dict(MA_GIA_VE=ma, MA_TUYEN=mt, LOAI_VE="MIEN_PHI_DOI_TUONG", SO_TIEN=0))
        det.append(dict(MA_GIA_VE=ma, DON_VI_TIEN="VND", PHAM_VI_TINH="MIEN_PHI_THEO_DOI_TUONG", HIEU_LUC_TU="2014-01-01", HIEU_LUC_DEN=None,
                        DIEU_KIEN=gv["doi_tuong_mien_phi"], CAN_CU=gv["bieu_gia"][0]["can_cu"], CU_LY_TUYEN_KM=round(L, 2),
                        TRANG_THAI=TU_NGUON_CONG_KHAI, DO_TIN_CAY="TRUNG_BINH", MA_NGUON=4))
    k = 0
    for bg in gv["bieu_gia"]:
        for loai, price in (bg.get("ve_thang_lien_tuyen") or {}).items():
            k += 1
            net.append(dict(MA_GIA_VE_MANG=k, LOAI_VE=loai, SO_TIEN=int(price), DON_VI_TIEN="VND", PHAM_VI_TINH="MOI_THANG",
                            HIEU_LUC_TU=bg["hieu_luc_tu"], HIEU_LUC_DEN=bg["hieu_luc_den"], CAN_CU=bg["can_cu"],
                            TRANG_THAI=TU_NGUON_CONG_KHAI, MA_NGUON=4 if bg["ma"].startswith("QD18") else 5))
    return pd.DataFrame(rows), pd.DataFrame(det), pd.DataFrame(net)


def run():
    cfg = load_yaml("estimation.yaml")
    with open(INTERIM / "dataset_real.pkl", "rb") as f:
        ds = pickle.load(f)
    with open(INTERIM / "gtfs_import.pkl", "rb") as f:
        imp = pickle.load(f)
    ds["LICH_HOAT_DONG"] = build_schedule(ds, imp, cfg)
    ds["THOI_GIAN_CHANG"] = build_segment_times(ds, ds["LICH_HOAT_DONG"], cfg)
    ds["BANG_GIA_VE"], ds["GIA_VE_CHI_TIET"], ds["GIA_VE_TOAN_MANG"] = build_fares(ds, cfg)
    with open(INTERIM / "dataset_real.pkl", "wb") as f:
        pickle.dump(ds, f)
    l, t = ds["LICH_HOAT_DONG"], ds["THOI_GIAN_CHANG"]
    log.info("LICH %d (%s); CHANG %d (%s); GIA_VE %d", len(l), l.TRANG_THAI.value_counts().to_dict(), len(t),
             t.TRANG_THAI.value_counts().to_dict(), len(ds["BANG_GIA_VE"]))
    return ds


if __name__ == "__main__":
    run()
