"""Đối chiếu GTFS, hình học, SQLite, GeoJSON, ERD và khả năng đi có hướng."""
import csv
import collections
import json
import re
import sqlite3
import sys

from qa.run_acceptance import OUT, ROOT, dump


def main():
    sys.path.insert(0,str(ROOT/'scripts'))
    from filter_routes_by_scope import ScopeTester, load_polygon
    from import_gtfs import load_or_run
    imp=load_or_run()
    tester=ScopeTester(load_polygon(),tol_m=15,band_m=300)
    stops=imp['base'].tables['stops'].set_index('stop_id')
    src={}
    selected_by_geo={}
    transitions={}
    for pattern in imp['base_patterns'].itertuples():
        src[pattern.route_id]=list(pattern.stop_ids)
        coords=stops.loc[src[pattern.route_id]]
        hit=tester.classify_pattern(coords.stop_lat.to_numpy(),coords.stop_lon.to_numpy())
        selected_by_geo[pattern.route_id]=hit['qualifies']
        transitions[pattern.route_id]=hit['n_boundary_transitions']
    db_path=ROOT/'database/xe_buyt_ha_noi.sqlite3'
    with sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True) as db:
        stored=collections.defaultdict(list)
        with (ROOT/'data/metadata/id_mapping.csv').open(encoding='utf-8-sig') as fh:
            mapped={int(r['MA_MOI']):r['MA_GOC'] for r in csv.DictReader(fh) if r['BANG']=='DIEM_DUNG'}
        for h,s in db.execute('''select h.MA_HUONG_GOC,d.MA_DIEM_DUNG
                 from HUONG_TUYEN h join DIEM_DUNG_THEO_HUONG d using(MA_HUONG)
                 order by h.MA_HUONG,d.THU_TU'''):
            stored[h].append(mapped[s])
        with (ROOT/'data/metadata/scope_audit.csv').open(encoding='utf-8-sig') as fh:
            scope=[(r['SO_HIEU_TUYEN'],r['MA_TUYEN_GOC'],r['TRANG_THAI']) for r in csv.DictReader(fh)]
        scope_errors=[]
        for r,ids,status in scope:
            patterns=ids.split(';')
            expected=any(selected_by_geo[h] for h in patterns)
            if (status=='GIU_LAI')!=expected or any((h in stored)!=expected for h in patterns):
                scope_errors.append(r)
        clipped=[h for h,v in stored.items() if src[h]!=v]
        walk=db.execute('''select count(*),sum(KHOANG_CACH_MET<=0 or THOI_GIAN_GIAY<=0),
         min(KHOANG_CACH_MET),max(KHOANG_CACH_MET),min(case when THOI_GIAN_GIAY>0 then KHOANG_CACH_MET/THOI_GIAN_GIAY end),
         max(case when THOI_GIAN_GIAY>0 then KHOANG_CACH_MET/THOI_GIAN_GIAY end)
         from KET_NOI_DI_BO''').fetchone()
        nodes=list(db.execute('select MA_DIEM_DUNG from DIEM_DUNG'))
        forward={s:set() for s, in nodes}
        reverse={s:set() for s, in nodes}
        for a,b in db.execute('''select MA_DIEM_DAU,MA_DIEM_CUOI from KET_NOI_DI_BO union
         select a.MA_DIEM_DUNG,b.MA_DIEM_DUNG from DIEM_DUNG_THEO_HUONG a
         join DIEM_DUNG_THEO_HUONG b on b.MA_HUONG=a.MA_HUONG and b.THU_TU=a.THU_TU+1'''):
            forward[a].add(b)
            reverse[b].add(a)
        start=nodes[0][0]
        def reach(g):
            seen={start}; queue=[start]
            for i in queue:
                new=g[i]-seen
                seen.update(new)
                queue.extend(new)
            return len(seen)
        summary=dict(scope_errors=scope_errors,clipped_patterns=clipped,patterns=len(stored),
                     excluded_routes=[r for r,_,s in scope if s=='LOAI_BO'],
                     multi_crossing={h:n for h,n in transitions.items() if n>=2 and h in stored},
                     walking=dict(zip(['n','zero_distance_or_time','min_m','max_m','min_mps','max_mps'],walk)),
                     static_reachability=dict(anchor=start,forward=reach(forward),reverse=reach(reverse),stops=len(nodes)))
        erd=(ROOT/'database/so_do_ERD.mmd').read_text()
        names={n for (n,) in db.execute("select name from sqlite_master where type='table' and name not glob 'sqlite_*'")}
        summary['erd_entities_match']=names==set(re.findall(r'^    (\w+) \{',erd,re.M))
        geo={}
        for name in ['diem_dung','tuyen_duong','ket_noi_di_bo']:
            geo[name]=len(json.loads((ROOT/f'data/geojson/{name}.geojson').read_bytes())['features'])
        summary['geojson']=geo
        summary['duplicate_name_groups']=db.execute('select count(*) from (select TEN_DIEM_DUNG from DIEM_DUNG group by 1 having count(*)>1)').fetchone()[0]
        summary['fareless_routes']=db.execute("select count(*) from TUYEN_DUONG t where not exists (select 1 from BANG_GIA_VE v where v.MA_TUYEN=t.MA_TUYEN and v.LOAI_VE='VE_LUOT')").fetchone()[0]
    dump('evidence/scope-audit.json',summary)
    assert not clipped and not scope_errors and summary['erd_entities_match'] and not summary['fareless_routes']
    print(f'{len(stored)} ordered patterns matched; {len(scope)} route decisions matched')


if __name__=='__main__':
    main()
