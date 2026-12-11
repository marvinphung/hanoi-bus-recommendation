"""Từ gốc dự án, chạy với đối số before hoặc after khi máy chủ sẵn sàng."""
import json,hashlib,sys
from pathlib import Path
from urllib.request import urlopen,Request
out=Path(__file__).parent
def read(f):return json.loads(Path(f).read_text())
url='http://localhost:8000/api/'
data={'graph':json.load(urlopen(url+'health'))['thong_ke'],'cases':{}}
for c in read('data/demo/test_scenarios.json')['kich_ban']+[read('data/demo/hust_uet.json')]:
 p={k:[c[k]['vi_do'],c[k]['kinh_do']] for k in ['diem_di','diem_den']}
 p.update(gio=c['gio_khoi_hanh_du_kien'][:5],trong_so=[40,20,25,15],di_bo=1600,ban_kinh=600,chuyen_tuyen=2,thoi_gian=180,ngan_sach=35000,che_do='lai')
 for mode in [False,True]:
  p['loc_pareto']=mode
  j=json.load(urlopen(Request(url+'search',json.dumps(p).encode(),{'Content-Type':'application/json'}),timeout=90))
  a=[[v[k] for k in ['id_hanh_trinh','tuyen','T','N','D','C','q','hang']] for v in j['phuong_an']]
  key=c['ma_kich_ban']+str(mode)
  data['cases'][key]=dict(count=len(a),first=a[:1],sha256=hashlib.sha256(json.dumps(a).encode()).hexdigest())
  print(key,len(a),flush=True)
(out/(sys.argv[1]+'.json')).write_text(json.dumps(data,indent=2))
if sys.argv[1]!='before':assert read(out/'before.json')==data
