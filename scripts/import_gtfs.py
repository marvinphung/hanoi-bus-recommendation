"""Bộ nhập GTFS tái sử dụng được.

- Đọc mọi tệp GTFS tùy chọn nếu có (UTF-8 có/không BOM), giữ nguyên ID gốc kèm không gian tên.
- Chuyển giờ sang giây kể từ đầu ngày dịch vụ (hỗ trợ > 24:00:00).
- Gom chuyến thành "mẫu dừng" (pattern) theo (route_id, chuỗi stop_id có thứ tự) – KHÔNG tạo một
  hướng tuyến cho mỗi chuyến.
- Gộp feed bổ sung vào feed nền chỉ khi chuỗi điểm dừng trùng khớp hoàn toàn một mẫu của feed nền.
"""
from __future__ import annotations

import argparse
import hashlib
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from common import INTERIM, ROOT, get_logger, hms_to_seconds, load_yaml, write_json

log = get_logger("import_gtfs")

GTFS_FILES = [
    "agency.txt", "routes.txt", "stops.txt", "trips.txt", "stop_times.txt", "calendar.txt",
    "calendar_dates.txt", "frequencies.txt", "shapes.txt", "transfers.txt", "pathways.txt",
    "fare_attributes.txt", "fare_rules.txt", "fare_products.txt", "fare_leg_rules.txt",
    "fare_media.txt", "feed_info.txt",
]
BUS_ROUTE_TYPES = {"3", "700", "701", "702", "704", "705", "706", "711", "712", "715"}


@dataclass
class Feed:
    label: str
    namespace: str
    path: Path
    tables: dict = field(default_factory=dict)
    present: list = field(default_factory=list)
    missing: list = field(default_factory=list)


def read_feed(path: Path, label: str, namespace: str) -> Feed:
    fd = Feed(label=label, namespace=namespace, path=path)
    for f in GTFS_FILES:
        p = path / f
        if p.exists():
            df = pd.read_csv(p, dtype=str, encoding="utf-8-sig", keep_default_na=False)
            df.columns = [c.strip() for c in df.columns]
            fd.tables[f[:-4]] = df.apply(lambda s: s.str.strip())
            if f == "calendar_dates.txt" and not df.empty:
                log.warning("%s: V3 không hỗ trợ ngoại lệ lịch (calendar_dates.txt, %d dòng). Chỉ áp dụng lịch tuần.", label, len(df))
            fd.present.append(f)
        else:
            fd.missing.append(f)
    for req in ("routes", "stops", "trips", "stop_times"):
        if req not in fd.tables:
            raise FileNotFoundError(f"{path}: thiếu {req}.txt")
    st = fd.tables["stop_times"]
    st["stop_sequence"] = st["stop_sequence"].astype(int)
    st["arr_s"] = st["arrival_time"].map(hms_to_seconds)
    st["dep_s"] = st["departure_time"].map(hms_to_seconds)
    s = fd.tables["stops"]
    s["stop_lat"] = s["stop_lat"].astype(float)
    s["stop_lon"] = s["stop_lon"].astype(float)
    return fd


def feed_summary(fd: Feed) -> dict:
    t = fd.tables
    st = t["stop_times"]
    cal = t.get("calendar")
    return {
        "label": fd.label, "path": str(fd.path.relative_to(ROOT)), "files_present": fd.present,
        "files_missing": fd.missing,
        "n_agency": len(t["agency"]) if "agency" in t else 0,
        "n_routes": len(t["routes"]), "route_types": t["routes"]["route_type"].value_counts().to_dict(),
        "n_stops": len(t["stops"]), "n_trips": len(t["trips"]), "n_stop_times": len(st),
        "time_min": st["departure_time"].min(), "time_max": st["arrival_time"].max(),
        "max_seconds": int(st[["arr_s", "dep_s"]].max().max()),
        "calendar": cal.to_dict("records") if cal is not None else None,
        "lat_range": [float(t["stops"].stop_lat.min()), float(t["stops"].stop_lat.max())],
        "lon_range": [float(t["stops"].stop_lon.min()), float(t["stops"].stop_lon.max())],
        "dwell_nonzero": int((st.arr_s != st.dep_s).sum()),
    }


def build_patterns(fd: Feed) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trả về (patterns, trips) – patterns: pattern_key, route_id, stop_ids(tuple), n_trips."""
    t = fd.tables
    routes = t["routes"]
    bus = routes[routes.route_type.isin(BUS_ROUTE_TYPES)]
    st = t["stop_times"].sort_values(["trip_id", "stop_sequence"])
    seq = st.groupby("trip_id").agg(stop_ids=("stop_id", tuple), dep_first=("dep_s", "first"),
                                    arr_last=("arr_s", "last"), n=("stop_id", "size"))
    trips = t["trips"].merge(seq, left_on="trip_id", right_index=True, how="inner")
    trips = trips[trips.route_id.isin(bus.route_id)].copy()
    trips["pattern_sig"] = trips.stop_ids.map(lambda x: hashlib.sha1("|".join(x).encode()).hexdigest()[:16])
    pats = (trips.groupby(["route_id", "pattern_sig"]).agg(stop_ids=("stop_ids", "first"), n_trips=("trip_id", "size"),
                                                           direction_id=("direction_id", "first"))
            .reset_index())
    return pats, trips


def merge_supplementary(base_pats: pd.DataFrame, sup_trips: pd.DataFrame, cutoff_s: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nhận chuyến của feed bổ sung khi: (1) chuỗi điểm dừng trùng một mẫu của feed nền cho cùng route_id,
    (2) khởi hành tại điểm đầu trước mốc cutoff (tránh trùng chuyến với feed nền)."""
    key = set(zip(base_pats.route_id, base_pats.pattern_sig))
    sup = sup_trips.copy()
    sup["match_base_pattern"] = [(r, p) in key for r, p in zip(sup.route_id, sup.pattern_sig)]
    sup["before_cutoff"] = sup.dep_first < cutoff_s
    sup["accepted"] = sup.match_base_pattern & sup.before_cutoff
    sup["reject_reason"] = ""
    sup.loc[~sup.match_base_pattern, "reject_reason"] = "CHUOI_DIEM_DUNG_KHONG_KHOP_FEED_NEN"
    sup.loc[sup.match_base_pattern & ~sup.before_cutoff, "reject_reason"] = "TRUNG_KHUNG_GIO_FEED_NEN"
    return sup[sup.accepted], sup[~sup.accepted]


def diagnose_foreign_stop_refs(fd: Feed) -> pd.DataFrame:
    """Đặc thù feed WB Hà Nội: stop_id có tiền tố = route_id. Phát hiện chuyến tham chiếu điểm dừng của tuyến khác."""
    st = fd.tables["stop_times"].merge(fd.tables["trips"][["trip_id", "route_id"]], on="trip_id")
    pref = st.stop_id.str.rsplit("_S", n=1).str[0]
    bad = st[pref != st.route_id]
    return (bad.assign(stop_prefix=pref[pref != st.route_id]).groupby("route_id")
            .agg(n_rows=("stop_id", "size"), foreign_prefix=("stop_prefix", lambda x: ",".join(sorted(set(x)))),
                 n_trips=("trip_id", "nunique")).reset_index())


def run(cfg_sources=None, cfg_est=None) -> dict:
    cfg_sources = cfg_sources or load_yaml("data_sources.yaml")
    cfg_est = cfg_est or load_yaml("estimation.yaml")
    feeds = {f["key"]: f for f in cfg_sources["gtfs_feeds"]}
    base_cfg = next(f for f in cfg_sources["gtfs_feeds"] if f["role"] == "baseline")
    base_dir = ROOT / base_cfg["local_dir"]
    if not (base_dir / "stop_times.txt").exists():
        raise FileNotFoundError("Không có feed nền trong cache – cần chạy collect_data.py hoặc dùng dữ liệu mô phỏng")
    base = read_feed(base_dir, "MD", base_cfg["namespace"])
    base_pats, base_trips = build_patterns(base)
    base_trips["feed"] = "MD"
    out = {"base": base, "base_patterns": base_pats, "base_trips": base_trips,
           "summaries": {"MD": feed_summary(base)}, "sup_rejected": pd.DataFrame(), "diagnostics": {}}
    out["diagnostics"]["MD_foreign_stop_refs"] = diagnose_foreign_stop_refs(base)
    accepted = []
    for key, fcfg in feeds.items():
        if fcfg["role"] == "baseline":
            continue
        d = ROOT / fcfg["local_dir"]
        if not (d / "stop_times.txt").exists():
            log.warning("Feed %s không có trong cache – bỏ qua", key)
            continue
        label = key.rsplit("_", 1)[-1].upper()
        fd = read_feed(d, label, fcfg["namespace"])
        out["summaries"][label] = feed_summary(fd)
        out["diagnostics"][f"{label}_foreign_stop_refs"] = diagnose_foreign_stop_refs(fd)
        # Kiểm tra tọa độ điểm dừng trùng ID phải giống feed nền
        j = fd.tables["stops"].merge(base.tables["stops"], on="stop_id", suffixes=("", "_b"))
        out["summaries"][label]["stops_shared_with_base"] = len(j)
        out["summaries"][label]["stops_coord_mismatch"] = int(((j.stop_lat - j.stop_lat_b).abs() + (j.stop_lon - j.stop_lon_b).abs() > 1e-7).sum())
        out["summaries"][label]["stops_not_in_base"] = int((~fd.tables["stops"].stop_id.isin(base.tables["stops"].stop_id)).sum())
        _, trips = build_patterns(fd)
        trips["feed"] = label
        acc, rej = merge_supplementary(base_pats, trips, hms_to_seconds(cfg_est["am_md_cutoff"]))
        out["summaries"][label].update(trips_accepted=len(acc), trips_rejected=len(rej),
                                       reject_reasons=rej.reject_reason.value_counts().to_dict(),
                                       route_dirs_rejected=sorted(rej[rej.reject_reason == "CHUOI_DIEM_DUNG_KHONG_KHOP_FEED_NEN"].route_id.unique().tolist()))
        accepted.append(acc)
        out["sup_rejected"] = pd.concat([out["sup_rejected"], rej])
        out[f"feed_{label}"] = fd
    out["all_trips"] = pd.concat([base_trips] + accepted, ignore_index=True)
    INTERIM.mkdir(parents=True, exist_ok=True)
    with open(INTERIM / "gtfs_import.pkl", "wb") as f:
        pickle.dump(out, f)
    write_json(INTERIM / "gtfs_summary.json", out["summaries"])
    log.info("Feed nền MD: %d route_id, %d mẫu dừng, %d chuyến; chuyến bổ sung nhận: %d",
             base_pats.route_id.nunique(), len(base_pats), len(base_trips), sum(len(a) for a in accepted))
    return out


def load_or_run() -> dict:
    """Đọc kết quả nhập GTFS trung gian; nếu chưa có (ví dụ repo mới giải nén) thì nhập lại từ data/raw."""
    p = INTERIM / "gtfs_import.pkl"
    if not p.exists():
        import import_gtfs as _m
        return _m.run()
    with open(p, "rb") as f:
        return pickle.load(f)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    import import_gtfs  # chạy qua module để pickle tham chiếu import_gtfs.Feed (không phải __main__.Feed)
    import_gtfs.run()
