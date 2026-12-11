import pytest

from demo.dinh_tuyen import topsis
from demo.da_dang import dominates, eligible, deduplicate, display_order
from qa.run_acceptance import oracle


def journey(route, time, walking, cost, identifier=None):
    return dict(tuyen=[route], T=time, N=0, D=walking, C=cost,
                chang=[dict(loai='xe_buyt',ma_huong=identifier or route,ma_chuyen=route,thu_tu_dau=1,thu_tu_cuoi=2)])


@pytest.mark.parametrize('pareto', [False, True])
@pytest.mark.parametrize('weights', [[1,1,1,1], [1,0,0,0], [0,0,1,0]])
def test_filter_then_recalculate_topsis(pareto,weights):
    a,b,c,d=journey('A',25,500,7000),journey('B',26,500,8000),journey('C',25,500,7000),journey('D',30,200,9000)
    data=[a,b,c,d]
    assert dominates(a,b) and not dominates(a,c) and not dominates(c,a)
    selected, front=eligible(data,pareto)
    assert {x['tuyen'][0] for x in selected}==({'A','C','D'} if pareto else {'A','B','C','D'})
    assert len(front)==3
    ranked,_=topsis(selected,weights)
    ref=oracle([[r[k] for k in 'TNDC'] for r in ranked],weights)
    assert [r['q'] for r in ranked]==pytest.approx(ref['q'])


def test_duplicate_keeps_material_tradeoff_and_distinct_routes():
    a=journey('A',25,500,7000,1)
    near=journey('A',25.6,530,7000,2)
    tradeoff=journey('A',25.5,480,7000,3)
    other=journey('B',25,500,7000)
    picked,n=deduplicate([near,a,tradeoff,a,other])
    assert len(picked)==3 and n==2
    assert {x['chang'][0]['ma_huong'] for x in picked}=={1,3,'B'}


def test_empty_single_and_distinct_display():
    assert eligible([],True)==([],[])
    a=journey('A',25,500,7000)
    assert eligible([a],True)==([a],[a])
    ranked,_=topsis([a],[1,0,0,0])
    assert ranked[0]['q']==.5 and display_order(ranked,False)==([1],1)
    rows=[journey(route,25+i,500+i,7000+i,10+i) for i,route in enumerate('AAABCDE')]
    ranked,_=topsis(rows,[1,0,0,0])
    positions,_=display_order(ranked,False,limit=4)
    assert len({tuple(ranked[i-1]['tuyen']) for i in positions[:4]})==4
    assert positions[0]==1 and sorted(positions)==list(range(1,len(ranked)+1))


def test_direct_route_is_kept_even_if_dominated_at_destination():
    from demo.dinh_tuyen import NGAY_DEMO
    from qa.test_oracles import net

    g=net([(1,[0,4],[100,160],[100,160],7000),(2,[0,4],[105,180],[105,180],8000)])
    args=(g.diem[0][1:],g.diem[4][1:],100,NGAY_DEMO,0,0,8000,180,1)
    original,_,_=g._tim(*args)
    generated,_,_=g._tim(*args,truoc_pareto=True,gioi_han_nhan=10)
    assert {tuple(r['tuyen']) for r in original}=={('1',)}
    assert {tuple(r['tuyen']) for r in generated}=={('1',),('2',)}
