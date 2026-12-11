import collections
import re
import sqlite3
from contextlib import closing

import pytest

from qa.run_acceptance import ROOT


DBS=['xe_buyt_ha_noi.sqlite3','xe_buyt_ha_noi_mo_phong.sqlite3']


@pytest.fixture(params=DBS)
def db(request):
    with closing(sqlite3.connect((ROOT/'database'/request.param).as_uri()+'?mode=ro',uri=True)) as conn:
        yield conn


def test_erd_columns_and_foreign_keys(db):
    erd=(ROOT/'database/so_do_ERD.mmd').read_text()
    actual={}
    fk=set()
    for name, in db.execute("select name from sqlite_master where type='table' and name not glob 'sqlite_*'"):
        actual[name]={r[1] for r in db.execute(f'pragma table_info("{name}")')}
        groups=collections.defaultdict(list)
        for n,i,parent,src,dst,*_ in db.execute(f'pragma foreign_key_list("{name}")'):
            groups[n,parent].append((i,src,dst))
        for (_,parent),rows in groups.items():
            a,b=zip(*[(src,dst) for _,src,dst in sorted(rows)])
            fk.add((parent,name,tuple(a),tuple(b)))
    expected={n:set(re.findall(r'^\s+\w+\s+(\w+)',body,re.M)) for n,body in re.findall(r'^    (\w+) \{\n(.*?)^    \}',erd,re.M|re.S)}
    relationships={(parent,child,tuple(src.split(', ')),tuple(dst.split(', '))) for parent,child,src,dst in
                   re.findall(r'^    (\w+) \|\|--o\{ (\w+) : "\((.*?)\) -> \((.*?)\)"',erd,re.M)}
    assert actual==expected
    assert fk==relationships


@pytest.mark.parametrize('sql,expected',[
    ("update THOI_GIAN_CHANG set THU_TU_CUOI=THU_TU_DAU+2 where rowid=(select min(rowid) from THOI_GIAN_CHANG)",'CHECK'),
    ("update THOI_GIAN_CHANG set THU_TU_DAU=99999,THU_TU_CUOI=100000 where rowid=(select min(rowid) from THOI_GIAN_CHANG)",'FOREIGN KEY'),
    ("update DIEM_DUNG set VI_DO=91 where MA_DIEM_DUNG=(select min(MA_DIEM_DUNG) from DIEM_DUNG)",'CHECK'),
    ("update DIEM_DUNG set TEN_DIEM_DUNG=null where MA_DIEM_DUNG=(select min(MA_DIEM_DUNG) from DIEM_DUNG)",'NOT NULL'),
    ("insert into DIEM_DUNG_THEO_HUONG select * from DIEM_DUNG_THEO_HUONG limit 1",'UNIQUE'),
    ("update KET_NOI_DI_BO set MA_DIEM_CUOI=MA_DIEM_DAU where rowid=(select min(rowid) from KET_NOI_DI_BO)",'CHECK'),
])
def test_reject_invalid_writes_in_memory(db,sql,expected):
    with closing(sqlite3.connect(':memory:')) as disposable:
        db.backup(disposable)
        disposable.execute('pragma foreign_keys=on')
        with pytest.raises(sqlite3.IntegrityError,match=expected):
            disposable.execute(sql)


def test_zero_walk_only_between_colocated_stops(db):
    results=db.execute('''select count(*)
        from KET_NOI_DI_BO k
        join DIEM_DUNG a on a.MA_DIEM_DUNG=k.MA_DIEM_DAU
        join DIEM_DUNG b on b.MA_DIEM_DUNG=k.MA_DIEM_CUOI
        where (KHOANG_CACH_MET=0 or THOI_GIAN_GIAY=0)
        and (KHOANG_CACH_MET<>0 or THOI_GIAN_GIAY<>0 or a.VI_DO<>b.VI_DO or a.KINH_DO<>b.KINH_DO)''').fetchone()
    assert results==(0,)


def test_trip_positions_and_complete_monotonic_times(db):
    from qa.audit_database_v2 import CHECKS
    for label, sql in CHECKS.items():
        assert db.execute(sql).fetchone()[0]==0, label


def test_application_schema_matches_current_ddl(db):
    with closing(sqlite3.connect(':memory:')) as rebuilt:
        rebuilt.executescript((ROOT/'database/schema_sqlite.sql').read_text())
        assert rebuilt.execute('PRAGMA foreign_keys').fetchone()==(1,)
        query="SELECT name,sql FROM sqlite_master WHERE type IN ('table','index') AND name NOT GLOB 'sqlite_*'"
        assert dict(db.execute(query))==dict(rebuilt.execute(query))
