import json,tempfile
from pathlib import Path
from contextlib import contextmanager

@contextmanager
def zoom_browser(pw):
 with tempfile.TemporaryDirectory() as tmp:
  ext=Path(tmp)/'zoom';ext.mkdir()
  (ext/'manifest.json').write_text(json.dumps(dict(manifest_version=3,name='Report zoom',version='1.0',permissions=['tabs'],background={'service_worker':'worker.js'})))
  (ext/'worker.js').write_text('chrome.runtime.onInstalled.addListener(()=>{});')
  ctx=pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),channel='chromium',executable_path=__import__('os').getenv('CHROMIUM_BIN'),headless=True,no_viewport=True,locale='vi-VN',args=['--window-size=2160,1680',f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
  try:
   sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker',timeout=10000)
   page=ctx.pages[0]
   def zoom():
    measure="()=>[innerWidth,innerHeight,devicePixelRatio,document.querySelector('#searchBtn').getBoundingClientRect().height*devicePixelRatio]"
    before=page.evaluate(measure)
    level=sw.evaluate('''async()=>{const [t]=await chrome.tabs.query({active:true});await chrome.tabs.setZoom(t.id,1.5);return await chrome.tabs.getZoom(t.id)}''')
    page.wait_for_timeout(600)
    after=page.evaluate(measure)
    print(before,level,after,flush=True)
    assert level==1.5 and abs(before[0]/after[0]-1.5)<.02 and abs(after[3]/before[3]-1.5)<.05
    return dict(zoom=level,before=before,after=after,fields=['width','height','dpr','button_px'])
   yield page,zoom
  finally:ctx.close()
if __name__=='__main__':
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw,zoom_browser(pw) as (page,zoom):
  page.goto('http://localhost:8000/')
  zoom()
