"""Tạo bản đồ nền đường chính offline từ dữ liệu OSM đã có, không gọi mạng."""
from contextlib import closing
import gzip,json,sqlite3
from pathlib import Path
GOC=Path(__file__).resolve().parents[1]

def main():
    with closing(sqlite3.connect(GOC/'database/xe_buyt_ha_noi.sqlite3')) as c:
        c.execute('PRAGMA foreign_keys=ON')
        x0,y0,x1,y1=c.execute('SELECT min(KINH_DO),min(VI_DO),max(KINH_DO),max(VI_DO) FROM DIEM_DUNG').fetchone()
    loai={'motorway':0,'trunk':0,'primary':1,'secondary':2,'tertiary':3}
    roads={}
    for p in sorted((GOC/'data/raw/osm').glob('*.gz')):
        with gzip.open(p,'rt',encoding='utf-8') as f: els=json.load(f)['elements']
        nodes={e['id']:(round(e['lon'],5),round(e['lat'],5)) for e in els if e['type']=='node'}
        for e in els:
            if e['type']!='way' or e['id'] in roads:continue
            tags=e.get('tags',{}); kind=tags.get('highway','')
            if kind not in loai:continue
            coords=[nodes[i] for i in e.get('nodes',[]) if i in nodes]
            if len(coords)<2 or not any(x0-.03<x<x1+.03 and y0-.03<y<y1+.03 for x,y in coords):continue
            roads[e['id']]=[loai[kind],coords]
    p=GOC/'demo/static/ban_do_nen.json';p.write_text(json.dumps({'nguon':'© OpenStreetMap contributors, ODbL; cache 2026-05-18','duong':list(roads.values())},separators=(',',':'),ensure_ascii=False),encoding='utf-8'); print(f'{len(roads)} đường, {p.stat().st_size/1e6:.1f} MB')
if __name__=='__main__':main()
