"""Lọc và chọn cách trình bày trên tập ứng viên đã kiểm tra ràng buộc."""
from collections import defaultdict
from hashlib import sha256
from os import getenv

CRITERIA = 'TNDC'
EPS = 1e-8
DISPLAY_LIMIT = 6
DISPLAY_DETOUR_RATIO = 1.6
DISPLAY_DETOUR_MINUTES = 15


def vector(journey):
    return tuple(journey[k] for k in CRITERIA)


def dominates(a, b):
    x, y = vector(a), vector(b)
    return all(i <= j for i,j in zip(x,y)) and any(i < j-EPS for i,j in zip(x,y))


def journey_key(journey):
    return tuple((s['loai'], s.get('ma_huong'), s.get('thu_tu_dau'), s.get('thu_tu_cuoi'),
                  s.get('ma_chuyen'), s.get('ma_dau'), s.get('ma_cuoi'), s.get('bat_dau'), s.get('ket_thuc'))
                 for s in journey['chang'])


def deduplicate(journeys):
    """Bỏ trùng dấu vết; bỏ bản gần trùng chậm hơn, đi bộ nhiều hơn, cùng giá."""
    seen = set()
    by_sequence = defaultdict(list)
    clean = []
    for j in sorted(journeys, key=vector):
        key = journey_key(j)
        if key in seen:
            continue
        seen.add(key)
        variants = by_sequence[tuple(j['tuyen'])]
        if any(x['C']==j['C'] and j['T']-x['T']<=1 and -EPS<=j['D']-x['D']<=60 for x in variants):
            continue
        record = dict(j, id_hanh_trinh=sha256(repr(key).encode()).hexdigest()[:24])
        clean.append(record)
        variants.append(record)
    return clean, len(journeys)-len(clean)


def eligible(journeys, pareto):
    """Chấp nhận vector bằng nhau. Các phép đo dùng cùng quy tắc sai số."""
    front = []
    for candidate in sorted(journeys, key=vector):
        if any(dominates(other,candidate) for other in front):
            continue
        front = [other for other in front if not dominates(candidate,other)]
        front.append(candidate)
    return (front if pareto else journeys), front


def display_order(ranked, pareto, limit=DISPLAY_LIMIT, detour_ratio=None):
    """Đề xuất, các cực trị và tuyến khác nhau; hạng TOPSIS giữ nguyên."""
    if detour_ratio is None:
        try:
            detour_ratio=float(getenv('HANOIBUS_DISPLAY_DETOUR_RATIO',DISPLAY_DETOUR_RATIO))
        except ValueError:
            detour_ratio=DISPLAY_DETOUR_RATIO
        if not 1<=detour_ratio<=3:
            detour_ratio=DISPLAY_DETOUR_RATIO
    if not ranked:
        return [], 0
    if pareto:
        return [r['hang'] for r in ranked], min(limit,len(ranked))
    display = []
    sequences = set()

    def add(record):
        if record['hang'] in display:
            return
        display.append(record['hang'])
        sequences.add(tuple(record['tuyen']))

    fastest = min(r['T'] for r in ranked)
    limit_time = max(detour_ratio * fastest, fastest + DISPLAY_DETOUR_MINUTES)
    shortlist = [r for r in ranked if r['T']<=limit_time]
    add(ranked[0])
    for criterion in ('T','C','D','N'):
        best = min(r[criterion] for r in shortlist)
        matches = [r for r in shortlist if r[criterion]==best]
        if any(r['hang'] in display for r in matches):
            continue
        add(next((r for r in matches if tuple(r['tuyen']) not in sequences), matches[0]))
    for record in shortlist:
        if len(display)>=limit:
            break
        if tuple(record['tuyen']) not in sequences:
            add(record)
    return display + [r['hang'] for r in ranked if r['hang'] not in display], len(display)

