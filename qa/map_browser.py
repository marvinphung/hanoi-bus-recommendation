"""Chạy Chrome thật qua localhost của container và lưu bằng chứng nâng cấp."""
from pathlib import Path
import json
import urllib.error
import urllib.parse
import urllib.request

from playwright.sync_api import expect, sync_playwright

URL='http://localhost:8000'
REPORTS=Path('reports')
ERRORS=[]


def shot(page,area,name):
    path=REPORTS/area/'screenshots'/f'{name}.png'
    path.parent.mkdir(exist_ok=True,parents=True)
    page.screenshot(path=str(path),animations='disabled')


def api(path,status=200):
    try:
        with urllib.request.urlopen(URL+path,timeout=12) as response:
            assert response.status==status
            return json.load(response)
    except urllib.error.HTTPError as error:
        assert error.code==status,(path,status,error.code)
        return json.load(error)


def browser_test():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        page=browser.new_page(viewport={'width':1440,'height':960})
        page.on('pageerror',lambda e:ERRORS.append(str(e)))
        page.on('response',lambda r:ERRORS.append((r.status,r.url)) if r.status>=400 and r.url.startswith(URL) and not '/api/geocode?' in r.url else None)
        el=lambda key:page.locator('#'+key)

        def stream(action):
            with page.expect_response(lambda r:r.url.endswith('/api/search-stream')) as captured:
                action()
            r=captured.value
            assert r.ok
            events=[json.loads(x) for x in r.text().splitlines()]
            assert events[-1]['loai']=='ket_qua',events[-1]
            expect(el('searchBtn')).to_be_enabled()
            return events[-1]['du_lieu']['phuong_an'],events,r.request.post_data_json

        begin=stream(lambda:page.goto(URL))
        assert begin[2]['loc_pareto'] is False and begin[0][0]['tuyen']==['25'] and len(begin[0])>15
        expect(page.locator('.leaflet-tile-loaded').first).to_be_visible(timeout=12000)
        expect(el('mapMode')).to_have_attribute('data-mode','online')
        page.wait_for_function("document.querySelectorAll('.leaflet-tile-loaded').length >= 8")
        expect(el('geometryStatus')).to_contain_text('Khớp đường OSM')
        expect(page.locator('.nav-pin')).to_have_count(2)
        shot(page,'map_upgrade','01-ban-do-ha-noi')
        shot(page,'map_upgrade','02-tuyen-thang')
        zoom=page.evaluate('passengerMap.getZoom()')
        el('zoomIn').click()
        page.wait_for_function('(z) => passengerMap.getZoom() > z', arg=zoom)
        page.wait_for_timeout(350)
        center=page.evaluate('passengerMap.getCenter().toString()')
        map_box=el('map').bounding_box()
        mx,my=map_box['x']+map_box['width']*.65,map_box['y']+map_box['height']*.57
        page.mouse.move(mx,my);page.mouse.down();page.mouse.move(mx+120,my+60,steps=10);page.mouse.up()
        page.wait_for_function('(old) => passengerMap.getCenter().toString() !== old', arg=center)
        el('fit').click()
        page.evaluate("selectedLayer.getLayers().find(l=>l instanceof L.CircleMarker).openPopup()")
        expect(page.locator('.leaflet-popup-content')).to_contain_text('Trạm')
        page.keyboard.press('Escape')

        fast=stream(lambda:page.locator('[data-w="90,2,4,4"]').click())
        assert fast[0][0]['tuyen']==['25'] and len(fast[0])==len(begin[0])
        assert any(x.get('du_lieu',{}).get('tai_su_dung') for x in fast[1] if x.get('nut')=='tim')
        stream(lambda:page.locator('[data-w="40,20,25,15"]').click())
        page.locator('.map-options summary').click()
        el('showAlternatives').check()
        before=page.evaluate("selected")
        el('resultList').locator('.result').nth(1).click()
        assert page.evaluate('selected')!=before
        shot(page,'map_upgrade','04-phuong-an-khac')
        el('showAlternatives').uncheck()
        page.locator('.map-options summary').click()
        page.locator('details.advanced').nth(1).locator('summary').click()

        def scenario(key):
            el('scenario').select_option(key)
            return stream(el('searchBtn').click)

        transfer=scenario('KB14')
        assert transfer[0][0]['tuyen']==['24','50'] and transfer[0][0]['N']==1
        shot(page,'map_upgrade','03-chuyen-tuyen')
        expect(el('journey')).to_contain_text('Lên tuyến')
        el('journey').locator('.trip-step').nth(1).click()
        el('journey').scroll_into_view_if_needed()
        shot(page,'map_upgrade','06-chi-duong')
        normal=scenario('KB01')
        assert normal[0][0]['tuyen']==['21B']
        expect(page.locator('#disable, #disabled')).to_have_count(0)
        assert stream(el('searchBtn').click)[0]==normal[0]
        assert not scenario('KB11')[0]
        assert not scenario('KB08')[0]
        scenario('KB02')
        page.locator('details.advanced').first.locator('summary').click()
        el('w0').focus();page.keyboard.press('End')
        custom=stream(el('searchBtn').click)
        assert custom[2]['trong_so'][0]==100
        stream(lambda:page.locator('[data-w="40,20,25,15"]').click())

        el('originQuery').fill('bach khoa')
        expect(el('originMatches')).to_contain_text('Đại học Bách khoa Hà Nội')
        shot(page,'map_upgrade','05-goi-y-dia-diem')
        el('originMatches').get_by_role('button',name='Đại học Bách khoa Hà Nội',exact=False).first.click()
        el('destinationQuery').fill('khongtontaiqzzx')
        expect(el('destinationMatches')).to_contain_text('Không có kết quả cục bộ')
        el('destinationQuery').fill('144 Xuân Thủy Hà Nội')
        with page.expect_response(lambda r:'/api/geocode?' in r.url,timeout=10000) as check:
            el('destinationMatches').get_by_role('button',name='Tìm địa chỉ trực tuyến',exact=False).click()
        response=check.value
        if response.ok:
            print('Photon LIVE',response.status,response.json(),flush=True)
        else:
            assert response.status==503
            expect(el('destinationMatches')).to_contain_text('không khả dụng',ignore_case=True)
            print('Photon LIVE',response.status,response.json(),flush=True)
        el('destinationQuery').fill('giap bat')
        el('destinationMatches').get_by_role('button',name='Bến xe Giáp Bát',exact=False).first.click()
        el('pickO').click()
        el('map').click(position={'x':500,'y':420})
        assert el('origin').input_value()=='CUSTOM_o'
        el('swap').click()
        assert el('destination').input_value()=='CUSTOM_d'
        scenario('KB02')
        pin=page.locator('.nav-pin').first
        old=el('originQuery').input_value()
        box=pin.bounding_box()
        page.mouse.move(box['x']+14,box['y']+14);page.mouse.down()
        page.mouse.move(box['x']+47,box['y']+24,steps=10);page.mouse.up()
        assert el('originQuery').input_value()!=old
        scenario('KB02')

        el('tabFlow').click()
        assert page.url.endswith('/workflow')
        for node in ('vao','csdl','tram','tim','hop_le','pareto','topsis','ra'):
            page.locator(f'.flowNode[data-node="{node}"]').click()
            expect(el('inspectBody')).not_to_be_empty()
        page.locator('.flowNode[data-node="topsis"]').click()
        expect(el('inspectBody')).to_contain_text('Ma trận chuẩn hóa')
        shot(page,'map_upgrade','07-workflow')
        el('tabUser').click()
        expect(el('resultCount')).to_have_text(f'{len(begin[0])} phương án')

        el('tabDb').click()
        assert page.url.endswith('/database')
        expect(el('erd')).to_be_visible()
        page.wait_for_function('dbGraph?.nodes().length === 14 && dbGraph.edges().length === 26')
        expect(el('erdScope')).to_contain_text('Ẩn 6 quan hệ')
        expect(el('dbTables').locator('button')).to_have_count(14)
        shot(page,'database_explorer','01-erd-nghiep-vu')
        el('erdMode').select_option('all')
        page.wait_for_function('dbGraph?.nodes().length === 21 && dbGraph.edges().length === 32')
        expect(el('dbTables').locator('button')).to_have_count(21)
        expect(el('erdScope')).not_to_contain_text('Ẩn')
        shot(page,'database_explorer','02-erd-day-du')
        el('dbTableSearch').fill('HUONG_TUYEN')
        table_btn=lambda name:el('dbTables').locator(f'[data-table="{name}"]')
        table_btn('HUONG_TUYEN').click()
        expect(el('dbTableBody')).to_contain_text('204 dòng khớp')
        el('dbNext').click()
        expect(el('dbTableBody')).to_contain_text('Trang 2')
        el('dbTableBody').locator('[data-sort="MA_HUONG"]').click()
        expect(el('dbTableBody')).to_contain_text('MA_HUONG ↑')
        shot(page,'database_explorer','03-du-lieu')
        el('dbTabs').locator('[data-tab="structure"]').click()
        expect(el('dbTableBody')).to_contain_text('Cho phép NULL')
        shot(page,'database_explorer','04-cau-truc')
        el('dbTabs').locator('[data-tab="relations"]').click()
        expect(el('dbTableBody')).to_contain_text('TUYEN_DUONG')
        el('dbTabs').locator('[data-tab="sql"]').click()
        expect(el('dbTableBody')).to_contain_text('CREATE TABLE HUONG_TUYEN')
        el('dbTabs').locator('[data-tab="data"]').click()
        fk=el('dbTableBody').locator('button[title="TUYEN_DUONG"]').first
        fk.click()
        expect(el('dbTableName')).to_have_text('TUYEN_DUONG')
        expect(el('dbTableBody')).to_contain_text('1 dòng khớp')
        shot(page,'database_explorer','05-khoa-ngoai')
        el('dbTableBody').get_by_role('button',name='Mở',exact=True).first.click()
        expect(el('dbDomainMap')).to_be_visible()
        expect(el('dbEntity')).to_contain_text('trạm')
        shot(page,'database_explorer','06-tuyen-tren-ban-do')
        page.reload()
        expect(el('erd')).to_be_visible()
        assert page.url.endswith('/database')
        el('tabUser').click()
        expect(el('resultCount')).to_have_text(f'{len(begin[0])} phương án')
        page.locator('.map-options summary').click()
        el('onlineMap').uncheck()
        expect(el('mapMode')).to_have_attribute('data-mode','offline')
        expect(el('map')).to_contain_text('OpenStreetMap')
        page.locator('.map-options summary').click()
        page.wait_for_timeout(450)
        shot(page,'map_upgrade','09-ngoai-tuyen')

        mobile=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
        mobile.on('pageerror',lambda e:ERRORS.append(str(e)))
        mobile.route('https://tile.openstreetmap.de/**',lambda route:route.abort())
        mobile.goto(URL)
        expect(mobile.locator('#mapMode')).to_have_attribute('data-mode','offline')
        expect(mobile.locator('#resultCount')).to_have_text(f'{len(begin[0])} phương án')
        assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
        mobile.locator('#sheetToggle').click()
        expect(mobile.locator('#sheetContent')).to_be_hidden()
        mobile.locator('#sheetToggle').click()
        expect(mobile.locator('#sheetContent')).to_be_visible()
        shot(mobile,'map_upgrade','08-di-dong')
        assert not ERRORS,ERRORS
        browser.close()


if __name__=='__main__':
    db=api('/api/database/overview')
    assert db['user_tables']==21
    api('/api/database/tables/fake/rows',404)
    api('/api/database/tables/TUYEN_DUONG/rows?size=101',400)
    api('/api/database/tables/TUYEN_DUONG/rows?sort=not_a_column',400)
    malicious=urllib.parse.urlencode({'q':"' OR 1=1 --"})
    assert api('/api/database/tables/TUYEN_DUONG/rows?'+malicious)['total']==0
    browser_test()
    print('PASS: API an toàn và ba giao diện trên Docker qua Chrome thật.')
