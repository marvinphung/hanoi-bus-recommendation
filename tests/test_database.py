"""Kiểm thử lược đồ & ràng buộc CSDL."""
import sqlite3

import pytest

from common import CORE_TABLES, DB_REAL, DB_SYNTHETIC, connect
from markers import needs_real, needs_synth

SPEC = {
    "TUYEN_DUONG": ["MA_TUYEN", "SO_HIEU_TUYEN", "TEN_TUYEN", "DON_VI_VAN_HANH"],
    "DIEM_DUNG": ["MA_DIEM_DUNG", "TEN_DIEM_DUNG", "VI_DO", "KINH_DO"],
    "HUONG_TUYEN": ["MA_HUONG", "MA_TUYEN", "CHIEU_DI"],
    "DIEM_DUNG_THEO_HUONG": ["MA_HUONG", "THU_TU", "MA_DIEM_DUNG"],
    "LICH_HOAT_DONG": ["MA_LICH", "MA_HUONG", "NGAY_HOAT_DONG", "GIO_BAT_DAU", "GIO_KET_THUC", "GIAN_CACH_PHUT"],
    "THOI_GIAN_CHANG": ["MA_CHANG", "MA_HUONG", "THU_TU_DAU", "THU_TU_CUOI", "KHUNG_GIO", "THOI_GIAN_PHUT"],
    "BANG_GIA_VE": ["MA_GIA_VE", "MA_TUYEN", "LOAI_VE", "SO_TIEN"],
    "KET_NOI_DI_BO": ["MA_KET_NOI", "MA_DIEM_DAU", "MA_DIEM_CUOI", "KHOANG_CACH_MET", "THOI_GIAN_GIAY", "DA_KIEM_CHUNG"],
    "NGUON_DU_LIEU": ["MA_NGUON", "TEN_NGUON", "NGAY_CAP_NHAT", "GIA_DINH"],
}


@pytest.fixture(params=[pytest.param(DB_REAL, marks=needs_real), pytest.param(DB_SYNTHETIC, marks=needs_synth)], ids=["real", "synthetic"])
def con(request):
    c = connect(request.param)
    yield c
    c.rollback()
    c.close()


def test_foreign_keys_enabled_and_clean(con):
    assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_core_tables_and_columns(con):
    for t in CORE_TABLES:
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
        assert cols[:len(SPEC[t])] == SPEC[t], t                 # cột lõi giữ nguyên tên & thứ tự
        assert con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] > 0


def test_types(con):
    types = {(t, r[1]): r[2] for t in CORE_TABLES for r in con.execute(f"PRAGMA table_info({t})")}
    assert types[("DIEM_DUNG", "VI_DO")] == "REAL" and types[("THOI_GIAN_CHANG", "THOI_GIAN_PHUT")] == "REAL"
    assert types[("BANG_GIA_VE", "SO_TIEN")] == "INTEGER" and types[("TUYEN_DUONG", "MA_TUYEN")] == "INTEGER"


def test_composite_keys(con):
    pk = [r[1] for r in sorted(con.execute("PRAGMA table_info(DIEM_DUNG_THEO_HUONG)"), key=lambda r: r[5]) if r[5]]
    assert pk == ["MA_HUONG", "THU_TU"]
    fks = {}
    for r in con.execute("PRAGMA foreign_key_list(THOI_GIAN_CHANG)"):
        fks.setdefault(r[0], []).append((r[2], r[3], r[4]))
    composite = [v for v in fks.values() if len(v) == 2]
    assert sorted(composite) == sorted([[("DIEM_DUNG_THEO_HUONG", "MA_HUONG", "MA_HUONG"), ("DIEM_DUNG_THEO_HUONG", "THU_TU_DAU", "THU_TU")],
                                        [("DIEM_DUNG_THEO_HUONG", "MA_HUONG", "MA_HUONG"), ("DIEM_DUNG_THEO_HUONG", "THU_TU_CUOI", "THU_TU")]])


@pytest.mark.parametrize("sql", [
    "INSERT INTO THOI_GIAN_CHANG (MA_HUONG,THU_TU_DAU,THU_TU_CUOI,KHUNG_GIO,THOI_GIAN_PHUT,TRANG_THAI,PHUONG_PHAP,MA_NGUON) VALUES (1,1,3,'TRUA',1.0,'UOC_LUONG','x',1)",
    "INSERT INTO THOI_GIAN_CHANG (MA_HUONG,THU_TU_DAU,THU_TU_CUOI,KHUNG_GIO,THOI_GIAN_PHUT,TRANG_THAI,PHUONG_PHAP,MA_NGUON) VALUES (1,1,2,'TRUA',0,'UOC_LUONG','x',1)",
    "INSERT INTO THOI_GIAN_CHANG (MA_HUONG,THU_TU_DAU,THU_TU_CUOI,KHUNG_GIO,THOI_GIAN_PHUT,TRANG_THAI,PHUONG_PHAP,MA_NGUON) VALUES (1,9998,9999,'TRUA',1,'UOC_LUONG','x',1)",
    "INSERT INTO KET_NOI_DI_BO (MA_DIEM_DAU,MA_DIEM_CUOI,KHOANG_CACH_MET,THOI_GIAN_GIAY,DA_KIEM_CHUNG,PHUONG_PHAP,TRANG_THAI,MA_NGUON) VALUES (1,1,0,0,0,'x','UOC_LUONG',1)",
    "INSERT INTO BANG_GIA_VE (MA_TUYEN,LOAI_VE,SO_TIEN) VALUES (1,'THU_AM',-1)",
    "INSERT INTO LICH_HOAT_DONG (MA_HUONG,NGAY_HOAT_DONG,GIO_BAT_DAU,GIO_KET_THUC,GIAN_CACH_PHUT,KHUNG_GIO,GIAY_BAT_DAU,GIAY_KET_THUC,SO_CHUYEN,TRANG_THAI,PHUONG_PHAP,MA_NGUON) VALUES (1,'KHONG_CO','05:00:00','06:00:00',10,'SOM',18000,21600,1,'UOC_LUONG','x',1)",
    "INSERT INTO DIEM_DUNG_THEO_HUONG (MA_HUONG,THU_TU,MA_DIEM_DUNG) VALUES (1,1,1)",
    "INSERT INTO DIEM_DUNG (TEN_DIEM_DUNG,VI_DO,KINH_DO,MA_NGUON) VALUES ('x',95,105,1)",
])
def test_constraints_reject_bad_rows(con, sql):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(sql)


@needs_real
@needs_synth
def test_dataset_mode_labelled():
    a = dict(connect(DB_REAL).execute("SELECT KHOA, GIA_TRI FROM THONG_TIN_BO_DU_LIEU").fetchall())
    b = dict(connect(DB_SYNTHETIC).execute("SELECT KHOA, GIA_TRI FROM THONG_TIN_BO_DU_LIEU").fetchall())
    assert a["LA_CSDL_DEMO_MAC_DINH"] == "1" and b["LA_CSDL_DEMO_MAC_DINH"] == "0"
    assert b["CHE_DO_DU_LIEU"] == "MO_PHONG" and a["CHE_DO_DU_LIEU"] != "MO_PHONG"
    assert all(r[0].startswith("MP") for r in connect(DB_SYNTHETIC).execute("SELECT SO_HIEU_TUYEN FROM TUYEN_DUONG"))
    assert not any(r[0].startswith("MP") for r in connect(DB_REAL).execute("SELECT SO_HIEU_TUYEN FROM TUYEN_DUONG"))
