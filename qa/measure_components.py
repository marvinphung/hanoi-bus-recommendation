"""Đo đọc/dựng đồ thị, lập lịch và TOPSIS riêng biệt."""
import gc
import json
import math
import resource
import statistics
import time

from demo.dinh_tuyen import DoThi, NGAY_DEMO, topsis
from qa.run_acceptance import OUT, dump, table


def main():
    ref=json.loads((OUT/'TOPSIS_REFERENCE.json').read_bytes())['KB02-lai']
    matrix=ref['response']['phuong_an']
    rows=[]
    groups={}
    def measure(name,n,fn):
        values=[]
        for i in range(n):
            start=time.perf_counter()
            fn()
            ms=(time.perf_counter()-start)*1000
            values.append(ms)
            rows.append(dict(id=i,group=name,ms=ms))
        s=sorted(values)
        groups[name]=dict(n=n,min=s[0],median=statistics.median(s),p95=s[math.ceil(.95*n)-1],max=s[-1])
    measure('sqlite_load_and_graph',20,DoThi)
    graph=DoThi()
    def schedule():
        DoThi.lich_ngay.cache_clear()
        graph.lich_ngay(NGAY_DEMO,'lai')
    measure('hybrid_schedule_index',20,schedule)
    gc.collect()
    measure('topsis_kb02',200,lambda:topsis(matrix,[40,20,25,15]))
    dump('evidence/logs/COMPONENT_PERFORMANCE.json',dict(groups=groups,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          percentile='nearest-rank',clock='perf_counter',scope='same process; file system cache not flushed'))
    table('evidence/logs/COMPONENT_PERFORMANCE.csv',rows)


if __name__=='__main__':
    main()
