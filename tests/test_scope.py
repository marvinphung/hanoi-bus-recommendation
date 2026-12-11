"""Kiểm thử quy tắc chọn tuyến theo phạm vi (Mục 2) – mọi trường hợp trong bảng ví dụ."""
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Polygon

from common import metadata_dir
import pandas as pd
from common import DB_REAL, DB_SYNTHETIC, connect
from filter_routes_by_scope import ScopeTester, load_polygon
from markers import needs_real, needs_synth

# Hình vuông ~2,2 km quanh (21.03, 105.85) làm đa giác kiểm thử
SQ = Polygon([(105.84, 21.02), (105.86, 21.02), (105.86, 21.04), (105.84, 21.04)])
I = (21.030, 105.850)
O_W, O_E, O_N, O_S = (21.030, 105.820), (21.030, 105.880), (21.060, 105.850), (21.000, 105.850)


@pytest.fixture(scope="module")
def t():
    return ScopeTester(SQ, tol_m=15, band_m=300)


def cls(t, pts):
    lat, lon = np.array(pts).T
    return t.classify_pattern(lat, lon)


@pytest.mark.parametrize("pts,seq", [
    ([I, (21.031, 105.851), (21.032, 105.852)], "I"),
    ([I, O_E], "I→O"),
    ([O_W, I], "O→I"),
    ([O_W, I, O_E], "O→I→O"),
    ([O_W, I, O_N, (21.035, 105.845), O_E], "O→I→O→I→O"),
])
def test_include_cases(t, pts, seq):
    c = cls(t, pts)
    assert c["qualifies"] and c["io_sequence"] == seq
    assert c["evidence"] == "DIEM_DUNG_TRONG_HOAC_TREN_BIEN"


def test_repeated_crossings_counted(t):
    c = cls(t, [O_W, I, O_N, (21.035, 105.845), O_E])
    assert c["n_boundary_transitions"] == 4 and c["n_outside"] == 3


def test_crossing_without_interior_stop(t):
    c = cls(t, [O_W, O_E])                     # O → O nhưng đoạn thẳng cắt qua hình vuông
    assert c["qualifies"] and c["n_inside"] == 0 and c["evidence"] == "HINH_HOC_XAP_XI_CAT_DA_GIAC"


def test_no_intersection_excluded(t):
    c = cls(t, [O_N, (21.06, 105.90)])
    assert not c["qualifies"] and c["evidence"] == "KHONG_GIAO"


def test_boundary_point_counts_as_inside(t):
    c = cls(t, [(21.0400, 105.8500), (21.07, 105.85)])   # điểm đầu nằm đúng trên cạnh Bắc
    assert c["qualifies"] and c["n_boundary"] == 1


@needs_real
def test_one_pattern_qualifies_other_outside_real():
    """Tuyến 64 (dữ liệu thật): 64_1 = O→I→O, 64_2 hoàn toàn ngoài → giữ tuyến với CẢ HAI hướng."""
    con = connect(DB_REAL)
    scope = pd.read_csv(metadata_dir(DB_REAL)/"pham_vi_tuyen.csv",dtype={"SO_HIEU_TUYEN":str})
    record = scope.loc[scope.SO_HIEU_TUYEN=="64"].iloc[0]
    row = (record.TRANG_THAI,record.CHUOI_IO,int(record.MA_TUYEN))
    assert row[0] == "GIU_LAI" and "64_2:O" in row[1]
    dirs = {r[0] for r in con.execute("SELECT MA_HUONG_GOC FROM HUONG_TUYEN WHERE MA_TUYEN=?", (row[2],))}
    assert dirs == {"64_1", "64_2"}


def test_real_polygon_valid_and_documented():
    p = load_polygon()
    assert p is not None and p.is_valid and p.area > 0
    assert p.contains(Polygon([(105.852, 21.028), (105.853, 21.028), (105.853, 21.029)]).centroid)   # Hồ Gươm ở trong


def test_outside_stops_of_kept_routes_retained():
    for db in [d for d in (DB_REAL, DB_SYNTHETIC) if d.exists()]:
        con = connect(db)
        n_out = con.execute("SELECT COUNT(*) FROM DIEM_DUNG WHERE VI_TRI_PHAM_VI='NGOAI'").fetchone()[0]
        assert n_out > 0
        # mọi điểm ngoài đều thuộc một hướng của tuyến được giữ
        orphan = con.execute("""SELECT COUNT(*) FROM DIEM_DUNG c WHERE VI_TRI_PHAM_VI='NGOAI'
                                AND NOT EXISTS (SELECT 1 FROM DIEM_DUNG_THEO_HUONG d WHERE d.MA_DIEM_DUNG=c.MA_DIEM_DUNG)""").fetchone()[0]
        assert orphan == 0


@needs_synth
def test_synthetic_has_multi_crossing_and_excluded_routes():
    scope = pd.read_csv(metadata_dir(DB_SYNTHETIC)/"pham_vi_tuyen.csv")
    assert scope[scope.TRANG_THAI=="GIU_LAI"].SO_LAN_DOI_IO_TOI_DA.max() >= 4
    assert (scope.TRANG_THAI=="LOAI_BO").any()


@needs_real
def test_kept_routes_not_clipped_real():
    """Số điểm của mỗi hướng = số điểm trong feed nguồn (không cắt ở ranh giới)."""
    from import_gtfs import load_or_run
    imp = load_or_run()
    src = dict(zip(imp["base_patterns"].route_id, imp["base_patterns"].stop_ids.map(len)))
    con = connect(DB_REAL)
    for goc, n in con.execute("SELECT MA_HUONG_GOC, SO_DIEM_DUNG FROM HUONG_TUYEN"):
        assert src[goc] == n
