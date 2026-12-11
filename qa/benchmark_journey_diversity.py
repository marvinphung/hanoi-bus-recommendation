"""Kiểm tra hai chế độ qua HTTP thật, chép kết quả thực nghiệm trong reports."""
from collections import Counter
from pathlib import Path
import csv
import json
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from qa.run_acceptance import Audit
from demo.dinh_tuyen import GOC

OUT=GOC/'reports/journey_diversity'
FIXTURE=json.loads((GOC/'data/demo/hust_uet.json').read_text())
BASE={k:[FIXTURE[k]['vi_do'],FIXTURE[k]['kinh_do']] for k in ('diem_di','diem_den')}
BASE.update(gio='07:30',trong_so=[40,20,25,15],di_bo=1600,ban_kinh=600,
            chuyen_tuyen=2,thoi_gian=180,ngan_sach=35000,che_do='lai')


def fetch(payload, *, stream=False):
    endpoint='search-stream' if stream else 'search'
    request=Request('http://localhost:8000/api/'+endpoint,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    start=perf_counter()
    with urlopen(request,timeout=30) as response:
        raw=response.read()
    elapsed=round((perf_counter()-start)*1000,3)
    if stream:
        events=[json.loads(line) for line in raw.splitlines()]
        assert events[-1]['loai']=='ket_qua'
        return events[-1]['du_lieu'],elapsed,events[:-1]
    return json.loads(raw),elapsed,[]


def summary(name, payload, out, ms):
    rank=out['phuong_an']; order=out.get('thu_tu_hien_thi',list(range(1,len(rank)+1)))
    visible=[rank[n-1] for n in order[:out.get('so_hien_thi_ban_dau',3)]]
    concise=lambda j:{k:j.get(k) for k in ('hang','tuyen','T','N','D','C','q','id_hanh_trinh','vi_tri_hien_thi')}
    return dict(case=name, request=payload, wall_ms=ms, stats=out['thong_ke'], display=[concise(j) for j in visible],
                ranked=len(rank),ranked_distinct=len({tuple(j['tuyen']) for j in rank}),
                all_ranked=[concise(j) for j in rank] if payload['gio']=='07:30' else None,
                coverage={r:sum(r in j['tuyen'] for j in rank) for r in ('26','32','51','35A')},
                topsis=out['topsis'])


def main():
    audit=Audit()
    records=[]
    out,ms,_=fetch(BASE)
    audit.verify(BASE,out)
    records.append(summary('legacy-exact',BASE,out,ms))
    for clock in ('07:30','06:30','08:00','09:00','11:00','14:00','17:00'):
        p=dict(BASE,gio=clock,loc_pareto=False)
        off,ms,events=fetch(p,stream=True)
        audit.verify(p,off)
        records.append(summary('off',p,off,ms))
        assert next(e for e in events if e.get('nut')=='pareto' and e['trang_thai']=='skipped')
        assert next(e for e in events if e.get('nut')=='hop_le' and e['trang_thai']=='done')
        p=dict(p,loc_pareto=True)
        on,ms,events=fetch(p,stream=True)
        audit.verify(p,on)
        records.append(summary('on-cached',p,on,ms))
        assert on['thong_ke']['dung_lai_ung_vien']
        assert any(e['nut']=='pareto' and e['trang_thai']=='done' for e in events)
        assert on['thong_ke']['so_vao_topsis'] == len(on['phuong_an']) == off['thong_ke']['so_pareto']
        assert len(off['phuong_an']) == off['thong_ke']['so_vao_topsis']
        assert {j['id_hanh_trinh'] for j in on['phuong_an']} <= {j['id_hanh_trinh'] for j in off['phuong_an']}
        if clock=='07:30':
            assert off['thong_ke']['so_bi_troi']>0 and off['topsis']['chuan']!=on['topsis']['chuan']
            assert len({tuple(j['tuyen']) for j in records[-2]['display']})>=4
    for mode in (False,True):
        p=dict(BASE,loc_pareto=mode,chuyen_tuyen=1,di_bo=950,ngan_sach=14000,thoi_gian=85)
        out,ms,_=fetch(p)
        assert out['thong_ke']['dung_lai_ung_vien']==mode and out['phuong_an']
        audit.verify(p,out)
        records.append(summary('restrictions',p,out,ms))
        p=dict(BASE,loc_pareto=mode,gio='23:30')
        out,ms,_=fetch(p)
        assert not out['phuong_an']
        audit.verify(p,out)
        records.append(summary('empty',p,out,ms))
    try:
        fetch(dict(BASE,loc_pareto='false'))
    except HTTPError as e:
        assert e.code==400
    else:
        raise AssertionError('Cần từ chối giả Boolean')
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'HTTP_CASES.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    print(len(records),'lượt HTTP đã kiểm tra độc lập bằng Audit; input sai bị từ chối.')


if __name__=='__main__':
    main()
