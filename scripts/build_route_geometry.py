"""Dựng nét tuyến minh họa từ cache OSM, không sửa dữ liệu và không gọi mạng."""
import gzip
import heapq
import json
import math
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'busway'}
ALLOWED = MAIN | {road+'_link' for road in MAIN} | {'residential', 'unclassified', 'living_street', 'road'}


def xy(point):
    lon, lat = point
    return lon * 103800, lat * 111200


def direction(tags):
    sign = tags.get('oneway:bus', tags.get('oneway:psv', tags.get('oneway')))
    if sign in ('no', '0', 'false'):
        return 0
    if sign == '-1':
        return -1
    if sign in ('yes', '1', 'true') or tags.get('junction') in ('roundabout','circular') or tags.get('highway') == 'motorway':
        return 1
    return 0


def bus_allowed(tags):
    access = next((tags[k] for k in ('bus','psv','motor_vehicle','vehicle','access') if k in tags), '')
    return tags.get('highway') in ALLOWED and access not in ('no', 'private', 'agricultural', 'forestry')


def path_between(graph, metric, a, b, starts, ends):
    """Multi-source A*: phạt snap xa và ưu tiên nhẹ đường cấp cao."""
    if not starts or not ends:
        return None
    direct = math.dist(a,b)
    limit = max(250, direct*2.5+150)
    goals = dict(ends)
    best = {n:gap*2 for n,gap in starts}
    parent = {}
    queue = [(cost + math.dist(metric[n], b), cost, n) for n,cost in best.items()]
    heapq.heapify(queue)
    target, bound = None, limit
    while queue:
        lower, cost, node = heapq.heappop(queue)
        if lower >= bound:
            break
        if cost != best[node]:
            continue
        if node in goals and cost+goals[node]*2 < bound:
            target,bound=node,cost+goals[node]*2
        for nxt, weight in graph.get(node, ()):
            new = cost+weight
            estimate = new+math.dist(metric[nxt],b)
            if new < best.get(nxt, math.inf) and estimate < bound:
                best[nxt]=new
                parent[nxt]=node
                heapq.heappush(queue,(estimate,new,nxt))
    if target is None:
        return None
    result=[target]
    while result[-1] in parent:
        result.append(parent[result[-1]])
    return result[::-1] if len(result)>1 else None


def load_graph():
    nodes, ways = {}, {}
    for path in sorted((ROOT/'data/raw/osm').glob('*.json.gz')):
        with gzip.open(path,'rt') as f:
            for el in json.load(f)['elements']:
                if el['type']=='node':
                    nodes[el['id']]=(el['lon'],el['lat'])
                elif el['type']=='way' and bus_allowed(el.get('tags',{})):
                    ways[el['id']]=(el['nodes'],el['tags'])
    metric={n:xy(p) for n,p in nodes.items()}
    graph=defaultdict(list)
    connected=set()
    for ids,tags in ways.values():
        sign=direction(tags)
        factor=1.12 if tags['highway'] not in MAIN and not tags['highway'].endswith('_link') else 1
        for a,b in zip(ids,ids[1:]):
            if a not in nodes or b not in nodes or a==b:
                continue
            cost=math.dist(metric[a],metric[b])*factor
            if sign>=0:
                graph[a].append((b,cost))
            if sign<=0:
                graph[b].append((a,cost))
            connected.update((a,b))
    return nodes, metric, graph, sorted(connected)


def local_streets():
    """Chọn một vị trí minh họa cho mỗi tên đường trong cache OSM."""
    streets={}
    for file in sorted((ROOT/'data/raw/osm').glob('*.json.gz')):
        with gzip.open(file,'rt') as stream:
            elements=json.load(stream)['elements']
        nodes={x['id']:(x['lon'],x['lat']) for x in elements if x['type']=='node'}
        for el in elements:
            tags=el.get('tags',{})
            name=tags.get('name:vi') or tags.get('name')
            if el['type']!='way' or not name or not bus_allowed(tags):
                continue
            coords=[nodes[n] for n in el['nodes'] if n in nodes]
            if len(coords)<2:
                continue
            lon,lat=coords[len(coords)//2]
            if not (105.2<=lon<=106.4 and 20.4<=lat<=21.7):
                continue
            key=name.casefold()
            distance=math.dist(xy((lon,lat)),xy((105.83,21.028)))
            if key not in streets or distance<streets[key][0]:
                streets[key]=(distance,[name,round(lon,6),round(lat,6)])
    return [streets[k][1] for k in sorted(streets)]


def main():
    from scipy.spatial import cKDTree
    nodes, metric, graph, connected=load_graph()
    index=cKDTree([metric[n] for n in connected])
    with closing(sqlite3.connect((ROOT/'database/xe_buyt_ha_noi.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        points={n:(x,y) for n,x,y in db.execute('SELECT MA_DIEM_DUNG,KINH_DO,VI_DO FROM DIEM_DUNG')}
        rows=db.execute('SELECT MA_HUONG,THU_TU,MA_DIEM_DUNG FROM DIEM_DUNG_THEO_HUONG ORDER BY 1,2').fetchall()
    snapped={}
    for stop,point in points.items():
        distances,indices=index.query(xy(point),k=8,distance_upper_bound=85)
        snapped[stop]=[(connected[i],float(d)) for d,i in zip(distances,indices) if math.isfinite(d)]
    segments={}
    fallback=0
    saved={}
    for (h,seq,a),(k,_,b) in zip(rows,rows[1:]):
        if h!=k:
            continue
        key=points[a],points[b]
        if key not in saved:
            route=path_between(graph,metric,xy(points[a]),xy(points[b]),snapped[a],snapped[b])
            saved[key]=[[round(c,6) for c in nodes[n]] for n in route] if route else None
        if saved[key]:
            segments[f'{h}:{seq}']=saved[key]
        else:
            fallback+=1
    output=ROOT/'demo/static/route_geometry.json'
    output.write_text(json.dumps({'method':'OSM_APPROX','segments':segments,'fallback':fallback},separators=(',',':')))
    streets=local_streets()
    (ROOT/'demo/static/street_index.json').write_text(json.dumps(streets,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print(f'{len(streets)} tên đường cục bộ')
    print(f'{len(connected)} nút đường, {len(segments)} chặng khớp, {fallback} chặng dự phòng, {output.stat().st_size} byte')


if __name__=='__main__':
    main()
