"""Run in the demo container via docker exec -i hanoi-bus-dss python - < qa/audit_database_v2.py."""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

FILE = Path('database/xe_buyt_ha_noi.sqlite3')
# Cross-check every (trip, position) both ways, including missing first/last rows.
CHECKS = {
    'wrong_position': '''SELECT COUNT(*) FROM GIO_DUNG_CHUYEN g
        JOIN CHUYEN_XE c USING(MA_CHUYEN)
        LEFT JOIN DIEM_DUNG_THEO_HUONG p ON p.MA_HUONG=c.MA_HUONG AND p.THU_TU=g.THU_TU
        WHERE p.MA_HUONG IS NULL''',
    'missing_position_or_time': '''SELECT COUNT(*) FROM CHUYEN_XE c JOIN DIEM_DUNG_THEO_HUONG p USING(MA_HUONG)
        LEFT JOIN GIO_DUNG_CHUYEN g ON c.MA_CHUYEN=g.MA_CHUYEN AND g.THU_TU=p.THU_TU
        WHERE g.GIAY_DEN IS NULL OR g.GIAY_DI IS NULL''',
    'time_reversal': '''SELECT COUNT(*) FROM GIO_DUNG_CHUYEN g
        LEFT JOIN GIO_DUNG_CHUYEN n ON g.MA_CHUYEN=n.MA_CHUYEN AND n.THU_TU=g.THU_TU+1
        WHERE g.GIAY_DEN>g.GIAY_DI OR g.GIAY_DI>n.GIAY_DEN''',
    'nonconsecutive_segment': 'SELECT COUNT(*) FROM THOI_GIAN_CHANG WHERE THU_TU_CUOI<>THU_TU_DAU+1',
    'invalid_sequence': '''SELECT COUNT(*) FROM (SELECT h.MA_HUONG FROM HUONG_TUYEN h
        LEFT JOIN DIEM_DUNG_THEO_HUONG d USING(MA_HUONG) GROUP BY h.MA_HUONG
        HAVING MIN(d.THU_TU)<>1 OR MAX(d.THU_TU)<>h.SO_DIEM_DUNG OR COUNT(d.THU_TU)<>h.SO_DIEM_DUNG)'''
}


def audit(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA query_only=ON')
        def rows(sql):
            return [dict(r) for r in db.execute(sql)]
        tables={}
        for name,ddl in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT GLOB 'sqlite_*' ORDER BY name"):
            ix=rows(f'PRAGMA index_list("{name}")')
            for x in ix:
                x['fields']=rows('PRAGMA index_info("'+x['name']+'")')
            tables[name]=dict(sql=ddl,columns=rows(f'PRAGMA table_xinfo("{name}")'),indexes=ix,
                              fk=rows(f'PRAGMA foreign_key_list("{name}")'),count=db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0])
        out=dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),tables=tables,
                 fk_count=sum(len({f['id'] for f in t['fk']}) for t in tables.values()),
                 fk_rows=sum(len(t['fk']) for t in tables.values()),engine=sqlite3.sqlite_version,
                 integrity=[r[0] for r in db.execute('PRAGMA integrity_check')],fk_errors=rows('PRAGMA foreign_key_check'),
                 fk_enabled=db.execute('PRAGMA foreign_keys').fetchone()[0],
                 violations={k:db.execute(sql).fetchone()[0] for k,sql in CHECKS.items()})
        assert out['integrity']==['ok'] and not out['fk_errors'] and out['fk_enabled']==1
        assert not any(out['violations'].values()),out['violations']
        return out


if __name__=='__main__':
    print(json.dumps(audit(FILE),ensure_ascii=False,indent=2))
