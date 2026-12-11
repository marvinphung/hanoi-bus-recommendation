"""Dựng CSDL SQLite (nguyên tử), xuất CSV UTF-8, sinh lược đồ + seed PostgreSQL.

Không bao giờ thay một CSDL đang dùng bằng CSDL rỗng: CSDL được dựng ở tệp tạm, kiểm tra khóa ngoại,
tính toàn vẹn và số dòng tối thiểu rồi mới đổi tên đè lên tệp đích.
"""
from __future__ import annotations

import argparse
import pickle
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from common import (ALL_TABLES, CORE_TABLES, DATABASE, DB_REAL, INTERIM, PROCESSED, ROOT, TU_NGUON_CONG_KHAI, UOC_LUONG,
                    connect, get_logger, rel)

log = get_logger("build_db")
SCHEMA_SQLITE = DATABASE / "schema_sqlite.sql"
SCHEMA_PG = DATABASE / "schema_postgresql.sql"
SCHEMA_VERSION = "2"

PG_ORDER = ["NGUON_DU_LIEU", "THONG_TIN_BO_DU_LIEU", "KHUNG_GIO", "LICH_DICH_VU", "TUYEN_DUONG", "DIEM_DUNG", "HUONG_TUYEN",
            "DIEM_DUNG_THEO_HUONG", "LICH_HOAT_DONG", "THOI_GIAN_CHANG", "BANG_GIA_VE", "KET_NOI_DI_BO", "NGOAI_LE_LICH",
            "CHUYEN_XE", "GIO_DUNG_CHUYEN", "DIEM_DUNG_CHI_TIET", "GIA_VE_CHI_TIET", "GIA_VE_TOAN_MANG", "PHAM_VI_TUYEN",
            "BAN_DO_MA", "NGUON_GOC_TRUONG"]


def provenance(ds: dict, mode: str) -> pd.DataFrame:
    rows = []

    def add(t, f, status, src, n, m):
        rows.append(dict(BANG=t, TRUONG=f, TRANG_THAI=status, MA_NGUON=src, SO_BAN_GHI=int(n), PHUONG_PHAP=m))

    if mode == "MO_PHONG":
        for t in CORE_TABLES:
            if t in ds and len(ds[t]):
                for f in ds[t].columns:
                    add(t, f, "MO_PHONG", int(ds[t].MA_NGUON.iloc[0]) if "MA_NGUON" in ds[t] else None, len(ds[t]), "Sinh tất định bởi generate_synthetic_data.py")
        return pd.DataFrame(rows)
    n = {t: len(ds[t]) for t in ds if isinstance(ds[t], pd.DataFrame)}
    add("TUYEN_DUONG", "SO_HIEU_TUYEN", TU_NGUON_CONG_KHAI, 1, n["TUYEN_DUONG"], "route_id GTFS (phần trước '_' cuối)")
    add("TUYEN_DUONG", "TEN_TUYEN", UOC_LUONG, 3, n["TUYEN_DUONG"], "Ghép tên đường OSM gần điểm đầu/cuối chiều 1 (feed chỉ có 'Route_xx')")
    add("TUYEN_DUONG", "DON_VI_VAN_HANH", UOC_LUONG, 1, n["TUYEN_DUONG"], "Không có agency.txt → giá trị 'Chưa xác định'")
    add("DIEM_DUNG", "VI_DO", TU_NGUON_CONG_KHAI, 1, n["DIEM_DUNG"], "stops.txt")
    add("DIEM_DUNG", "KINH_DO", TU_NGUON_CONG_KHAI, 1, n["DIEM_DUNG"], "stops.txt")
    add("DIEM_DUNG", "TEN_DIEM_DUNG", UOC_LUONG, 3, n["DIEM_DUNG"], "Tên đường OSM gần nhất (ưu tiên cấp đường) + mã gốc; tên gốc 'STOP_*' lưu ở DIEM_DUNG_CHI_TIET")
    add("HUONG_TUYEN", "CHIEU_DI", TU_NGUON_CONG_KHAI, 1, n["HUONG_TUYEN"], "Hậu tố route_id (_1/_2)")
    add("DIEM_DUNG_THEO_HUONG", "THU_TU", TU_NGUON_CONG_KHAI, 1, n["DIEM_DUNG_THEO_HUONG"], "stop_sequence chuẩn hóa 1..n, giữ thứ tự")
    for t, fields, extra in (("LICH_HOAT_DONG", ["GIO_BAT_DAU", "GIO_KET_THUC", "GIAN_CACH_PHUT"], None),
                             ("THOI_GIAN_CHANG", ["THOI_GIAN_PHUT"], None),
                             ("KET_NOI_DI_BO", ["KHOANG_CACH_MET", "THOI_GIAN_GIAY"], None)):
        for (st, src), g in ds[t].groupby(["TRANG_THAI", "MA_NGUON"]):
            for f in fields:
                add(t, f, st, src, len(g), "; ".join(sorted(g.PHUONG_PHAP.str.split(":").str[0].str.split("(").str[0].str.strip().unique())[:4]))
    add("THOI_GIAN_CHANG", "CHIEU_DAI_KM", UOC_LUONG, 6, n["THOI_GIAN_CHANG"], "Haversine × hệ số đường vòng")
    det = ds["GIA_VE_CHI_TIET"]
    for (st, src), g in det.groupby(["TRANG_THAI", "MA_NGUON"]):
        add("BANG_GIA_VE", "SO_TIEN", st, src, len(g), "; ".join(sorted(g.PHAM_VI_TINH.unique())))
    df = pd.DataFrame(rows)
    return df.groupby(["BANG", "TRUONG", "TRANG_THAI"], as_index=False).agg(
        MA_NGUON=("MA_NGUON", "min"), SO_BAN_GHI=("SO_BAN_GHI", "sum"), PHUONG_PHAP=("PHUONG_PHAP", lambda x: " | ".join(dict.fromkeys(x))))


def _table_columns(con, table):
    return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]


def _py(v):
    if v is None:
        return None
    if isinstance(v, float) and np.isnan(v):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, (np.bool_,)):
        return int(v)
    if v is pd.NA:
        return None
    return v


def write_sqlite(ds: dict, target: Path, min_rows: dict | None = None) -> dict:
    tmp = target.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    con = connect(tmp, create=True)
    con.executescript(SCHEMA_SQLITE.read_text(encoding="utf-8"))
    con.execute("PRAGMA foreign_keys = ON")
    counts = {}
    for t in PG_ORDER:
        df = ds.get(t)
        cols = _table_columns(con, t)
        if df is None:
            raise KeyError(f"Bộ dữ liệu thiếu bảng {t}")
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise KeyError(f"{t}: thiếu cột {missing}")
        data = [tuple(_py(v) for v in row) for row in df[cols].itertuples(index=False, name=None)]
        con.executemany(f"INSERT INTO {t} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", data)
        counts[t] = len(data)
    con.commit()
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    ic = con.execute("PRAGMA integrity_check").fetchone()[0]
    if fk or ic != "ok":
        con.close()
        raise RuntimeError(f"CSDL lỗi: foreign_key_check={fk[:5]} integrity={ic}")
    for t in CORE_TABLES:
        if counts[t] < (min_rows or {}).get(t, 1):
            con.close()
            raise RuntimeError(f"Bảng {t} có {counts[t]} dòng – từ chối thay CSDL đang dùng")
    con.execute("ANALYZE")
    con.commit()
    con.execute("VACUUM")
    con.close()
    tmp.replace(target)
    log.info("Đã ghi %s (%.1f MB)", rel(target), target.stat().st_size / 1e6)
    return counts


def export_csv(db: Path, outdir: Path):
    outdir.mkdir(parents=True, exist_ok=True)
    con = connect(db)
    for t in PG_ORDER:
        df = pd.read_sql_query(f"SELECT * FROM {t} ORDER BY 1, 2" if t not in ("THONG_TIN_BO_DU_LIEU",) else f"SELECT * FROM {t} ORDER BY 1", con)
        for _, name, typ, *_ in con.execute(f"PRAGMA table_info({t})"):
            if typ.upper() == "INTEGER" and df[name].dtype.kind == "f":
                df[name] = df[name].astype("Int64")      # giữ số nguyên khi cột có NULL (tương thích COPY PostgreSQL)
        df.to_csv(outdir / f"{t}.csv", index=False, encoding="utf-8", lineterminator="\n")
    con.close()


def sqlite_to_pg_schema() -> str:
    src = SCHEMA_SQLITE.read_text(encoding="utf-8")
    stmts = {}
    for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\)( WITHOUT ROWID)?;", src, re.S):
        body = m.group(2)
        body = re.sub(r"\bREAL\b", "DOUBLE PRECISION", body)
        body = body.replace("CHECK (NGAY_CAP_NHAT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T*')", "CHECK (NGAY_CAP_NHAT ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T')")
        body = re.sub(r"DA_KIEM_CHUNG\s+INTEGER NOT NULL CHECK \(DA_KIEM_CHUNG IN \(0, 1\)\)", "DA_KIEM_CHUNG   BOOLEAN NOT NULL", body)
        stmts[m.group(1)] = f"CREATE TABLE {m.group(1)} ({body}\n);"
    idx = re.findall(r"(CREATE INDEX .*?;)", src)
    head = ("-- Lược đồ PostgreSQL sinh tự động từ schema_sqlite.sql bởi scripts/build_database.py\n"
            "-- Khác biệt: REAL→DOUBLE PRECISION, DA_KIEM_CHUNG→BOOLEAN, CHECK GLOB→regex, bỏ WITHOUT ROWID,\n"
            "-- thứ tự bảng sắp theo phụ thuộc khóa ngoại. Giờ dịch vụ có thể > 24:00:00 nên GIO_* giữ kiểu TEXT\n"
            "-- kèm cột giây (GIAY_*). NGAY_CAP_NHAT giữ TEXT ISO-8601 để tương thích tệp CSV.\n"
            "BEGIN;\n" + "\n".join(f"DROP TABLE IF EXISTS {t} CASCADE;" for t in reversed(PG_ORDER)) + "\n\n")
    return head + "\n\n".join(stmts[t] for t in PG_ORDER) + "\n\n" + "\n".join(idx) + "\nCOMMIT;\n"


def pg_seed(csv_dir: Path) -> str:
    lines = ["-- Nạp dữ liệu vào PostgreSQL. Chạy từ THƯ MỤC GỐC repo:",
             "--   psql -d <db> -f database/schema_postgresql.sql",
             f"--   psql -d <db> -f database/{'seed_postgresql.sql' if csv_dir == PROCESSED else 'seed_postgresql_mo_phong.sql'}",
             "\\set ON_ERROR_STOP on", "BEGIN;"]
    for t in PG_ORDER:
        cols = pd.read_csv(csv_dir / f"{t}.csv", nrows=0).columns.tolist()
        lines.append(f"\\copy {t} ({', '.join(cols)}) FROM '{rel(csv_dir / (t + '.csv'))}' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')")
    lines.append("COMMIT;")
    lines.append("ANALYZE;")
    return "\n".join(lines) + "\n"


def run(mode: str = "real"):
    if mode == "real":
        with open(INTERIM / "dataset_real.pkl", "rb") as f:
            ds = pickle.load(f)
        target, csv_dir, seed_name, prov_mode = DB_REAL, PROCESSED, "seed_postgresql.sql", "THUC"
    else:
        from common import DB_SYNTHETIC, SYNTHETIC
        with open(INTERIM / "dataset_synthetic.pkl", "rb") as f:
            ds = pickle.load(f)
        target, csv_dir, seed_name, prov_mode = DB_SYNTHETIC, SYNTHETIC, "seed_postgresql_mo_phong.sql", "MO_PHONG"
    ds["NGUON_GOC_TRUONG"] = provenance(ds, prov_mode)
    ds["THONG_TIN_BO_DU_LIEU"] = pd.DataFrame(list(ds.get("_info", {}).items()) + [("SCHEMA_VERSION", SCHEMA_VERSION)],
                                              columns=["KHOA", "GIA_TRI"]).drop_duplicates("KHOA", keep="last")
    counts = write_sqlite(ds, target)
    export_csv(target, csv_dir)
    SCHEMA_PG.write_text(sqlite_to_pg_schema(), encoding="utf-8")
    (DATABASE / seed_name).write_text(pg_seed(csv_dir), encoding="utf-8")
    return counts


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["real", "synthetic"], default="real")
    a = ap.parse_args()
    print(run(a.mode))
