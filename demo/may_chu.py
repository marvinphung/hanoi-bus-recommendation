"""Máy chủ demo cục bộ; chỉ cần Python 3.10+, không cài thư viện ngoài."""
from collections import OrderedDict
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from pathlib import Path
import argparse, json, mimetypes, math, os, signal, threading, time
from . import kham_pha_csdl
from .da_dang import deduplicate, display_order, dominates, eligible
from .tim_dia_diem import geocode, GeocodingUnavailable
from .dinh_tuyen import DoThi, NGAY_DEMO, doc_gio, topsis, GOC

STATIC=Path(__file__).resolve().parent/'static'
G=None; INIT=None; LOCK=threading.Lock()
TRACE_CACHE=OrderedDict()
CANDIDATE_CACHE=OrderedDict()
DIVERSE_LABEL_LIMIT=10

def nap():
    global G,INIT
    G=DoThi(); G.lich_ngay(NGAY_DEMO,'lai')
    TRACE_CACHE.clear()
    CANDIDATE_CACHE.clear()
    raw=json.loads((GOC/'data/demo/test_scenarios.json').read_text(encoding='utf-8'))['kich_ban']
    scenarios=[{k:s[k] for k in ('ma_kich_ban','loai','diem_di','diem_den','gio_khoi_hanh_du_kien')} for s in raw]
    scenarios.append(json.loads((GOC/'data/demo/hust_uet.json').read_text(encoding='utf-8')))
    boundary=json.loads((GOC/'data/geojson/ranh_gioi_vanh_dai_3.geojson').read_text(encoding='utf-8'))
    dataset=json.loads((GOC/'data/metadata/real/thong_tin_bo_du_lieu.json').read_text(encoding='utf-8'))
    INIT={'thong_ke':G.thong_ke,'che_do':dataset,'ngay_demo':NGAY_DEMO.isoformat(),'kich_ban':scenarios, 'diem_dung':[[i,v[0],v[2],v[1]] for i,v in G.diem.items()], 'huong_tuyen':[[h,G.huong[h][0],[[G.diem[s][2],G.diem[s][1]] for s in seq]] for h,seq in G.diem_huong.items()], 'ranh_gioi':boundary}
    print('Đã nạp đồ thị:',G.thong_ke,flush=True)


def tim_kiem(p, gui_su_kien=None):
    moc=time.perf_counter()
    def bao(id,tt,du_lieu):
        if gui_su_kien: gui_su_kien({'loai':'nut','nut':id,'trang_thai':tt,'du_lieu':du_lieu,'ms':round((time.perf_counter()-moc)*1000)})
    fields = {'diem_di', 'diem_den', 'gio', 'chuyen_tuyen', 'di_bo', 'ngan_sach',
              'thoi_gian', 'ban_kinh', 'trong_so', 'che_do', 'loc_pareto', 'tai_su_dung'}
    if not isinstance(p, dict) or p.keys() - fields:
        raise ValueError('Yêu cầu chứa tham số không được hỗ trợ.')
    # Clients omitting the option retain the original response and ranking.
    diverse='loc_pareto' in p
    pareto=p.get('loc_pareto',True)
    if type(pareto) is not bool:
        raise ValueError('loc_pareto phải là giá trị Boolean.')
    bao('vao','running',{})
    def toa_do(key):
        try:
            if not isinstance(p[key], list) or any(type(x) not in (int,float) for x in p[key]): raise ValueError
            lat,lon=map(float,p[key])
        except (KeyError, ValueError, TypeError, OverflowError):raise ValueError('Tọa độ phải gồm [vĩ độ, kinh độ].')
        if not(math.isfinite(lat) and math.isfinite(lon) and 20.4<=lat<=21.7 and 105.2<=lon<=106.4):raise ValueError('Tọa độ nằm ngoài vùng demo Hà Nội.')
        return lat,lon
    def so(key,default,lo,hi):
        try:
            raw=p.get(key,default)
            if type(raw) not in (int,float): raise ValueError
            v=float(raw)
        except (ValueError,TypeError,OverflowError):raise ValueError(f'{key} không hợp lệ.')
        if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'{key} phải trong [{lo}, {hi}].')
        return v
    o,d=toa_do('diem_di'),toa_do('diem_den');t=doc_gio(p.get('gio','07:30'));n=so('chuyen_tuyen',2,0,3)
    if n!=int(n):raise ValueError('Số lần chuyển tuyến phải nguyên.')
    w=p.get('trong_so',[40,20,25,15])
    try:
        if not isinstance(w,list) or any(type(x) not in (int,float) for x in w): raise ValueError
        w=list(map(float,w));topsis([],w)
    except (ValueError,TypeError,OverflowError):raise ValueError('Trọng số không hợp lệ; cần 4 số không âm và tổng > 0.')
    mode=p.get('che_do','lai')
    if mode not in ('lai','nguon'):raise ValueError('Chế độ lịch không hợp lệ.')
    ngan_sach=so('ngan_sach',35000,0,100000)
    if ngan_sach!=int(ngan_sach):raise ValueError('Ngân sách phải là số nguyên VND.')
    args=(o,d,t,NGAY_DEMO,int(n),so('di_bo',1600,0,5000),int(ngan_sach),so('thoi_gian',180,15,360),so('ban_kinh',600,100,1500),mode)
    bao('vao','done',{'diem_di':o,'diem_den':d,'gio_xuat_phat':p.get('gio','07:30'),'ngay_du_lieu':NGAY_DEMO.isoformat(),'chuyen_tuyen_toi_da':int(n),'di_bo_toi_da_met':args[5],'ngan_sach_VND':args[6],'thoi_gian_toi_da_phut':args[7],'ban_kinh_met':args[8],'trong_so_TNDC':w,'che_do_lich':mode,'loc_pareto':pareto})
    s=time.perf_counter()
    with LOCK:
        bao('csdl','running',{'tep':G.tep.name})
        lich=G.lich_ngay(NGAY_DEMO,mode)
        if gui_su_kien: bao('csdl','done',dict(G.thong_ke,tep=G.tep.name,so_huong_co_lich=len(lich),so_chuyen_theo_che_do=sum(len(x.trs) for x in lich.values()),ghi_chu='Đồ thị đã nạp khi khởi động máy chủ; sử dụng lại cho yêu cầu này.'))
        if diverse:
            cached=args in CANDIDATE_CACHE
            if cached:
                CANDIDATE_CACHE.move_to_end(args)
                (ds,tk,msg),events=CANDIDATE_CACHE[args]
                for step,status,details in events:
                    bao(step,status,dict(details,tai_su_dung=True))
            else:
                events=[]
                def track_candidates(step,status,details):
                    events.append((step,status,details))
                    bao(step,status,details)
                ds,tk,msg=G._tim(*args,theo_doi=track_candidates,truoc_pareto=True,gioi_han_nhan=DIVERSE_LABEL_LIMIT)
                CANDIDATE_CACHE[args]=((ds,tk,msg),events)
                if len(CANDIDATE_CACHE)>4:
                    CANDIDATE_CACHE.popitem(last=False)
        elif not gui_su_kien:
            ds,tk,msg=G.tim(*args)
        elif p.get('tai_su_dung') is True and args in TRACE_CACHE:
            TRACE_CACHE.move_to_end(args)
            (ds,tk,msg),events=TRACE_CACHE[args]
            for step,status,details in events:
                bao(step,status,dict(details,tai_su_dung=True))
        else:
            events=[]
            def track(step,status,details):
                events.append((step,status,details))
                bao(step,status,details)
            ds,tk,msg=G._tim(*args,theo_doi=track)
            TRACE_CACHE[args]=((ds,tk,msg),events)
            TRACE_CACHE.move_to_end(args)
            if len(TRACE_CACHE)>4:
                TRACE_CACHE.popitem(last=False)
    if diverse:
        bao('hop_le','running',{'so_sinh':tk['so_ung_vien']+tk.get('so_loai_rang_buoc',0)})
        clean,duplicates=deduplicate(ds)
        rejected=tk.get('so_loai_rang_buoc',0)
        counts=dict(so_sinh=len(ds)+rejected,so_kha_thi=len(ds),so_loai_rang_buoc=rejected,
                    so_trung=duplicates,so_sau_loai_trung=len(clean),
                    so_chuoi_tuyen=len({tuple(j['tuyen']) for j in clean}))
        bao('hop_le','done',counts)
        start=time.perf_counter()
        if pareto:
            bao('pareto','running',{'so_ung_vien':len(clean)})
        ds,front=eligible(clean,pareto)
        pareto_ms=round((time.perf_counter()-start)*1000,3)
        counts.update(so_pareto=len(front),so_bi_troi=len(clean)-len(front),so_vao_topsis=len(ds),
                      so_loai_pareto=len(clean)-len(ds),loc_pareto=pareto)
        tk=dict(tk,**counts,pareto_ms=pareto_ms,dung_lai_ung_vien=cached)
        if gui_su_kien:
            ids={j['id_hanh_trinh'] for j in front}
            def row(j):
                return {k:j[k] for k in ('id_hanh_trinh','tuyen','T','N','D','C')}
            examples=[]
            for j in clean:
                if j['id_hanh_trinh'] not in ids:
                    better=next((a for a in front if dominates(a,j)),None)
                    if better:
                        examples.append({'tot_hon':row(better),'bi_troi':row(j)})
                if len(examples)==4:
                    break
            bao('pareto','done' if pareto else 'skipped',dict(counts,thoi_gian_ms=pareto_ms,
                ly_do='' if pareto else 'Lọc đang tắt. Toàn bộ tập khả thi đã loại trùng được đưa vào TOPSIS.',
                ma_tran_quyet_dinh=[row(j) for j in ds],so_ung_vien=len(clean),
                vi_du_vuot_troi=examples,ma_tran_pareto=[row(j) for j in front]))
    if ds: bao('topsis','running',{'so_phuong_an':len(ds)})
    start=time.perf_counter()
    ranked,cal=topsis(ds,w)
    topsis_ms=round((time.perf_counter()-start)*1000,3)
    display,initial=display_order(ranked,pareto)
    if diverse:
        tk.update(topsis_ms=topsis_ms,so_xep_hang=len(ranked),so_hien_thi_ban_dau=initial)
        positions={rank:i+1 for i,rank in enumerate(display)}
        for j in ranked:
            j['vi_tri_hien_thi']=positions[j['hang']]
    if ds:
        ma_tran=[]
        for pa in ranked:
            row={k:pa[k] for k in ('hang','tuyen','T','N','D','C','ma_tran_co_trong_so','S_tot','S_xau','q')}
            if diverse: row['vi_tri_hien_thi']=pa['vi_tri_hien_thi']
            row['ma_tran_chuan_hoa']=[pa[k]/chuan if chuan else 0. for k,chuan in zip('TNDC',cal['chuan'])]
            ma_tran.append(row)
        bao('topsis','done',dict(cal,ma_tran=ma_tran,cong_thuc='r = m / chuẩn cột; v = w × r; q = S− / (S+ + S−)'))
    else: bao('topsis','skipped',{'ly_do':'Không có phương án để xếp hạng.'})
    presentation={'so_hien_thi_ban_dau':initial,'hang_hien_thi':display[:initial]} if diverse else {}
    bao('ra','done',{**presentation,'so_phuong_an':len(ranked),'de_xuat':{k:ranked[0][k] for k in ('tuyen','T','N','D','C','q','gio_den')} if ranked else None,'thong_bao':msg})
    return {'phuong_an':ranked,**({'loc_pareto':pareto,'thu_tu_hien_thi':display,'so_hien_thi_ban_dau':initial} if diverse else {}),'topsis':cal,'thong_ke':dict(tk,thoi_gian_phan_hoi_ms=round((time.perf_counter()-s)*1000)), 'thong_bao':msg,'ngay_demo':NGAY_DEMO.isoformat(),'gio':p.get('gio','07:30'),'che_do':mode,'gioi_han_nhan':DIVERSE_LABEL_LIMIT if diverse else 5,'canh_bao':'Dữ liệu lịch sử 2018 + ước lượng; Pareto trên tập ứng viên tìm được, không bảo đảm đầy đủ.'}

class Handler(BaseHTTPRequestHandler):
    server_version='HanoiBusDemo/1.0'
    def gui(self,data,status=200,content_type='application/json; charset=utf-8'):
        if isinstance(data,dict):data=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
        self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(data)));self.send_header('X-Content-Type-Options','nosniff'); self.end_headers();self.wfile.write(data)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/api/init':return self.gui(INIT)
        if path=='/api/health':
            assets=all((STATIC/name).is_file() for name in ('index.html','style.css','navigation.css','app.js',
                'navigation-map.js','places.js','street_index.json','database.js','database.css','ban_do_nen.json','route_geometry.json',
                'vendor/leaflet/leaflet.js','vendor/cytoscape/cytoscape.min.js'))
            db=G.tep.is_file()
            ready=assets and db and bool(G.thong_ke['huong'])
            return self.gui({'ok':ready,'version':'2.0','database':db,'routing_graph':bool(G.thong_ke['huong']),
                             'assets':assets,'thong_ke':G.thong_ke},200 if ready else 503)
        if path.startswith('/api/database/'):
            try:
                return self.gui(kham_pha_csdl.handle(G.tep,path.split('/')[3:],parse_qs(urlparse(self.path).query)))
            except LookupError as e:
                return self.gui({'loi':str(e)},404)
            except (ValueError,OverflowError,RecursionError) as e:
                return self.gui({'loi':str(e)},400)
        if path=='/api/map-config':
            return self.gui({'tile_url':os.getenv('HANOIBUS_TILE_URL','https://tile.openstreetmap.de/{z}/{x}/{y}.png'),
                             'tile_attribution':os.getenv('HANOIBUS_TILE_ATTRIBUTION','')})
        if path=='/api/geocode':
            q=parse_qs(urlparse(self.path).query).get('q',[''])[0]
            try:
                return self.gui({'dia_diem':geocode(q)})
            except ValueError as e:
                return self.gui({'loi':str(e)},400)
            except GeocodingUnavailable as e:
                return self.gui({'loi':str(e)},503)
        names=dict.fromkeys(('/','/index.html','/workflow','/database'),'index.html')
        for item in ('style.css','navigation.css','app.js','navigation-map.js','places.js','ban_do_nen.json',
                     'route_geometry.json','street_index.json','database.js','database.css','vendor/cytoscape/cytoscape.min.js','vendor/leaflet/leaflet.js','vendor/leaflet/leaflet.css',
                     'vendor/leaflet/images/layers.png','vendor/leaflet/images/layers-2x.png',
                     'vendor/leaflet/images/marker-icon.png','vendor/leaflet/images/marker-icon-2x.png',
                     'vendor/leaflet/images/marker-shadow.png'):
            names['/'+item]=item
        if path=='/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        if path in names:
            f=STATIC/names[path]
            if f.is_file():return self.gui(f.read_bytes(),content_type=(mimetypes.guess_type(f)[0] or 'application/octet-stream')+('; charset=utf-8' if f.suffix in ('.html','.css','.js','.json') else ''))
        self.gui({'loi':'Không tìm thấy.'},404)
    def do_POST(self):
        path=urlparse(self.path).path
        if path not in ('/api/search','/api/search-stream'):return self.gui({'loi':'Không tìm thấy.'},404)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=65536:raise ValueError('Yêu cầu không hợp lệ.')
            self.connection.settimeout(5)
            body=self.rfile.read(n)
            if len(body)!=n: raise ValueError('Độ dài nội dung không khớp.')
            data=json.loads(body)
            if not isinstance(data,dict):raise ValueError('Yêu cầu phải là JSON object.')
            if path=='/api/search-stream':
                self.send_response(200);self.send_header('Content-Type','application/x-ndjson; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Connection','close');self.end_headers()
                self.close_connection=True
                def gui_dong(obj):
                    self.wfile.write((json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode());self.wfile.flush()
                try:
                    res=tim_kiem(data,gui_dong);gui_dong({'loai':'ket_qua','du_lieu':res})
                except (BrokenPipeError,ConnectionResetError):pass
                except (ValueError,KeyError,TypeError) as e:gui_dong({'loai':'loi','loi':str(e)})
                except Exception:
                    import traceback;traceback.print_exc();gui_dong({'loai':'loi','loi':'Lỗi xử lý phía máy chủ.'})
                return
            self.gui(tim_kiem(data))
        except TimeoutError:self.gui({'loi':'Hết thời gian đọc yêu cầu.'},408)
        except (BrokenPipeError,ConnectionResetError):pass
        except (ValueError,KeyError,TypeError,RecursionError) as e:self.gui({'loi':str(e)},400)
        except Exception as e:
            import traceback;traceback.print_exc();self.gui({'loi':'Lỗi xử lý phía máy chủ.'},500)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--host',default='127.0.0.1');ap.add_argument('--port',type=int,default=8000);a=ap.parse_args();nap();httpd=ThreadingHTTPServer((a.host,a.port),Handler);print(f'Giao diện: http://{a.host}:{a.port}',flush=True)
    def stop(_signum,_frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    try:httpd.serve_forever()
    except KeyboardInterrupt:pass
    finally:httpd.server_close()
if __name__=='__main__':main()
