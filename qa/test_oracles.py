"""Các mạng nhỏ tất định và đối chiếu TOPSIS Decimal."""
from collections import defaultdict
from datetime import date

import pytest

from demo.dinh_tuyen import Chuyen, DoThi, LichHuong, Nhan, them_nhan, topsis
from qa.run_acceptance import oracle


def net(edges, walking=()):
    g = object.__new__(DoThi)
    g.diem = {i:(str(i),21.,105.+i*.001) for i in range(20)}
    g.tuyen, g.huong, g.gia, g.diem_huong = {}, {}, {}, {}
    g.di_bo, g.vi_tri = defaultdict(list), defaultdict(list)
    schedules={}
    for h,stops,arr,dep,fare in edges:
        g.tuyen[h]=(str(h),str(h))
        g.huong[h]=(h,'đi')
        g.gia[h]=fare
        g.diem_huong[h]=stops
        schedules[h]=LichHuong([Chuyen(str(h),tuple(arr),tuple(dep),'LICH_NGUON')],len(stops))
        for k,s in enumerate(stops):
            g.vi_tri[s].append((h,k))
    for a,b,d,t in walking:
        g.di_bo[a].append((b,d,t))
    g.lich_ngay=lambda *args:schedules
    return g


def exhaustive(edges,o,d,t,limit,budget=35000,walk=(),walk_limit=0):
    found=set()

    def visit(stop,now,n,cost,distance):
        if n and stop==d:
            found.add(((now-t)/60,n-1,distance,cost))
        if n==limit+1:
            return
        ready=[(stop,now,distance)]
        if n:
            ready.extend((b,now+dt,distance+dist) for a,b,dist,dt in walk if a==stop and distance+dist<=walk_limit)
        for s,arrive,dist in ready:
            for _,seq,arr,dep,fare in edges:
                if cost+fare>budget:
                    continue
                for i,a in enumerate(seq):
                    if a==s and dep[i]>=arrive+60*bool(n):
                        for j in range(i+1,len(seq)):
                            visit(seq[j],arr[j],n+1,cost+fare,dist)

    visit(o,t,0,0,0)
    return {a for a in found if not any(a!=b and all(x<=y for x,y in zip(b,a)) for b in found)}


def compare(edges,*,o=0,d=4,t=100,limit=3,budget=35000,walk=(),walk_limit=0):
    g=net(edges,walk)
    opts,_,_=g._tim(g.diem[o][1:],g.diem[d][1:],t,date(2018,6,12),limit,walk_limit,budget,180,1)
    values={tuple(p[k] for k in 'TNDC') for p in opts}
    assert values==exhaustive(edges,o,d,t,limit,budget,walk,walk_limit)
    return opts


CHAIN=[(i+1,[i,i+1],[100+i*120,160+i*120],[100+i*120,160+i*120],7000) for i in range(4)]


@pytest.mark.parametrize('limit',range(4))
@pytest.mark.parametrize('destination',[1,2,3,4])
def test_chain(limit,destination):
    compare(CHAIN,d=destination,limit=limit)


@pytest.mark.parametrize('time',[99,100,101])
@pytest.mark.parametrize('budget',[6999,7000])
def test_last_departure_and_fare(time,budget):
    compare(CHAIN,d=1,t=time,budget=budget)


def test_loop_and_intermediate_departure():
    edges=[(1,[3,0,3,4],[50,95,130,160],[51,100,131,160],0)]
    result=compare(edges,t=100,budget=0)
    ride=result[0]['chang'][1]
    assert (ride['thu_tu_dau'],ride['thu_tu_cuoi'])==(2,4)
    assert not compare(edges,t=101,budget=0)
    assert not compare(edges,o=4,d=0,t=1,budget=0)


def test_walking_buffer_exact():
    walk=[(1,2,30,20)]
    for departure in [239,240,241]:
        edges=[CHAIN[0],(2,[2,4],[departure,300],[departure,300],7000)]
        r=compare(edges,walk=walk,walk_limit=30)
        assert bool(r)==(departure>=240)


def test_pareto_tradeoff_and_equal():
    edges=[(1,[0,4],[100,160],[100,160],7000),
           (2,[0,4],[100,180],[100,180],6000),
           (3,[0,4],[100,160],[100,160],7000),
           (4,[0,4],[100,190],[100,190],10000)]
    assert len(compare(edges))==2


def test_label_cap_sensitivity():
    tk={'nhan_cat_gioi_han':0}
    unlimited,limited=[],[]
    for i in range(6):
        n=Nhan(100+i*30,100-i*10,i*10,None,None)
        them_nhan(unlimited,n,100,tk,10)
        them_nhan(limited,n,100,tk,5)
    assert len(unlimited)==6 and len(limited)==5 and tk['nhan_cat_gioi_han']==1


def test_one_walking_link_limit():
    route=[CHAIN[0],(2,[3,4],[280,300],[280,300],0)]
    assert not compare(route,walk=[(1,2,10,10),(2,3,10,10)],walk_limit=20)
    assert compare(route,walk=[(1,3,20,20)],walk_limit=20)


@pytest.mark.parametrize('matrix',[[],[[43,0,650,10000]],[[1,0,0,0],[2,0,0,0]],[[1,0,3,4]]*2,
   [[43,0,650,10000],[38,1,350,20000],[46,0,200,10000],[40,1,150,20000]],
   [[4.3e7,0,650,10000],[3.8e7,1,350,20000],[4.6e7,0,200,10000],[4e7,1,150,20000]]])
@pytest.mark.parametrize('weights',[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1],
                                     [4,2,2.5,1.5],[1e308]*4,[1e-308]*4,[1e-308,1,0,0]])
def test_topsis_oracle(matrix,weights):
    ref=oracle(matrix,weights)
    for rows in (matrix,matrix[::-1]):
        out,calc=topsis([dict(zip('TNDC',r)) for r in rows],weights)
        assert calc['trong_so']==pytest.approx(ref['weights'],abs=1e-9)
        assert calc['chuan']==pytest.approx(ref['norms'],abs=1e-9)
        assert calc['ly_tuong_tot']==pytest.approx(ref['ideal'],abs=1e-9)
        assert calc['ly_tuong_xau']==pytest.approx(ref['anti_ideal'],abs=1e-9)
        for row in out:
            i=matrix.index([row[k] for k in 'TNDC'])
            for k,v in [('q','q'),('S_tot','S_plus'),('S_xau','S_minus')]:
                assert row[k]==pytest.approx(ref[v][i],abs=1e-9)
            assert 0<=row['q']<=1


@pytest.mark.parametrize('weights',[[0]*4,[1,-1,1,1],[float('inf'),0,1,1],[float('nan'),0,1,1],[],[1]])
def test_reject_weights(weights):
    with pytest.raises(ValueError):
        topsis([],weights)


@pytest.mark.parametrize('value',[-1,float('nan'),float('inf')])
def test_reject_criteria(value):
    with pytest.raises(ValueError):
        topsis([dict(T=value,N=0,D=0,C=0)],[1,2,3,4])


@pytest.mark.parametrize('trip_departure,expected',[(86339,False),(86340,True),(86410,True)])
def test_overnight_trip(trip_departure,expected):
    opts=compare([(1,[0,4],[trip_departure-5,86500],[trip_departure,86500],0)],
                 t=86340,budget=0)
    assert bool(opts)==expected
    if opts:
        assert opts[0]['gio_den']=='24:01:40'


def test_calendar_weekday_and_inclusive_date_range():
    g=object.__new__(DoThi)
    g.dich_vu={'weekday':(1,1,1,1,1,0,0,'2018-01-01','2018-12-31')}
    assert g.hoat_dong('weekday',date(2018,1,1))
    assert g.hoat_dong('weekday',date(2018,12,31))
    assert not g.hoat_dong('weekday',date(2017,12,29))
    assert g.hoat_dong('weekday',date(2018,6,11))
    assert g.hoat_dong('weekday',date(2018,6,12))
    assert not g.hoat_dong('weekday',date(2018,6,16))
    assert not g.hoat_dong('weekday',date(2018,6,17))
    assert not g.hoat_dong('weekday',date(2019,6,11))


@pytest.mark.parametrize('limit,valid',[(16,True),(16-1/60,False)])
def test_travel_time_exact_limit(limit,valid):
    edges=[(1,[0,4],[100,1060],[100,1060],0)]
    g=net(edges)
    result,_,_=g._tim(g.diem[0][1:],g.diem[4][1:],100,date(2018,6,12),0,0,0,limit,1)
    assert bool(result)==valid


def test_overtaking_and_simultaneous_departures():
    first=Chuyen('first',(90,140,190),(100,150,190),'LICH_NGUON')
    second=Chuyen('second',(90,130,170),(100,140,170),'LICH_NGUON')
    later=Chuyen('late',(100,120,180),(110,130,180),'LICH_NGUON')
    schedule=LichHuong([first,second,later],3)
    assert [trip.ma for _,trip in schedule.tot_nhat(0,100)]==['late','second']
    assert [trip.ma for _,trip in schedule.tot_nhat(0,101)]==['late','late']
    assert [trip.ma for _,trip in schedule.tot_nhat(1,150)]==['first']
    assert not list(schedule.tot_nhat(1,151))


def test_access_radius_and_walking_budget():
    import math
    from demo.dinh_tuyen import khoang_cach
    g=net(CHAIN)
    o=(21.00005,105.)
    leg=6371000*math.radians(.00005)
    assert khoang_cach(o,g.diem[0][1:])==pytest.approx(leg)
    radius=khoang_cach(o,g.diem[0][1:])
    assert 0 not in g.gan(o,radius-1e-6,100)
    assert g.gan(o,radius,100)[0]==pytest.approx(leg*1.3)
    assert 0 not in g.gan(o,radius,leg*1.3-1e-6)
    out,_,_=g._tim(o,g.diem[1][1:],94,date(2018,6,12),0,10,7000,15,10)
    assert out[0]['D']==pytest.approx(leg*1.3)
    assert out[0]['chang'][0]['giay']==pytest.approx(leg*1.3/1.33)


def test_equal_score_secondary_criteria():
    data=[dict(T=15,N=0,D=4,C=7000),dict(T=15,N=0,D=2,C=9000)]
    out,_=topsis(data,[1,0,0,0])
    assert [(p['q'],p['D']) for p in out]==[(.5,2),(.5,4)]
