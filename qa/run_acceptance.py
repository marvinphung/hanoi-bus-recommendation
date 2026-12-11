"""Kiểm thử demo qua TCP và lưu bằng chứng có thể tái tạo."""
import argparse
import concurrent.futures
import csv
import gzip
import http.client
import json
import math
import random
import re
import signal
import socket
import sqlite3
import statistics
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/qa'
LOG = OUT / 'evidence/logs'
KEYS = 'TNDC'


def dump(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf8')


def table(name, rows):
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def request(port, path, payload=None, raw=None):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=45)
    try:
        body = raw if raw is not None else json.dumps(payload).encode() if payload is not None else None
        conn.request('GET' if body is None else 'POST', path, body)
        res = conn.getresponse()
        return res.status, res.headers.get_content_type(), res.read()
    finally:
        conn.close()


@contextmanager
def server(root=ROOT):
    LOG.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    start = time.perf_counter()
    with (LOG / 'server.log').open('ab') as log:
        p = subprocess.Popen(['bash','khoi_chay_demo.sh','--port',str(port)], cwd=root, stdout=log, stderr=log)
        try:
            for _ in range(200):
                if p.poll() is not None:
                    raise RuntimeError(f'Server exited {p.returncode}')
                try:
                    if request(port, '/api/health')[0] == 200:
                        break
                except OSError:
                    time.sleep(.05)
            else:
                raise TimeoutError('health')
            yield port, (time.perf_counter()-start)*1000, p.pid
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
                p.wait(timeout=15)


def oracle(matrix, weights):
    from decimal import Decimal, localcontext
    with localcontext() as ctx:
        ctx.prec = 45
        w = [Decimal(str(x)) for x in weights]
        w = [x / sum(w) for x in w]
        m = [list(map(lambda x: Decimal(str(x)), row)) for row in matrix]
        norms = [sum(row[j]**2 for row in m).sqrt() for j in range(4)] if m else []
        r = [[x/n if n else Decimal(0) for x,n in zip(row,norms)] for row in m]
        v = [[x*y for x,y in zip(row,w)] for row in r]
        best = list(map(min,zip(*v)))
        worst = list(map(max,zip(*v)))
        positive = [sum((a-b)**2 for a,b in zip(row,best)).sqrt() for row in v]
        negative = [sum((a-b)**2 for a,b in zip(row,worst)).sqrt() for row in v]
        q = [b/(a+b) if a+b else Decimal('.5') for a,b in zip(positive,negative)]
        out = dict(matrix=matrix, input_weights=weights, weights=w, norms=norms,
                   normalized=r, weighted=v, ideal=best, anti_ideal=worst, S_plus=positive,
                   S_minus=negative, q=q, ranking=sorted(range(len(q)),key=lambda i:(-q[i],matrix[i],i)))
        return json.loads(json.dumps(out,default=float))


def close(a,b,tol=1e-7):
    assert math.isclose(a,b,rel_tol=1e-10,abs_tol=tol),(a,b)


def values(option):
    return [option[k] for k in KEYS]


def seconds(s):
    h,m,s = map(int,(s if s.count(':')==2 else s+':00').split(':'))
    return h*3600+m*60+s


class Audit:
    def __init__(self):
        self.db = sqlite3.connect((ROOT/'database/xe_buyt_ha_noi.sqlite3').as_uri()+'?mode=ro',uri=True)
        self.db.execute('PRAGMA foreign_keys=ON')
        db=self.db
        self.stop = {i:(a,b) for i,a,b in db.execute('select MA_DIEM_DUNG,VI_DO,KINH_DO from DIEM_DUNG')}
        self.fare = dict(db.execute("select MA_TUYEN,SO_TIEN from BANG_GIA_VE where LOAI_VE='VE_LUOT'"))
        self.route = dict(db.execute('select MA_HUONG,MA_TUYEN from HUONG_TUYEN'))
        self.seq = {(h,k):s for h,k,s in db.execute('select MA_HUONG,THU_TU,MA_DIEM_DUNG from DIEM_DUNG_THEO_HUONG')}
        self.walk = {(a,b):(d,t) for a,b,d,t in db.execute('select MA_DIEM_DAU,MA_DIEM_CUOI,KHOANG_CACH_MET,THOI_GIAN_GIAY from KET_NOI_DI_BO')}
        self.trip = {(str(i),k):(a,b) for i,k,a,b in db.execute('select MA_CHUYEN,THU_TU,GIAY_DEN,GIAY_DI from GIO_DUNG_CHUYEN')}
        self.trip_dir = {str(i):h for i,h in db.execute('select MA_CHUYEN,MA_HUONG from CHUYEN_XE')}
        self.bands = list(db.execute('select MA_KHUNG_GIO,GIAY_BAT_DAU,GIAY_KET_THUC from KHUNG_GIO order by GIAY_BAT_DAU'))
        self.segment = {(h,k,b):t for h,k,b,t in db.execute('select MA_HUONG,THU_TU_DAU,KHUNG_GIO,THOI_GIAN_PHUT from THOI_GIAN_CHANG')}
        self.windows = list(db.execute('select MA_HUONG,NGAY_HOAT_DONG,GIAY_BAT_DAU,GIAY_KET_THUC,GIAN_CACH_PHUT,TRANG_THAI from LICH_HOAT_DONG'))
        self.service = {i:tuple(rest) for i,*rest in db.execute('select MA_DICH_VU,THU_2,THU_3,THU_4,THU_5,THU_6,THU_7,CHU_NHAT,NGAY_BAT_DAU,NGAY_KET_THUC from LICH_DICH_VU')}
        self.exceptions = dict(db.execute("select MA_DICH_VU,LOAI_NGOAI_LE from NGOAI_LE_LICH where NGAY='2018-06-12'"))
        self.trip_service = {str(i):s for i,s in db.execute('select MA_CHUYEN,MA_DICH_VU from CHUYEN_XE')}
        self.db.close()

    def active(self,i):
        if i in self.exceptions:
            return self.exceptions[i]==1
        s=self.service[i]
        return s[1] and s[-2]<='2018-06-12'<=s[-1]

    @staticmethod
    def distance(a,b):
        a,b = [tuple(math.radians(x) for x in p) for p in (a,b)]
        x = math.sin((a[0]-b[0])/2)**2 + math.cos(a[0])*math.cos(b[0])*math.sin((a[1]-b[1])/2)**2
        return 12742000*math.atan2(math.sqrt(x),math.sqrt(1-x))

    def verify(self,p,response):
        options=response['phuong_an']
        assert response['ngay_demo']=='2018-06-12'
        assert response['che_do']==p.get('che_do','lai')
        if not options:
            assert response['thong_bao']
        for i,opt in enumerate(options,1):
            start=seconds(p.get('gio','07:30'))
            now=start
            total_walk=cost=boardings=0
            pos=None
            for step in opt['chang']:
                a,b=step['ma_dau'],step['ma_cuoi']
                assert a==pos
                if step['loai']=='di_bo':
                    if a is None or b is None:
                        od=p['diem_di'] if a is None else p['diem_den']
                        dist=self.distance(od,self.stop[b if a is None else a])
                        assert dist<=p.get('ban_kinh',600)+1e-7
                        dist*=1.3
                        dt=dist/1.33
                    else:
                        dist,dt=self.walk[a,b]
                    close(step['khoang_cach'],dist)
                    close(step['giay'],dt)
                    close(seconds(step['bat_dau']),now,.500001)
                    now+=dt
                    total_walk+=dist
                else:
                    h,k,j=step['ma_huong'],step['thu_tu_dau'],step['thu_tu_cuoi']
                    r=self.route[h]
                    assert r==step['ma_tuyen']
                    assert j>k and self.seq[h,k]==a and self.seq[h,j]==b
                    assert [st['ma'] for st in step['diem_dung']]==[self.seq[h,i] for i in range(k,j+1)]
                    trip=step['ma_chuyen']
                    if step['nguon']=='LICH_NGUON':
                        assert self.trip_dir[trip]==h and self.active(self.trip_service[trip])
                        dep,arr=self.trip[trip,k][1],self.trip[trip,j][0]
                    else:
                        assert p.get('che_do','lai')=='lai'
                        m=re.fullmatch(r'U(\d+)-(\d+)',trip)
                        assert int(m[1])==h
                        origin=int(m[2])
                        assert any(x==h and self.active(s) and a<=origin<=b and
                                   (origin-a)%max(1,round(g*60))==0 and tt==step['nguon']
                                   for x,s,a,b,g,tt in self.windows)
                        t=origin
                        times=[t]
                        for idx in range(1,j):
                            band=next((key for key,a,b in self.bands if a<=t<b),
                                      self.bands[0 if t<self.bands[0][1] else -1][0])
                            t+=max(1,round(self.segment[h,idx,band]*60))
                            times.append(t)
                        dep,arr=times[k-1],times[j-1]
                    assert seconds(step['bat_dau'])==dep and seconds(step['ket_thuc'])==arr
                    buffer=60 if boardings else 0
                    assert dep+1e-7>=now+buffer and arr>=dep
                    close(step['giay_dem'],buffer)
                    close(step['giay_cho'],dep-now-buffer)
                    close(step['giay'],arr-dep)
                    cost+=self.fare[r]
                    assert step['gia']==self.fare[r]
                    boardings+=1
                    now=arr
                close(seconds(step['ket_thuc']),now,.500001)
                pos=b
            assert pos is None and boardings>=1
            close(opt['T'],(now-start)/60)
            close(opt['T'],sum(opt['thanh_phan_phut'].values()))
            assert opt['N']==boardings-1<=p.get('chuyen_tuyen',2)
            close(total_walk,opt['D'])
            assert total_walk<=p.get('di_bo',1600)+1e-7
            assert cost==opt['C']<=p.get('ngan_sach',35000)
            assert opt['T']<=p.get('thoi_gian',180)+1e-7
            assert opt['hang']==i and 0<=opt['q']<=1
            v=values(opt)
            if p.get('loc_pareto',True):
                tolerance=0 if 'loc_pareto' in p else 1e-8
                assert not any(all(x<=y+tolerance for x,y in zip(values(other),v)) and
                               any(x<y-1e-8 for x,y in zip(values(other),v)) for other in options)
        ref=oracle(list(map(values,options)),p.get('trong_so',[40,20,25,15]))
        for idx,opt in enumerate(options):
            for actual,expected in zip(opt['ma_tran_co_trong_so'],ref['weighted'][idx]):
                close(actual,expected,1e-9)
            close(opt['q'],ref['q'][idx],1e-9)
            close(opt['S_tot'],ref['S_plus'][idx],1e-9)
            close(opt['S_xau'],ref['S_minus'][idx],1e-9)
            if idx:
                assert options[idx-1]['q']>=opt['q']
        return ref


def database():
    result={}
    counts=[]
    for path in sorted((ROOT/'database').glob('*.sqlite3')):
        with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
            db.execute('PRAGMA foreign_keys=ON')
            integrity=list(db.execute('pragma integrity_check'))
            fk=list(db.execute('pragma foreign_key_check'))
            result[path.name]={'integrity':integrity,'fk_violations':fk,'tables':{}}
            for name,sql in db.execute("select name,sql from sqlite_master where type='table' order by name"):
                cnt=db.execute(f'select count(*) from "{name}"').fetchone()[0]
                counts.append(dict(database=path.name,table=name,rows=cnt))
                result[path.name]['tables'][name]=dict(rows=cnt,sql=sql,columns=list(db.execute(f'pragma table_info("{name}")')),fk=list(db.execute(f'pragma foreign_key_list("{name}")')),indexes=list(db.execute(f'pragma index_list("{name}")')))
    dump('DATABASE_AUDIT.json',result)
    table('DATABASE_COUNTS.csv',counts)
    assert all(x['integrity']==[('ok',)] and not x['fk_violations'] for x in result.values())


def cases(audit,quick):
    named=json.loads((ROOT/'data/demo/test_scenarios.json').read_bytes())['kich_ban']
    def coord(s): return [s['vi_do'],s['kinh_do']]
    baseline={}
    for s in named:
        p={k:coord(s[k]) for k in ('diem_di','diem_den')}
        p['gio']=s['gio_khoi_hanh_du_kien']
        key=s['ma_kich_ban']
        baseline[key]=p
        for mode in ['lai','nguon']:
            yield f'{key}-{mode}',dict(p,che_do=mode)
    if quick:
        return
    for key in ['KB02','KB04','KB14']:
        for field,vs in dict(trong_so=[[100,0,0,0],[0,100,0,0],[0,0,100,0],[0,0,0,100],[90,2,4,4],[25,25,25,25],[10,20,50,20]],
                             gio=['00:00','05:00','06:30','12:00','17:30','21:30','23:59'],
                             chuyen_tuyen=range(4),di_bo=[0,200,500,1000,1600,3000,5000],
                             ngan_sach=[0,7000,10000,20000,35000],ban_kinh=[100,1500],
                             thoi_gian=[15,360]).items():
            for i,v in enumerate(vs):
                yield f'{key}-{field}-{i}',dict(baseline[key],**{field:v})
    rng=random.Random(4341)
    stops=list(audit.stop.values())
    for i in range(120):
        o,d=rng.sample(stops,2)
        yield f'OD-{i:03}',dict(diem_di=o,diem_den=d,gio=rng.choice(['05:30','07:30','12:30','17:30','20:30','23:30']),
                                che_do=rng.choice(['lai','nguon']),chuyen_tuyen=rng.randrange(4))
    yield 'same-OD',dict(baseline['KB02'],diem_den=baseline['KB02']['diem_di'])


def invalid_cases(base):
    for field,vs in dict(diem_di=[None,True,[],[21],[21,105,0],['21',105],[-90,0],[21,181],[math.nan,105],[21,math.inf],[10**400,105]],
                         gio=[None,False,100,'x','24:00','12:60','12:00:60','12'],
                         trong_so=[{},'1234',None,[1,2,3],[0]*4,[1,1,1,-1],[1,2,3,True],[1,2,3,'4'],[1,2,3,math.inf],[1,2,3,math.nan]],
                         vo_hieu=[[],[1]],
                         chuyen_tuyen=[-1,4,True,1.5],ngan_sach=[-1,1.5,100001,True],
                         di_bo=[-1,5001,True,None],ban_kinh=[99,1501],thoi_gian=[14,361],
                         che_do=['current',None,True]).items():
        for i,v in enumerate(vs):
            yield f'invalid-{field}-{i}',dict(base,**{field:v})


def semantic(res):
    return {**res,'thong_ke':{k:v for k,v in res['thong_ke'].items() if not k.endswith('_ms')}}


def graph(audit,health):
    neighbors={s:set() for s in audit.stop}
    def link(a,b):
        neighbors[a].add(b)
        neighbors[b].add(a)
    for a,b in audit.walk:
        link(a,b)
    for (h,i),a in audit.seq.items():
        if (h,i+1) in audit.seq:
            link(a,audit.seq[h,i+1])
    seen=set()
    sizes=[]
    for s in neighbors:
        if s in seen:
            continue
        queue=[s]
        seen.add(s)
        for u in queue:
            fresh=neighbors[u]-seen
            seen.update(fresh)
            queue.extend(fresh)
        sizes.append(len(queue))
    dump('GRAPH_STATS.json',dict(health['thong_ke'],weak_components=sorted(sizes,reverse=True),
                                 isolated_stops=sizes.count(1)))


def run(port,startup,pid,mode):
    audit=Audit()
    database()
    graph(audit,json.loads(request(port,'/api/health')[2]))
    matrix=[]
    observations=[]
    timings=[]
    traces={}
    summaries=[]
    references={}
    cases_by_id={}

    def check(key,kind,fn):
        start=time.perf_counter()
        status='PASS'
        try:
            actual=fn()
        except Exception as exc:
            status='FAIL'
            actual=f'{type(exc).__name__}: {exc}'
            print(key,actual,flush=True)
        matrix.append(dict(id=key,category=kind,expected='Đạt các assertion',actual=actual,status=status,
                           ms=round((time.perf_counter()-start)*1000,3),
                           evidence='evidence/scenarios/requests.ndjson.gz' if kind=='scenario' else 'evidence/logs/campaign.log',defect=''))
        return status=='PASS',actual

    def search(p):
        status,mime,raw=request(port,'/api/search',p)
        assert (status,mime)==(200,'application/json'),(status,raw[:150])
        return json.loads(raw),len(raw)

    def scenario(key,p):
        start=time.perf_counter()
        res,size=search(p)
        ms=(time.perf_counter()-start)*1000
        observations.append(dict(id=key,input=p,result=res))
        ref=audit.verify(p,res)
        tk=res['thong_ke']
        opts=res['phuong_an']
        top=opts[0] if opts else {}
        cases_by_id[key]=(p,res,ref)
        timings.append(dict(id=key,group='campaign',metric='HTTP wall ms',concurrency=1,cache='mixed',ms=ms,bytes=size,ok=True))
        summaries.append(dict(id=key,day=res['ngay_demo'],time=res['gio'],mode=res['che_do'],
                              origin=p['diem_di'],destination=p['diem_den'],weights=ref['input_weights'],
                              constraints={k:v for k,v in p.items() if k not in ('diem_di','diem_den','gio','che_do','trong_so')},
                              reason=res['thong_bao'],candidates=tk['so_ung_vien'],
                              pareto=len(opts),routes=top.get('tuyen'),**{k:top.get(k) for k in 'TNDCq'},ms=ms))
        return f'{len(opts)} phương án'

    asset_types={'/':'text/html','/index.html':'text/html','/app.js':None,'/style.css':'text/css','/ban_do_nen.json':'application/json',
                 '/api/init':'application/json','/api/health':'application/json','/missing':'application/json'}
    def asset(path,mime):
        status,kind,body=request(port,path)
        assert status==(404 if path=='/missing' else 200) and (mime is None or kind==mime)
        return f'{status} {kind} {len(body)} bytes'
    for path,mime in asset_types.items():
        check('GET '+path,'http',lambda path=path,mime=mime:asset(path,mime))
    for key,p in cases(audit,mode=='quick'):
        check(key,'scenario',lambda:scenario(key,p))
    base=cases_by_id['KB02-lai'][0]

    def reject(p=None,raw=None):
        code,kind,body=request(port,'/api/search',p,raw)
        assert code==400 and kind=='application/json' and json.loads(body).get('loi'),(code,body[:80])
        return 'HTTP 400'
    for key,p in invalid_cases(base):
        check(key,'http',lambda:reject(p))
    for i,raw in enumerate([b'',b'{',b'[]',b'null',b'{}',b'\xff',b'x'*65537]):
        check(f'raw-{i}','http',lambda:reject(raw=raw))
    dump('evidence/scenarios/invalid-inputs.json',[dict(id=k,body=json.dumps(p)) for k,p in invalid_cases(base)])

    def wf(key,p,expected=None):
        status,mime,body=request(port,'/api/search-stream',p)
        assert (status,mime)==(200,'application/x-ndjson')
        events=[json.loads(x) for x in body.splitlines()]
        traces[key]=dict(origin=f'http://127.0.0.1:{port}',input=p,events=events)
        updates=events[:-1]
        elapsed=[e['ms'] for e in updates]
        assert elapsed==sorted(elapsed)
        assert all(e['loai']=='nut' for e in updates)
        if expected is None:
            assert events[-1]['loai']=='loi'
        else:
            final=events[-1]['du_lieu']
            assert events[-1]['loai']=='ket_qua' and semantic(final)==semantic(expected)
            assert list(dict.fromkeys(e['nut'] for e in updates))==['vao','csdl','tram','tim','pareto','topsis','ra']
            for e in updates:
                assert e['trang_thai'] in ('running','progress','done','skipped')
            ref=audit.verify(p,final)
            topsis_event=next(e for e in updates if e['nut']=='topsis' and e['trang_thai'] in ('done','skipped'))
            if final['phuong_an']:
                rows=topsis_event['du_lieu']['ma_tran']
                assert len(rows)==len(final['phuong_an'])
                for i,row in enumerate(rows):
                    for a,b in zip(row['ma_tran_chuan_hoa'],ref['normalized'][i]):
                        close(a,b,1e-9)
                    close(row['q'],ref['q'][i],1e-9)
            else:
                assert topsis_event['trang_thai']=='skipped'
            pareto=next(e['du_lieu'] for e in updates if e['nut']=='pareto' and e['trang_thai']=='done') if any(
                e['nut']=='pareto' and e['trang_thai']=='done' for e in updates) else None
            if pareto is not None:
                vectors={tuple(values(r)) for r in pareto['ma_tran_ung_vien']}
                front={a for a in vectors if not any(b!=a and all(x<=y+1e-10 for x,y in zip(b,a))
                        and any(x<y-1e-10 for x,y in zip(b,a)) for b in vectors)}
                actual={tuple(values(r)) for r in final['phuong_an']}
                assert front==actual and pareto['so_ung_vien']==len(pareto['ma_tran_ung_vien'])
        return f'{len(events)} sự kiện'
    for key in ['KB01-lai','KB02-lai','KB08-lai','KB11-lai','KB14-lai']:
        if key in cases_by_id:
            p,res,_=cases_by_id[key]
            check('stream-'+key,'workflow',lambda:wf(key,p,res))
    check('stream-invalid','workflow',lambda:wf('invalid',dict(base,gio='24:00')))

    preferred=None
    for key,(p,res,ref) in list(cases_by_id.items()):
        if not re.fullmatch(r'KB\d+-lai',key) or len(res['phuong_an'])<2:
            continue
        for name,w in [('fastest',[100,0,0,0]),('walking',[0,0,100,0]),('cheapest',[0,0,0,100])]:
            alt=oracle(ref['matrix'],w)['ranking'][0]
            if res['phuong_an'][alt]['tuyen']!=res['phuong_an'][0]['tuyen']:
                pref=dict(p,trong_so=w)
                check('CS02-'+name,'scenario',lambda:scenario('CS02-'+name,pref))
                preferred=(key,'CS02-'+name)
                break
        if preferred:
            break
    key=preferred[0] if preferred else 'KB02-lai'
    p,res,ref=cases_by_id[key]
    if res['phuong_an']:
        for name in [key, *((preferred[1],) if preferred else ()), 'KB02-lai','KB02-trong_so-4','KB14-lai']:
            if name not in cases_by_id:
                continue
            req,res,ref=cases_by_id[name]
            references[name]=dict(input=req,response=res,calculation=ref)
        if preferred:
            check('CS02-candidate-invariance','comparison',lambda: (
                sorted(references[key]['calculation']['matrix'])==sorted(references[preferred[1]]['calculation']['matrix'])
                and references[key]['response']['phuong_an'][0]['tuyen']!=references[preferred[1]]['response']['phuong_an'][0]['tuyen']
                or (_ for _ in ()).throw(AssertionError('CS02'))))

    hist=[[43,0,650,10000],[38,1,350,20000],[46,0,200,10000],[40,1,150,20000]]
    references.update(W1=oracle(hist,[.4,.2,.25,.15]),W2=oracle(hist,[.9,.02,.04,.04]),
                      W1_without_A3=oracle([hist[i] for i in [0,1,3]],[.4,.2,.25,.15]))
    dump('TOPSIS_REFERENCE.json',references)
    table('TOPSIS_REFERENCE.csv',[dict(example=key,row=i+1,**dict(zip(KEYS,row)),S_plus=e['S_plus'][i],S_minus=e['S_minus'][i],q=e['q'][i],rank=e['ranking'].index(i)+1)
      for key,value in references.items() for e in [value.get('calculation',value)] for i,row in enumerate(e['matrix'])])
    dump('WORKFLOW_TRACE.json',traces)
    dump('SCENARIO_RESULTS.json',summaries)
    table('SCENARIO_RESULTS.csv',summaries)
    with gzip.open(OUT/'evidence/scenarios/requests.ndjson.gz','wt',encoding='utf8') as f:
        for row in observations:
            f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')

    def bench(i,group,payload,expected=None,concurrency=1,stream=False):
        path='/api/search-stream' if stream else '/api/search'
        t=time.perf_counter()
        status,_,raw=request(port,path,payload)
        ms=(time.perf_counter()-t)*1000
        res=json.loads(raw.splitlines()[-1])['du_lieu'] if stream else json.loads(raw)
        assert status==200
        if expected is not None:
            assert semantic(res)==semantic(expected)
        else:
            audit.verify(payload,res)
        return dict(id=str(i),group=group,metric='HTTP wall ms',concurrency=concurrency,
                    cache={'cached':'warm','rerank':'warm','stream':'bypass','distinct':'cold'}.get(group,'warm'),ms=ms,bytes=len(raw),ok=True)

    if mode in ('full','benchmark'):
        p,exp,_=cases_by_id['KB02-lai']
        request(port,'/api/search',p)
        for group,num in [('cached',50),('rerank',20),('distinct',20),('stream',20)]:
            for i in range(num):
                payload=dict(p,trong_so=[i+1,2,3,4]) if group=='rerank' else dict(p,gio=f'07:24:{i:02}') if group=='distinct' else p
                ok,row=check(f'{group}-{i}','performance',lambda:bench(i,group,payload,exp if group=='cached' else None,stream=group=='stream'))
                if ok:
                    timings.append(row)
        for n in [2,5,10]:
            fixtures=[cases_by_id[k][:2] for k in ['KB02-lai','KB04-nguon','KB11-lai'] if k in cases_by_id]
            for x,_ in fixtures:
                request(port,'/api/search',x)
            def parallel():
                with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
                    fs=[pool.submit(bench,i,f'concurrent-{n}',*fixtures[i%len(fixtures)],concurrency=n) for i in range(n)]
                    timings.extend(f.result() for f in fs)
                return f'{n} phản hồi đúng'
            check(f'parallel-{n}','performance',parallel)
    if timings:
        table('PERFORMANCE.csv',timings)
    perf={}
    for g in sorted({x['group'] for x in timings}):
        sample=sorted(x['ms'] for x in timings if x['group']==g)
        perf[g]=dict(n=len(sample),min=sample[0],median=statistics.median(sample),p95=sample[math.ceil(.95*len(sample))-1],max=sample[-1])
    proc=Path(f'/proc/{pid}/status')
    dump('PERFORMANCE_SUMMARY.json',dict(startup_health_ms=startup,groups=perf,peak_rss=next((x for x in proc.read_text().splitlines() if x.startswith('VmHWM:')),None),
                                          sqlite_bytes=(ROOT/'database/xe_buyt_ha_noi.sqlite3').stat().st_size,
                                          percentile='nearest-rank', failures=sum(x['status']=='FAIL' and x['category']=='performance' for x in matrix)))
    table('TEST_MATRIX.csv',matrix)
    dump('TEST_RESULTS.json',dict(timestamp=datetime.now().astimezone().isoformat(),argv=sys.argv,readiness='pending manual review',
                                  counts={status:sum(row['status']==status for row in matrix) for status in ['PASS','FAIL','SKIP','BLOCKED','NOT_RUN']},
                                  alternatives=sum(x['pareto'] for x in summaries),scenario_count=len(summaries),demo=preferred))
    return any(x['status']=='FAIL' for x in matrix)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--group',choices=['quick','full','benchmark','browser'],default='quick')
    args=parser.parse_args()
    for name in ('logs','screenshots','scenarios','workflow','topsis'):
        (OUT/'evidence'/name).mkdir(parents=True,exist_ok=True)
    with server() as (port,startup,pid):
        if args.group=='browser':
            from qa.browser import run_browser
            run_browser(port)
        else:
            raise SystemExit(run(port,startup,pid,args.group))


if __name__=='__main__':
    main()
