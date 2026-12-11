"""Tiện ích dùng chung cho pipeline dữ liệu xe buýt Hà Nội (IT4341 – Nhóm 4)."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
SYNTHETIC = DATA / "synthetic"
METADATA = DATA / "metadata"
GEOJSON = DATA / "geojson"
DEMO = DATA / "demo"
DATABASE = ROOT / "database"
REPORTS = ROOT / "reports"
CONFIG = ROOT / "config"

DB_REAL = DATABASE / "xe_buyt_ha_noi.sqlite3"
DB_SYNTHETIC = DATABASE / "xe_buyt_ha_noi_mo_phong.sqlite3"

# Trạng thái nguồn gốc ở mức trường
DA_XAC_MINH = "DA_XAC_MINH"
TU_NGUON_CONG_KHAI = "TU_NGUON_CONG_KHAI"
UOC_LUONG = "UOC_LUONG"
MO_PHONG = "MO_PHONG"
TRANG_THAI_HOP_LE = (DA_XAC_MINH, TU_NGUON_CONG_KHAI, UOC_LUONG, MO_PHONG)

BAN_KINH_TRAI_DAT_M = 6_371_008.8

CORE_TABLES = [
    "NGUON_DU_LIEU", "TUYEN_DUONG", "DIEM_DUNG", "HUONG_TUYEN", "DIEM_DUNG_THEO_HUONG",
    "LICH_HOAT_DONG", "THOI_GIAN_CHANG", "BANG_GIA_VE", "KET_NOI_DI_BO",
]
SUPPLEMENTARY_TABLES = [
    "THONG_TIN_BO_DU_LIEU", "KHUNG_GIO", "LICH_DICH_VU", "NGOAI_LE_LICH", "CHUYEN_XE",
    "GIO_DUNG_CHUYEN", "DIEM_DUNG_CHI_TIET", "GIA_VE_CHI_TIET", "GIA_VE_TOAN_MANG",
    "PHAM_VI_TUYEN", "BAN_DO_MA", "NGUON_GOC_TRUONG",
]
ALL_TABLES = CORE_TABLES + SUPPLEMENTARY_TABLES


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(logging.Formatter("%(asctime)s [%(name)s] %(levelname)s: %(message)s", "%H:%M:%S"))
        logger.addHandler(h)
        logger.setLevel(logging.INFO)
    return logger


def load_yaml(name: str) -> dict:
    with open(CONFIG / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def write_json(path: Path, obj, indent=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent, default=_json_default)
        f.write("\n")
    tmp.replace(path)


def read_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o.relative_to(ROOT)) if o.is_absolute() and ROOT in o.parents else str(o)
    raise TypeError(f"Không tuần tự hóa được {type(o)}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def rel(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------- thời gian
def hms_to_seconds(s: str) -> int:
    """'25:10:05' -> 90605. Hỗ trợ giờ GTFS vượt 24:00:00 (không cắt bớt)."""
    h, m, x = s.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + int(x)


def seconds_to_hms(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


# ---------------------------------------------------------------- hình học
def haversine_m(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * BAN_KINH_TRAI_DAT_M * np.arcsin(np.sqrt(a))


class LocalProjection:
    """Phép chiếu phẳng xích đạo-tương đương quanh Hà Nội (sai số < 0,1% trong bán kính 60 km).
    Dùng cho phép toán hình học đơn giản (khoảng cách tới biên, cắt đường)."""

    def __init__(self, lat0=21.03, lon0=105.85):
        self.lat0, self.lon0 = lat0, lon0
        self.kx = math.cos(math.radians(lat0)) * math.pi / 180 * BAN_KINH_TRAI_DAT_M
        self.ky = math.pi / 180 * BAN_KINH_TRAI_DAT_M

    def fwd(self, lat, lon):
        return (np.asarray(lon) - self.lon0) * self.kx, (np.asarray(lat) - self.lat0) * self.ky

    def inv(self, x, y):
        return np.asarray(y) / self.ky + self.lat0, np.asarray(x) / self.kx + self.lon0


# ---------------------------------------------------------------- CSDL
def connect(path: Path, create: bool = False) -> sqlite3.Connection:
    """Mở kết nối SQLite và LUÔN bật khóa ngoại. Mặc định KHÔNG tạo tệp mới (tránh sinh CSDL rỗng ngoài ý muốn)."""
    path = Path(path)
    if create:
        con = sqlite3.connect(str(path))
    else:
        if not path.exists():
            raise FileNotFoundError(f"Không có CSDL {path}")
        con = sqlite3.connect(f"file:{path}?mode=rw", uri=True)
    con.execute("PRAGMA foreign_keys = ON")
    assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    return con
