"""Siêu dữ liệu và truy vấn theo mẫu trên SQLite chỉ đọc."""
from contextlib import closing
from functools import lru_cache
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import unquote

CORE = frozenset('TUYEN_DUONG DIEM_DUNG HUONG_TUYEN DIEM_DUNG_THEO_HUONG LICH_HOAT_DONG THOI_GIAN_CHANG BANG_GIA_VE KET_NOI_DI_BO NGUON_DU_LIEU KHUNG_GIO LICH_DICH_VU NGOAI_LE_LICH CHUYEN_XE GIO_DUNG_CHUYEN'.split())


def ident(name):
    return '"' + name.replace('"','""') + '"'


def connect(path):
    db=sqlite3.connect(Path(path).as_uri()+'?mode=ro',uri=True)
    db.execute('PRAGMA foreign_keys=ON')
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA query_only=ON')
    return db


def select(db, sql, args=()):
    return [dict(r) for r in db.execute(sql,args)]


def checks(sql):
    result=[]
    for start in re.finditer(r'\bCHECK\s*\(',sql,re.I):
        depth=1
        quote=None
        for i in range(start.end(),len(sql)):
            c=sql[i]
            if quote:
                if c==quote:quote=None
            elif c in ('"',"'"):
                quote=c
            elif c=='(':
                depth+=1
            elif c==')':
                depth-=1
                if not depth:
                    result.append(sql[start.end():i])
                    break
    return result


@lru_cache(maxsize=4)
def schema(path):
    with closing(connect(path)) as db:
        tables={}
        for row in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name"):
            name,sql=row
            q=ident(name)
            cols=select(db,'PRAGMA table_xinfo('+q+')')
            indexes=select(db,'PRAGMA index_list('+q+')')
            pk=[c['name'] for c in sorted(cols,key=lambda c:c['pk']) if c['pk']]
            for idx in indexes:
                idx['columns']=[r['name'] for r in db.execute('PRAGMA index_info('+ident(idx['name'])+')')]
            fk={}
            for r in db.execute('PRAGMA foreign_key_list('+q+')'):
                rule=fk.setdefault(r['id'],{'id':r['id'],'target':r['table'],'pairs':[],
                                            'on_update':r['on_update'],'on_delete':r['on_delete']})
                rule['pairs'].append([r['from'],r['to']])
            for c in cols:
                c['required']=bool(c['notnull'] or (pk==[c['name']] and c['type'].upper()=='INTEGER') or
                                   (c['pk'] and re.search(r'WITHOUT\s+ROWID',sql,re.I)))
            for rule in fk.values():
                child={a for a,_ in rule['pairs']}
                keys=[pk]+[x['columns'] for x in indexes if x['unique'] and not x['partial']]
                rule['children_max']=1 if any(cols and set(cols)<=child for cols in keys) else 'n'
                rule['parent_min']=1 if all(c['required'] for c in cols if c['name'] in child) else 0
            tables[name]={'name':name,'core':name in CORE,'system':name.startswith('sqlite_'),
                          'columns':cols,'primary_key':pk,'indexes':indexes,'foreign_keys':list(fk.values()),
                          'checks':checks(sql),'sql':sql}
        for table in tables.values():
            for rule in table['foreign_keys']:
                if any(b is None for _,b in rule['pairs']):
                    for pair,target_pk in zip(rule['pairs'],tables[rule['target']]['primary_key']):
                        pair[1]=target_pk
        return tables


@lru_cache(maxsize=4)
def overview(path):
    with closing(connect(path)) as db:
        tables=schema(path)
        counts={name:db.execute('SELECT COUNT(*) FROM '+ident(name)).fetchone()[0] for name in tables}
        ride_edges=db.execute('SELECT SUM(SO_DIEM_DUNG-1) FROM HUONG_TUYEN').fetchone()[0]
        return {'engine':'SQLite '+sqlite3.sqlite_version,'bytes':path.stat().st_size,'counts':counts,'ride_edges':ride_edges,
                'user_tables':sum(not t['system'] for t in tables.values()),'system_tables':sum(t['system'] for t in tables.values()),
                'sources':select(db,'SELECT * FROM NGUON_DU_LIEU'),'metadata':select(db,'SELECT * FROM THONG_TIN_BO_DU_LIEU')}


def integer(q,k,default,lo,hi):
    try:v=int(q.get(k,[default])[0])
    except (TypeError, ValueError):raise ValueError('Tham số '+k+' phải là số nguyên.')
    if not lo<=v<=hi:raise ValueError('Tham số '+k+' ngoài giới hạn.')
    return v


def rows(path, table, q):
    cols=[x['name'] for x in table['columns']]
    size=integer(q,'size',25,1,100)
    page=integer(q,'page',1,1,100000)
    sort=q.get('sort',[next(iter(table['primary_key']),cols[0])])[0]
    order=q.get('order',['asc'])[0]
    if sort not in cols or order not in ('asc','desc'):
        raise ValueError('Cột hoặc hướng sắp xếp không hợp lệ.')
    text=q.get('q',[''])[0][:160]
    column=q.get('column',[''])[0]
    if column and column not in cols:
        raise ValueError('Cột tìm kiếm không hợp lệ.')
    clauses=[]; values=[]
    if text:
        filtered=[column] if column else cols
        clauses.append('('+' OR '.join('instr(lower(CAST('+ident(c)+' AS TEXT)),lower(?))>0' for c in filtered)+')')
        values.extend([text]*len(filtered))
    filters=json.loads(q.get('filters',['{}'])[0])
    if not isinstance(filters,dict) or len(filters)>8 or any(c not in cols or not isinstance(v,(str,int,float)) or len(str(v))>256 for c,v in filters.items()):
        raise ValueError('Bộ lọc cột không hợp lệ.')
    for col,val in filters.items():
        clauses.append(ident(col)+' = ?');values.append(val)
    suffix=' FROM '+ident(table['name'])+(' WHERE '+' AND '.join(clauses) if clauses else '')
    tie=','.join(ident(c) for c in table['primary_key'] if c!=sort)
    with closing(connect(path)) as db:
        total=db.execute('SELECT count(*)'+suffix,values).fetchone()[0] if clauses else overview(path)['counts'][table['name']]
        order_by=ident(sort)+' '+order+(','+tie if tie else '')
        data=select(db,'SELECT *'+suffix+' ORDER BY '+order_by+' LIMIT ? OFFSET ?',(*values,size,(page-1)*size))
    return dict(rows=data,total=total,page=page,size=size)


def details(db, kind, identifier):
    key, table={
        'routes':('MA_TUYEN','TUYEN_DUONG'),'stops':('MA_DIEM_DUNG','DIEM_DUNG'),
        'patterns':('MA_HUONG','HUONG_TUYEN'),'walks':('MA_KET_NOI','KET_NOI_DI_BO')
    }[kind]
    base=select(db,'SELECT * FROM '+table+' WHERE '+key+'=?',(identifier,))
    if not base:
        raise LookupError('Không tìm thấy bản ghi.')
    result={'record':base[0]}
    def get(sql,*args):return select(db,sql,args)
    def pattern(h):
        sequence=get('SELECT x.THU_TU,d.* FROM DIEM_DUNG_THEO_HUONG x JOIN DIEM_DUNG d USING(MA_DIEM_DUNG) WHERE x.MA_HUONG=? ORDER BY x.THU_TU',h)
        return {'stops':sequence,'schedules':get('SELECT * FROM LICH_HOAT_DONG WHERE MA_HUONG=? ORDER BY GIAY_BAT_DAU',h)}
    if kind=='routes':
        result['patterns']=[dict(h,**pattern(h['MA_HUONG'])) for h in get('SELECT * FROM HUONG_TUYEN WHERE MA_TUYEN=? ORDER BY MA_HUONG',identifier)]
        result['fares']=get('SELECT f.*,c.TRANG_THAI,c.DON_VI_TIEN FROM BANG_GIA_VE f LEFT JOIN GIA_VE_CHI_TIET c USING(MA_GIA_VE) WHERE MA_TUYEN=? ORDER BY MA_GIA_VE',identifier)
    elif kind=='patterns':
        result.update(pattern(identifier))
        result['segments']=get('SELECT * FROM THOI_GIAN_CHANG WHERE MA_HUONG=? ORDER BY THU_TU_DAU,KHUNG_GIO',identifier)
        result['trips']=get('SELECT MA_CHUYEN,MA_CHUYEN_GOC,MA_DICH_VU,GIAY_KHOI_HANH FROM CHUYEN_XE WHERE MA_HUONG=? ORDER BY GIAY_KHOI_HANH LIMIT 100',identifier)
        result['trip_count']=db.execute('SELECT count(*) FROM CHUYEN_XE WHERE MA_HUONG=?',(identifier,)).fetchone()[0]
    elif kind=='stops':
        result['patterns']=get('SELECT h.*,t.SO_HIEU_TUYEN,t.TEN_TUYEN,x.THU_TU FROM DIEM_DUNG_THEO_HUONG x JOIN HUONG_TUYEN h USING(MA_HUONG) JOIN TUYEN_DUONG t USING(MA_TUYEN) WHERE x.MA_DIEM_DUNG=? ORDER BY h.MA_HUONG,x.THU_TU',identifier)
        result['walks']=get('SELECT * FROM KET_NOI_DI_BO WHERE MA_DIEM_DAU=? OR MA_DIEM_CUOI=? ORDER BY KHOANG_CACH_MET,MA_KET_NOI LIMIT 100',identifier,identifier)
    else:
        result['stops']=get('SELECT * FROM DIEM_DUNG WHERE MA_DIEM_DUNG IN (?,?)',base[0]['MA_DIEM_DAU'],base[0]['MA_DIEM_CUOI'])
    return result


def handle(path, parts, q):
    tables=schema(path)
    if parts==['overview']:
        return overview(path)
    if parts==['schema'] or parts==['tables']:
        return {'tables':list(tables.values())}
    if len(parts)==3 and parts[0]=='tables':
        name=unquote(parts[1])
        if name not in tables:
            raise LookupError('Không có bảng này trong cơ sở dữ liệu.')
        t=tables[name]
        if parts[2]=='rows':
            return rows(path,t,q)
        if parts[2] in ('structure','relationships','sql'):
            return t
    if len(parts)==2 and parts[0] in ('routes','stops','patterns','walks'):
        identifier=integer({'id':[parts[1]]},'id',0,1,2**31-1)
        with closing(connect(path)) as db:
            return details(db,parts[0],identifier)
    raise LookupError('Không tìm thấy tài nguyên.')
