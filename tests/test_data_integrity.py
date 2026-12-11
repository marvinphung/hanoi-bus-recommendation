"""Kiểm thử tính nhất quán dữ liệu & sản phẩm xuất (CSV, GeoJSON, metadata)."""
import json

import pandas as pd
import pytest

from common import CORE_TABLES, DB_REAL, DB_SYNTHETIC, GEOJSON, METADATA, PROCESSED, SYNTHETIC, connect
import validate_data
from markers import needs_real, needs_synth


@pytest.mark.parametrize("db,mode", [pytest.param(DB_REAL, "real", marks=needs_real), pytest.param(DB_SYNTHETIC, "synthetic", marks=needs_synth)])
def test_no_hard_failures(db, mode, monkeypatch, tmp_path):
    monkeypatch.setattr(validate_data, "REPORTS", tmp_path)
    res = validate_data.run(db, mode)
    fails = [r for r in res["ket_qua"] if r["ket_qua"] == "FAIL"]
    assert not fails, fails


@pytest.mark.parametrize("db,csv_dir", [pytest.param(DB_REAL, PROCESSED, marks=needs_real), pytest.param(DB_SYNTHETIC, SYNTHETIC, marks=needs_synth)])
def test_csv_matches_db(db, csv_dir):
    con = connect(db)
    for t in CORE_TABLES:
        df = pd.read_csv(csv_dir / f"{t}.csv", encoding="utf-8", low_memory=False)
        assert len(df) == con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0], t
    txt = (csv_dir / "DIEM_DUNG.csv").read_text(encoding="utf-8")
    assert any(ch in txt for ch in "Đđươạảấầẩẫậắằẳẵặẹẻẽếềểễệ")


@needs_real
def test_geojson_unclipped_and_wgs84():
    con = connect(DB_REAL)
    gj = json.loads((GEOJSON / "tuyen_duong.geojson").read_text(encoding="utf-8"))
    n = dict(con.execute("SELECT MA_HUONG, SO_DIEM_DUNG FROM HUONG_TUYEN"))
    assert len(gj["features"]) == len(n)
    for f in gj["features"]:
        assert len(f["geometry"]["coordinates"]) == n[f["properties"]["MA_HUONG"]]
        assert f["properties"]["DA_CAT_THEO_RANH_GIOI"] == 0 and f["properties"]["LOAI_HINH_HOC"].startswith("XAP_XI")
        lon, lat = f["geometry"]["coordinates"][0]
        assert 105 < lon < 107 and 20 < lat < 22
    pts = json.loads((GEOJSON / "diem_dung.geojson").read_text(encoding="utf-8"))
    assert len(pts["features"]) == con.execute("SELECT COUNT(*) FROM DIEM_DUNG").fetchone()[0]
    poly = json.loads((GEOJSON / "ranh_gioi_vanh_dai_3.geojson").read_text(encoding="utf-8"))
    assert poly["features"][0]["geometry"]["type"] == "Polygon"


@needs_real
def test_estimates_are_labelled():
    con = connect(DB_REAL)
    for t in ("LICH_HOAT_DONG", "THOI_GIAN_CHANG", "KET_NOI_DI_BO", "BANG_GIA_VE"):
        st = {r[0] for r in con.execute(f"SELECT DISTINCT TRANG_THAI FROM {t}")}
        assert st <= {"DA_XAC_MINH", "TU_NGUON_CONG_KHAI", "UOC_LUONG"}, t
    # ước lượng giá vé lượt không bị gắn nhãn 'đã xác minh'
    assert con.execute("SELECT COUNT(*) FROM BANG_GIA_VE WHERE PHAM_VI_TINH='MOI_LUOT_LEN_XE' AND TRANG_THAI='DA_XAC_MINH'").fetchone()[0] == 0
    # thời gian chặng 0 phút của nguồn được thay bằng ước lượng nhưng vẫn giữ giá trị gốc
    audit = pd.read_csv(METADATA/"real/kiem_tra_chang.csv")
    ids = set(audit[audit.THOI_GIAN_NGUON_PHUT<=0].MA_CHANG)
    assert ids and ids <= {r[0] for r in con.execute("SELECT MA_CHANG FROM THOI_GIAN_CHANG WHERE TRANG_THAI='UOC_LUONG'")}


@needs_real
def test_walking_time_formula():
    con = connect(DB_REAL)
    bad = con.execute("SELECT COUNT(*) FROM KET_NOI_DI_BO WHERE ABS(THOI_GIAN_GIAY - KHOANG_CACH_MET/1.33) > 0.11").fetchone()[0]
    assert bad == 0


@needs_real
def test_metadata_files_present():
    for f in ("sources.json", "provenance.csv", "id_mapping.csv", "assumptions.json", "scope_audit.csv", "dataset_manifest.json"):
        assert (METADATA / f).exists(), f
    man = json.loads((METADATA / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert man["csdl_demo_mac_dinh"].endswith("xe_buyt_ha_noi.sqlite3")
    con = connect(DB_REAL)
    assert man["bo_du_lieu"]["thuc_lai"]["so_dong"]["TUYEN_DUONG"] == con.execute("SELECT COUNT(*) FROM TUYEN_DUONG").fetchone()[0]
