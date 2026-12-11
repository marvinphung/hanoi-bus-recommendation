"""Xác minh công tắc Pareto bằng Chrome, lưu ảnh riêng cho lần nâng cấp."""
import csv
import io
import json
import re

from playwright.sync_api import expect, sync_playwright

from qa.benchmark_journey_diversity import OUT

DEST=OUT/'screenshots'


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        chrome=pw.chromium.launch(channel='chrome')
        page=chrome.new_page(viewport={'width':1440,'height':1320},locale='vi-VN')
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('response',lambda r:errors.append(r.url) if r.status>=400 and r.url.startswith('http://localhost:8000') else None)
        def stream(action):
            with page.expect_response(lambda r:r.url.endswith('/api/search-stream')) as matched:
                action()
            res=matched.value
            assert res.ok
            lines=[json.loads(x) for x in res.text().splitlines()]
            assert lines[-1]['loai']=='ket_qua'
            expect(page.locator('#searchBtn')).to_be_enabled()
            return lines[-1]['du_lieu'],res.request.post_data_json

        off,p=stream(lambda:page.goto('http://localhost:8000/?kich_ban=HUST_UET'))
        assert p['loc_pareto'] is False
        assert p['gio']=='07:30' and p['diem_den']==[21.03826,105.7827]
        expect(page.locator('#paretoMode')).to_contain_text('Tắt')
        expect(page.locator('#resultList .result')).to_have_count(off['so_hien_thi_ban_dau'])
        page.wait_for_function("document.querySelectorAll('.leaflet-tile-loaded').length >= 8 || document.querySelector('#mapMode').dataset.mode === 'offline'")
        page.wait_for_function("!Object.values(passengerMap._layers).some(l => l instanceof L.TileLayer && l.isLoading())")
        page.screenshot(path=DEST/'01-hanh-khach-tat.png')
        original_id=off['phuong_an'][0]['id_hanh_trinh']

        def workflow(label,mode,shot_index):
            page.locator('#tabFlow').click()
            expect(page.locator('.flowNode')).to_have_count(8)
            expect(page.locator('[data-node=pareto]')).to_have_class(
                re.compile('done' if mode else 'skipped'))
            page.locator('[data-node=hop_le]').click()
            expect(page.locator('#inspectBody')).to_contain_text('Chuỗi tuyến phân biệt')
            page.locator('[data-node=pareto]').click()
            expect(page.locator('#inspectBody')).to_contain_text('Đưa vào TOPSIS')
            page.screenshot(path=DEST/f'{shot_index}-workflow-{label}.png')
            page.locator('[data-node=topsis]').click()
            expect(page.locator('#inspectBody')).to_contain_text('Ma trận chuẩn hóa')
            expect(page.locator('#inspectBody')).to_contain_text('Vị trí hiển thị')
            page.locator('#inspectTitle').scroll_into_view_if_needed()
            page.screenshot(path=DEST/f'{shot_index}-topsis-{label}.png')

        workflow('tat',False,'03')
        page.locator('#tabUser').click()
        on,p2=stream(lambda:page.locator('#paretoToggle').check())
        assert {k:v for k,v in p2.items() if k not in ('loc_pareto','tai_su_dung')}=={k:v for k,v in p.items() if k not in ('loc_pareto','tai_su_dung')}
        assert on['thong_ke']['dung_lai_ung_vien'] and len(on['phuong_an'])<len(off['phuong_an'])
        selected_on=page.evaluate('results[selected].id_hanh_trinh')
        assert selected_on==(original_id if original_id in {r['id_hanh_trinh'] for r in on['phuong_an']} else on['phuong_an'][0]['id_hanh_trinh'])
        expect(page.locator('#paretoMode')).to_contain_text('Bật')
        page.screenshot(path=DEST/'02-hanh-khach-bat.png')
        workflow('bat',True,'04')
        with page.expect_download() as exported:
            page.locator('#export').click()
        csv_rows=list(csv.DictReader(io.StringIO(exported.value.path().read_text(encoding='utf-8-sig'))))
        assert len(csv_rows)==len(on['phuong_an']) and all(r['LocPareto']=='Bật' for r in csv_rows)
        page.locator('#tabDb').click()
        expect(page.locator('#erd')).to_be_visible()
        page.wait_for_function('dbGraph?.nodes().length===12 && dbGraph.edges().length===dbInfo.relationships')
        page.locator('#tabUser').click()
        assert page.evaluate('results[selected].id_hanh_trinh')==selected_on
        off_again,_=stream(lambda:page.locator('#paretoToggle').uncheck())
        assert off_again['thong_ke']['dung_lai_ung_vien']
        assert [r['id_hanh_trinh'] for r in off_again['phuong_an']]==[r['id_hanh_trinh'] for r in off['phuong_an']]
        page.locator('#moreResults').click()
        expect(page.locator('#resultList .result')).to_have_count(len(off['phuong_an']))
        ids_on={r['id_hanh_trinh'] for r in on['phuong_an']}
        dominated=next(r for r in off_again['phuong_an'] if r['id_hanh_trinh'] not in ids_on)
        page.locator(f'.result[data-idx="{dominated["hang"]-1}"]').click()
        assert page.evaluate('results[selected].id_hanh_trinh')==dominated['id_hanh_trinh']
        on_again,_=stream(lambda:page.locator('#paretoToggle').check())
        assert page.evaluate('results[selected].id_hanh_trinh')==on_again['phuong_an'][0]['id_hanh_trinh']
        assert not errors,errors
        print(f'Chrome PASS: Pareto tắt {len(off["phuong_an"])}, bật {len(on["phuong_an"])}; CSV, 8 nút, ERD và trạng thái được xác minh.')


if __name__=='__main__':
    main()
