"""Tra cứu Photon theo yêu cầu gửi rõ ràng, với giới hạn và bộ nhớ đệm."""
from collections import OrderedDict
import json
import math
import os
from pathlib import Path
import sqlite3
from contextlib import closing
from threading import Lock
from time import monotonic, time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

BBOX = (105.2, 20.4, 106.4, 21.7)
_LOCK = Lock()
_CACHE = OrderedDict()
_last_request = float('-inf')


class GeocodingUnavailable(Exception):
    pass


def parse_features(payload):
    places = []
    for feature in payload['features'][:6]:
        geometry, p = feature['geometry'], feature['properties']
        if geometry.get('type') != 'Point':
            continue
        lon, lat = geometry['coordinates']
        if not (math.isfinite(lon) and math.isfinite(lat) and BBOX[0]<=lon<=BBOX[2] and BBOX[1]<=lat<=BBOX[3]):
            continue
        street = p.get('street') or p.get('name')
        address = ' '.join(str(x) for x in (p.get('housenumber'), street) if x)
        name = str(p.get('name') or address or p.get('district') or p.get('city') or 'Điểm trên bản đồ')
        if p.get('housenumber') and address:
            name=address
        context=', '.join(dict.fromkeys(str(p[k]) for k in ('district','city','state') if p.get(k)))
        places.append({'ten':name[:180],'mo_ta':context[:180],'vi_do':lat,'kinh_do':lon})
    return places


def disk_cache(key, value=None):
    folder=os.getenv('HANOIBUS_CACHE_DIR')
    if not folder:
        return None
    path=Path(folder)/'photon.sqlite3'
    try:
        with closing(sqlite3.connect(path,timeout=.5)) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('CREATE TABLE IF NOT EXISTS cache (request TEXT PRIMARY KEY, stamp REAL, result TEXT)')
            lookup=json.dumps(key,ensure_ascii=False)
            if value is None:
                row=db.execute('SELECT result FROM cache WHERE request=? AND stamp>?',(lookup,time()-86400)).fetchone()
                return json.loads(row[0]) if row else None
            db.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(lookup,time(),json.dumps(value,ensure_ascii=False)))
            db.execute('DELETE FROM cache WHERE request IN (SELECT request FROM cache ORDER BY stamp DESC LIMIT -1 OFFSET 500)')
    except (OSError, sqlite3.Error, ValueError):
        return None


def geocode(query):
    global _last_request
    query=' '.join(query.split())
    if not 3<=len(query)<=160:
        raise ValueError('Nhập địa chỉ từ 3 đến 160 ký tự.')
    endpoint=os.getenv('HANOIBUS_GEOCODER', 'https://photon.komoot.io/api/')
    if urlsplit(endpoint).scheme!='https':
        raise GeocodingUnavailable('Tra cứu trực tuyến đang tắt. Hãy chọn kết quả cục bộ hoặc đặt ghim.')
    key=endpoint,query.casefold()
    with _LOCK:
        now=monotonic()
        if key in _CACHE and now-_CACHE[key][0]<86400:
            _CACHE.move_to_end(key)
            return _CACHE[key][1]
        saved=disk_cache(key)
        if saved is not None:
            return saved
        if now-_last_request<1.1:
            raise GeocodingUnavailable('Hãy đợi một giây rồi tìm trực tuyến lại.')
        _last_request=now
    params=urlencode({'q':query,'limit':6,'bbox':','.join(map(str,BBOX)),'lat':21.0285,'lon':105.8542})
    try:
        req=Request(endpoint+'?'+params,headers={'User-Agent':'HanoiBusDSS/2.0 (local university demonstration)','Accept':'application/json'})
        with urlopen(req,timeout=4) as response:
            results=parse_features(json.loads(response.read(512*1024)))
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise GeocodingUnavailable('Tìm địa chỉ trực tuyến tạm thời không khả dụng. Hãy chọn điểm cục bộ hoặc đặt ghim.') from err
    with _LOCK:
        disk_cache(key,results)
        _CACHE[key]=(monotonic(),results)
        _CACHE.move_to_end(key)
        while len(_CACHE)>128:
            _CACHE.popitem(last=False)
    return results
