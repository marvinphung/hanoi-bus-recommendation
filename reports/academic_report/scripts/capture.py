from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from time import perf_counter
import json
root=Path(__file__).resolve().parents[1]
out=root/'evidence'
def save(key,val):
 (out/(key+'.json')).write_text(json.dumps(val,ensure_ascii=False,indent=1))
import os,base64,io
from PIL import Image
from zoom_browser import zoom_browser
out.mkdir(exist_ok=True)
(root/'figures/demo').mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw,zoom_browser(pw) as (page,zoom):
 errors=[]
 page.on("pageerror",lambda err:errors.append(str(err)))
 page.on("response",lambda r:errors.append((r.url,r.status)) if r.status>=400 else None)
 cdp=page.context.new_cdp_session(page)
 q=page.locator
 manifest={}
 def stream(name,act):
  global current
  current=name
  t=perf_counter()
  with page.expect_response(lambda r:r.url.endswith('/api/search-stream')) as r:act()
  res=r.value
  data=[json.loads(a) for a in res.text().splitlines()]
  ms=(perf_counter()-t)*1000
  assert data[-1]['loai']=='ket_qua'
  expect(q('#searchBtn')).to_be_enabled()
  save(name,dict(request=res.request.post_data_json,trace=data,elapsed_ms=ms))
  j=data[-1]['du_lieu']
  print(name,j['thong_ke'],flush=True)
  return j['phuong_an']
 def shot(name,db=False):
  page.wait_for_timeout(550)
  if page.url.split('?')[0].endswith('/'):
   page.wait_for_function("!Object.values(passengerMap._layers).some(l => l instanceof L.TileLayer && l.isLoading())")
  selectors={'uc03_chuyen_tuyen':'#journey','workflow_tong_the':'.flowCanvas','workflow_tim':'.flowInspector','workflow_topsis':'.flowInspector','workflow_pareto':'.flowInspector','csdl_du_lieu':'#dbTableBody','csdl_cau_truc':'#dbTableBody','pareto_tat':'.trip-sheet','pareto_bat':'.trip-sheet','uc02_chi_thoi_gian':'.trip-sidebar'}
  target=q(selectors[name]) if name in selectors else page
  assert abs(page.evaluate('devicePixelRatio')-1.5)<0.01
  if target!=page:
   target.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
   page.wait_for_timeout(300)
  im=Image.open(io.BytesIO(base64.b64decode(cdp.send('Page.captureScreenshot',{'format':'png','fromSurface':True})['data'])))
  print(name,im.size,flush=True)
  if target!=page:
   b=target.bounding_box()
   ratio=im.width/page.evaluate('innerWidth')
   x,y=b['x'],b['y']
   im=im.crop((max(0,round(x*ratio)),max(0,round(y*ratio)),min(im.width,round((x+b['width'])*ratio)),min(im.height,round((y+b['height'])*ratio))))
  im.save(root/'figures/demo'/(name+'.png'))
  manifest[name]=dict(trace=None if db else current,url=page.url,mode=q('#mapMode').inner_text() if not db else None,selection=page.evaluate('results[selected]?.id_hanh_trinh') if not db else None,requests=dbreq[:] if db else [])
  save('screenshots',manifest)
  print(name,flush=True)
 dbreq=[]
 page.on('response',lambda r:dbreq.append([r.url,r.status]) if '/api/database/' in r.url else None)
 base=stream('initial',lambda:page.goto(os.getenv('DEMO_URL','http://localhost:8000')+'/?kich_ban=HUST_UET'))
 save('zoom',zoom())
 base=stream('balanced',lambda:page.reload())
 assert q('#disable,#disabled').count()==0
 shot('uc01_tim_lo_trinh')
 shot('pareto_tat')
 q('#tabFlow').click()
 window=cdp.send('Browser.getWindowForTarget')['windowId']
 def width(w):
  cdp.send('Browser.setWindowBounds',{'windowId':window,'bounds':{'width':w}})
  page.wait_for_timeout(500)
 width(2600)
 shot('workflow_tong_the')
 assert q('.flowCanvas').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
 width(2600)
 q('[data-node=tim]').click()
 shot('workflow_tim')
 q('#tabUser').click()
 on=stream('pareto',lambda:q('#paretoToggle').check())
 shot('pareto_bat')
 q('#tabFlow').click()
 for node in ['pareto','topsis']:
  q(f'[data-node={node}]').click()
  shot('workflow_'+node)
 q('#tabUser').click()
 q('.result[data-idx="1"]').click()
 q('#journey').evaluate("el=>el.scrollIntoView({block:'start'})")
 shot('uc03_chuyen_tuyen')
 q('#tabDb').click()
 page.wait_for_function('dbGraph?.nodes().length===14 && dbGraph.edges().length===26')
 shot('csdl_erd',True)
 q('#erdMode').select_option('all')
 page.wait_for_function('dbGraph?.nodes().length===21 && dbGraph.edges().length===32')
 shot('csdl_erd_all',True)
 q('#dbTables [data-table="HUONG_TUYEN"]').click()
 expect(q('#dbTableBody')).to_contain_text('204 dòng khớp')
 shot('csdl_du_lieu',True)
 q('#dbTabs [data-tab="structure"]').click()
 expect(q('#dbTableBody')).to_contain_text('Cho phép NULL')
 shot('csdl_cau_truc',True)
 q('#tabUser').click()
 stream('off',lambda:q('#paretoToggle').uncheck())
 for i,name in [(1,'time'),(3,'walk'),(0,'before')]:
  if i==0:
   q('details.advanced summary').first.click()
   for ix,val in enumerate([100,0,0,0]):
    stream('custom'+str(ix),lambda:q('#w'+str(ix)).fill(str(val)))
   q('#weights').evaluate("el=>el.scrollIntoView({block:'start'})")
   shot('uc02_chi_thoi_gian')
   q('details.advanced summary').first.click()
  stream(name,lambda:q('.presets button').nth(i).click())
  q('#paretoMode').evaluate("el=>el.scrollIntoView({block:'center'})")
  if i:shot('uc02_'+name)
 save('browser_errors',errors)
 assert not errors,errors
