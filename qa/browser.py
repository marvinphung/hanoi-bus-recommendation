"""Tương tác Chromium thật, chỉ cho phép HTTP nội bộ."""
import csv
import io
import json
import time

from qa.run_acceptance import OUT, dump


def run_browser(port):
    from playwright.sync_api import sync_playwright, expect
    origin=f'http://127.0.0.1:{port}'
    evidence=OUT/'evidence/screenshots'
    results=[]
    urls=[]
    errors=[]
    failed=[]
    base='KB01-lai'

    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--no-sandbox'])
        version=browser.version
        for w,h in [(1440,900),(1280,720),(390,844),(768,1024)]:
            ctx=browser.new_context(viewport=dict(width=w,height=h))
            def route(r):
                urls.append(r.request.url)
                if r.request.url.startswith(origin+'/'):
                    r.continue_()
                else:
                    r.abort()
            ctx.route('**/*',route)
            page=ctx.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
            page.on('response',lambda r:failed.append([r.status,r.url]) if r.status>=400 else None)
            page.on('requestfailed',lambda r:failed.append([r.failure,r.url]))
            mark=time.perf_counter()

            def btn(x):return page.locator('#'+x)
            def capture(name):
                page.screenshot(path=evidence/f'{name}.png',full_page=True)
            def search(button='searchBtn'):
                with page.expect_response(lambda r:r.url.endswith('/api/search-stream')) as resp:
                    btn(button).click()
                res=resp.value
                assert res.status==200
                event=[json.loads(x) for x in res.text().splitlines()][-1]
                assert event['loai']=='ket_qua', event
                expect(btn('searchBtn')).to_be_enabled()
                return event['du_lieu']

            page.goto(origin,wait_until='networkidle')
            expect(btn('searchBtn')).to_be_enabled(timeout=20000)
            expect(btn('resultList').locator('.result').first).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            assert page.locator('#serviceDate').input_value()=='12/06/2018' and 'lịch sử' in page.locator('.historical-note').text_content()
            initial_ms=(time.perf_counter()-mark)*1000
            if w==1440:
                page.locator('details.advanced').nth(1).locator('summary').click()
                btn('scenario').select_option(base.split('-')[0])
                bal=search()
                assert bal['phuong_an']
                capture('passenger-balanced')
                def preference(weights):
                    with page.expect_response(lambda r:r.url.endswith('/api/search-stream')) as resp:
                        page.locator(f'.presets button[data-w="{weights}"]').click()
                    assert resp.value.status==200
                    result=[json.loads(x) for x in resp.value.text().splitlines()][-1]['du_lieu']
                    expect(btn('searchBtn')).to_be_enabled()
                    return result

                btn('scenario').select_option('KB02')
                kb02=search()
                fast=preference('90,2,4,4')
                before=[r['id_hanh_trinh'] for r in kb02['phuong_an']]
                after=[r['id_hanh_trinh'] for r in fast['phuong_an']]
                assert set(before)==set(after) and before!=after
                assert fast['phuong_an'][0]['tuyen']==['25']
                capture('passenger-fastest')
                assert preference('10,5,10,75')['phuong_an']
                btn('scenario').select_option(base.split('-')[0])
                page.locator('.presets button[data-w="10,10,75,5"]').click()
                assert search()['phuong_an']
                btn('scenario').select_option(base.split('-')[0])
                page.locator('details.advanced').first.locator('summary').click()
                for i in range(4):
                    btn(f'w{i}').focus()
                    page.keyboard.press('End' if i==2 else 'Home')
                walk=search()
                assert bal['phuong_an'][0]['tuyen']!=walk['phuong_an'][0]['tuyen']
                assert sorted(tuple(r[k] for k in 'TNDC') for r in bal['phuong_an'])==sorted(tuple(r[k] for k in 'TNDC') for r in walk['phuong_an'])
                capture('passenger-walking')
                for idx,opt in enumerate(walk['phuong_an']):
                    if opt['N']>0:
                        if not page.locator(f'.result[data-idx="{idx}"]').count():
                            btn('moreResults').click()
                        page.locator(f'.result[data-idx="{idx}"]').click()
                        expect(btn('journey')).to_contain_text(opt['tuyen'][0])
                        capture('passenger-transfer')
                        break
                btn('zoomIn').click()
                btn('fit').click()
                btn('tabFlow').click()
                search('runFlow')
                expect(page.locator('.flowNode')).to_have_count(8)
                capture('workflow-overview')
                for node in ('vao','csdl','tram','tim','hop_le','pareto','topsis','ra'):
                    page.locator(f'.flowNode[data-node="{node}"]').click()
                    expect(btn('inspectBody')).not_to_be_empty()
                    if node=='topsis':
                        expect(btn('inspectBody')).to_contain_text('Ma trận chuẩn hóa')
                        capture('workflow-topsis')
                for button,filename in [('exportFlow','browser-workflow.json'),('export','browser-candidates.csv')]:
                    with page.expect_download() as download:
                        btn(button).click()
                    download.value.save_as(OUT/'evidence/workflow'/filename)
                exports=OUT/'evidence/workflow'
                trace=json.loads((exports/'browser-workflow.json').read_bytes())
                assert trace['su_kien'][-1]['loai']=='ket_qua'
                lines=list(csv.reader(io.StringIO((exports/'browser-candidates.csv').read_text(encoding='utf-8-sig'))))
                assert len(lines)==len(trace['su_kien'][-1]['du_lieu']['phuong_an'])+1
                btn('tabUser').click()
                preference('40,20,25,15')
                expect(page.locator('#disable, #disabled')).to_have_count(0)
                btn('scenario').select_option('KB11')
                res=search()
                assert not res['phuong_an']
                capture('passenger-no-service')
                btn('scenario').select_option('KB08')
                assert not search()['phuong_an']
                capture('passenger-no-nearby')
                btn('scenario').select_option('KB02')
                btn('schedule').select_option('nguon')
                src=search()
                assert src['che_do']=='nguon' and not any(x['co_lich_uoc_luong'] for x in src['phuong_an'])
                btn('pickO').click()
                btn('map').click(position={'x':200,'y':200})
                assert btn('origin').input_value()=='CUSTOM_o'
                for i in range(4):
                    btn(f'w{i}').focus()
                    page.keyboard.press('Home')
                btn('searchBtn').click()
                expect(btn('error')).to_contain_text('Trọng số',ignore_case=True)
                assert not btn('resultList').locator('.result').count()
                capture('passenger-error')
                page.locator('.presets button[data-w="40,20,25,15"]').click()
                btn('scenario').select_option('KB02')
                btn('time').fill('09:10')
                btn('transfer').select_option('0')
                btn('walk').fill('500')
                btn('fare').fill('7000')
                adjusted=search()
                assert adjusted['gio']=='09:10'
                assert all(p['N']==0 and p['D']<=500 and p['C']<=7000 for p in adjusted['phuong_an'])
                btn('scenario').select_option('KB02')
                btn('schedule').select_option('lai')
                fault='**/api/search-stream'
                def fail_once(route):
                    route.fulfill(status=200,content_type='application/x-ndjson',
                                  body=json.dumps({'loai':'loi','loi':'Lỗi thử nghiệm'})+'\n')
                page.route(fault,fail_once,times=1)
                btn('searchBtn').click()
                expect(btn('error')).to_contain_text('Lỗi thử nghiệm')
                assert not btn('resultList').locator('.result').count()
                btn('tabFlow').click()
                expect(btn('flowState')).to_contain_text('Lỗi thử nghiệm')
                capture('workflow-error')
                recovered=search('runFlow')
                assert recovered['phuong_an']
                btn('backUser').click()
                btn('sourceInfo').click()
                expect(btn('about')).to_be_visible()
                btn('closeAbout').click()
            else:
                if w==390:
                    capture('mobile-passenger')
                btn('tabFlow').click()
                expect(page.locator('.flowNode')).to_have_count(8)
                search('runFlow')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                if w==390:
                    capture('mobile-workflow')
                page.locator('.flowNode[data-node="ra"]').click()
                expect(btn('inspectBody')).to_contain_text('Đề xuất')
                btn('backUser').click()
                expect(btn('searchBtn')).to_be_visible()
            results.append(dict(width=w,height=h,status='PASS',initial_ms=initial_ms))
            ctx.close()
        browser.close()
    dump('evidence/workflow/BROWSER_RESULTS.json',dict(origin=origin,browser_version=version,results=results,
              errors=errors,failed=failed,urls=sorted(set(urls))))
    assert not errors and not failed,(errors,failed)
    print(f'{len(results)} viewports PASS; Chromium {version}')
