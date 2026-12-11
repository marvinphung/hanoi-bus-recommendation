"""Chuyển bản sao SQLite V2 sang V3. Dùng cùng phép chiếu cột với pipeline."""
from pathlib import Path
import argparse
import sqlite3
from contextlib import closing

import pandas as pd

from common import (DB_REAL, DB_SYNTHETIC, DATABASE, PROCESSED, SYNTHETIC,
                    metadata_dir, write_json, ROOT, CORE_TABLES)
from build_database import write_sqlite, export_csv, sqlite_to_pg_schema, pg_seed

DETAILS = {
    "DIEM_DUNG": ("DIEM_DUNG_CHI_TIET", ["MA_DIEM_DUNG", "VI_TRI_PHAM_VI", "TRANG_THAI_TEN", "TRANG_THAI_TOA_DO"]),
    "BANG_GIA_VE": ("GIA_VE_CHI_TIET", ["MA_GIA_VE", "TRANG_THAI", "PHAM_VI_TINH", "HIEU_LUC_TU", "HIEU_LUC_DEN"]),
}


def prepare(ds, db):
    dest = metadata_dir(db)
    dest.mkdir(parents=True, exist_ok=True)
    info = dict(ds['THONG_TIN_BO_DU_LIEU'].itertuples(index=False, name=None))
    info['SCHEMA_VERSION'] = "3"
    write_json(dest/'thong_tin_bo_du_lieu.json', info)
    write_json(dest/'nguon_du_lieu.json', ds['NGUON_DU_LIEU'].to_dict('records'))
    for name in ('BAN_DO_MA','PHAM_VI_TUYEN','NGUON_GOC_TRUONG','GIA_VE_CHI_TIET',
                 'DIEM_DUNG_CHI_TIET','GIA_VE_TOAN_MANG'):
        ds[name].to_csv(dest/(name.lower()+'.csv'), index=False)
    ds['THOI_GIAN_CHANG'][['MA_CHANG','MA_HUONG','THU_TU_DAU','KC_HAVERSINE_M',
                          'THOI_GIAN_NGUON_PHUT','SO_QUAN_SAT','CANH_BAO']].to_csv(dest/'kiem_tra_chang.csv',index=False)
    ds['KET_NOI_DI_BO'][['MA_KET_NOI','KHOANG_CACH_THANG_MET','CANH_BAO']].to_csv(dest/'kiem_tra_di_bo.csv',index=False)
    for name, (detail, fields) in DETAILS.items():
        ds[name] = ds[name].merge(ds[detail][fields], on=fields[0], how='left', validate='one_to_one')


def migrate(src, db, csv_dir):
    if src.resolve() == db.resolve():
        raise ValueError("Cần chỉ định bản sao V2 riêng, không dùng tệp đích")
    with closing(sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        if len(names)!=21 or conn.execute('SELECT COUNT(*) FROM NGOAI_LE_LICH').fetchone()[0]:
            raise ValueError('Yêu cầu CSDL V2 gồm 21 bảng và không có ngoại lệ lịch')
        ds={t:pd.read_sql_query(f'SELECT * FROM "{t}"',conn) for t in names}
    before={t:len(df) for t,df in ds.items()}
    prepare(ds,db)
    counts=write_sqlite(ds,db,{t:before[t] for t in CORE_TABLES})
    export_csv(db,csv_dir)
    for t in set(names)-set(CORE_TABLES):
        (csv_dir/(t+'.csv')).unlink(missing_ok=True)
    (DATABASE/('seed_postgresql.sql' if db==DB_REAL else 'seed_postgresql_mo_phong.sql')).write_text(pg_seed(csv_dir))
    write_json(ROOT/'reports/final_v3'/f'{db.stem}_counts.json',dict(before=before,after=counts))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup',type=Path,help='Thư mục bản sao hai tệp SQLite V2')
    args=parser.parse_args()
    for db,folder in [(DB_REAL,PROCESSED),(DB_SYNTHETIC,SYNTHETIC)]:
        migrate(args.backup/db.name,db,folder)
    (DATABASE/'schema_postgresql.sql').write_text(sqlite_to_pg_schema())
