"""Hợp đồng tìm đường và các tùy chọn của giao diện hành khách."""
from pathlib import Path
import inspect
import json
import pytest

from demo import may_chu
from demo.dinh_tuyen import DoThi

ROOT = Path(__file__).resolve().parents[1]


def test_passenger_controls_match_search_contract():
    html = (ROOT / 'demo/static/index.html').read_text()
    js = (ROOT / 'demo/static/app.js').read_text()
    assert 'id="disable"' not in html and 'id="disabled"' not in html
    assert 'vo_hieu' not in js and 'tuyen_ngung' not in js
    assert 'data-w="90,2,4,4">Ưu tiên thời gian' in html
    assert 'data-w="10,5,10,75">Ưu tiên chi phí' in html
    for control in ('time','schedule','serviceDate','paretoToggle','walk','fare','duration','radius','transfer'):
        assert f'id="{control}"' in html
    scenarios = json.loads((ROOT / 'data/demo/test_scenarios.json').read_text())
    assert not any('VO_HIEU_HOA_TUYEN' in s['loai'] for s in scenarios['kich_ban'])


@pytest.mark.parametrize('stream', [False, True])
def test_removed_route_override_is_rejected(stream):
    assert 'vo_hieu' not in inspect.signature(DoThi._tim).parameters
    events=[]
    request=dict(diem_di=[21.005527,105.84354],diem_den=[21.03826,105.78270],
                 loc_pareto=False,vo_hieu=[1])
    with pytest.raises(ValueError, match='không được hỗ trợ'):
        may_chu.tim_kiem(request,events.append if stream else None)
    assert not events
