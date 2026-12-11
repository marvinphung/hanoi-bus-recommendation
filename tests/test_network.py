"""Kiểm thử kiểm toán liên thông & kịch bản demo (QA dữ liệu – không phải tìm đường)."""
import json

from common import DB_REAL, DEMO, REPORTS
import validate_network
from markers import needs_real


@needs_real
def test_connectivity_real(monkeypatch, tmp_path):
    monkeypatch.setattr(validate_network, "REPORTS", tmp_path)
    monkeypatch.setattr(validate_network, "DEMO", tmp_path)
    out = validate_network.run(DB_REAL, "real")
    s = out["thong_ke"]
    assert s["diem_co_lap"] == 0
    assert s["tplt_manh"]["ty_le_lon_nhat"] >= 0.95
    assert s["huong_bi_tach"] == 0


@needs_real
def test_scenarios_fixture():
    d = json.loads((DEMO / "test_scenarios.json").read_text(encoding="utf-8"))
    ks = d["kich_ban"]
    assert len(ks) >= 10
    for k in ks:
        assert k["kha_thi_theo_thoi_gian"] == "NOT_TESTED"
        assert {"vi_do", "kinh_do", "ten"} <= set(k["diem_di"]) and k["do_chinh_xac_toa_do"].startswith("XAP_XI")
        assert k["qa_lien_thong_tinh"] in {"REACHABLE_STATIC", "NOT_REACHABLE_STATIC", "NO_NEARBY_STOP"}
        assert "diem_so_topsis" not in json.dumps(k) and "hanh_trinh" not in k
    tags = {t for k in ks for t in k["loai"]}
    assert {"NGOAI_GIO_PHUC_VU", "CAT_BIEN_VANH_DAI_3", "NHIEU_GIO_KHOI_HANH"} <= tags


def test_fallback_manifest_points_to_existing_default_db():
    import json
    from common import METADATA, ROOT
    m = json.loads((METADATA / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert (ROOT / m["csdl_demo_mac_dinh"]).exists()
