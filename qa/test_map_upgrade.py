from scripts.build_route_geometry import bus_allowed, direction, path_between


def test_bus_direction_and_access():
    assert direction({'highway':'primary','oneway':'-1'})==-1
    assert direction({'highway':'primary','oneway':'yes','oneway:bus':'no'})==0
    assert direction({'highway':'primary','junction':'roundabout'})==1
    assert not bus_allowed({'highway':'residential','motor_vehicle':'private'})
    assert bus_allowed({'highway':'residential','motor_vehicle':'no','bus':'yes'})


def test_path_respects_edges_and_bounds():
    coords={0:(0,0),1:(10,0),2:(20,0),3:(10,500)}
    graph={0:[(1,10)],1:[(2,10)],2:[(3,500)],3:[(0,500)]}
    assert path_between(graph,coords,coords[0],coords[2],[(0,0)],[(2,0)])==[0,1,2]
    assert path_between(graph,coords,coords[2],coords[0],[(2,0)],[(0,0)]) is None


def test_schema_composite_and_optional_relationships():
    from demo.kham_pha_csdl import schema, rows
    from demo.dinh_tuyen import GOC
    path=GOC/'database/xe_buyt_ha_noi.sqlite3'
    tables=schema(path)
    core={name for name,t in tables.items() if t['core']}
    assert len(core)==14
    assert {k for k,t in tables.items() if not t['core'] and not t['system']}==set(
        'THONG_TIN_BO_DU_LIEU DIEM_DUNG_CHI_TIET GIA_VE_CHI_TIET GIA_VE_TOAN_MANG PHAM_VI_TUYEN BAN_DO_MA NGUON_GOC_TRUONG'.split())
    assert all(f['target'] in core for name in core for f in tables[name]['foreign_keys'])
    rules=tables['THOI_GIAN_CHANG']['foreign_keys']
    assert sum(len(f['pairs'])==2 and f['target']=='DIEM_DUNG_THEO_HUONG' for f in rules)==2
    assert any(f['parent_min']==0 for f in tables['PHAM_VI_TUYEN']['foreign_keys'] if f['target']=='TUYEN_DUONG')
    assert any(f['children_max']==1 for f in tables['DIEM_DUNG_CHI_TIET']['foreign_keys'] if f['target']=='DIEM_DUNG')
    t=tables['TUYEN_DUONG']
    first=rows(path,t,{'size':['2'],'sort':['MA_TUYEN']})
    second=rows(path,t,{'size':['2'],'page':['2'],'sort':['MA_TUYEN']})
    assert first['total']==second['total'] and first['rows'][-1]['MA_TUYEN']<second['rows'][0]['MA_TUYEN']
    assert rows(path,t,{'filters':['{"SO_HIEU_TUYEN":"21B"}']})['total']==1
    for value in ({'sort':['MA_TUYEN; DROP TABLE TUYEN_DUONG']}, {'size':['101']}, {'filters':['{"bad":1}']}):
        try:
            rows(path,t,value)
        except ValueError:
            pass
        else:
            raise AssertionError(value)


def test_geocode_validation_and_persistence(tmp_path,monkeypatch):
    from demo.tim_dia_diem import parse_features,disk_cache
    feature=lambda x:{'geometry':{'type':'Point','coordinates':[x,21]},'properties':{'street':'Xuân Thủy','housenumber':'144'}}
    found=parse_features({'features':[feature(105.8),feature(100)]})
    assert len(found)==1 and found[0]['ten']=='144 Xuân Thủy'
    monkeypatch.setenv('HANOIBUS_CACHE_DIR',str(tmp_path))
    disk_cache(('provider','q'),found)
    assert disk_cache(('provider','q'))==found
