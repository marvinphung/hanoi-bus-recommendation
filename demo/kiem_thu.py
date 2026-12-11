"""Kiểm thử demo bằng thư viện chuẩn: python -m demo.kiem_thu."""
from contextlib import closing
import json, math, sqlite3, unittest
from .dinh_tuyen import DoThi, NGAY_DEMO, doc_gio, topsis, Chuyen, LichHuong, GOC
from . import may_chu

class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        may_chu.nap();cls.g=may_chu.G
        cls.sc={s['ma_kich_ban']:s for s in may_chu.INIT['kich_ban'] if s['ma_kich_ban'].startswith('KB')}
    def payload(self,k='KB02',**extra):
        s=self.sc[k];p={'diem_di':[s['diem_di']['vi_do'],s['diem_di']['kinh_do']],'diem_den':[s['diem_den']['vi_do'],s['diem_den']['kinh_do']],'gio':s['gio_khoi_hanh_du_kien'],'di_bo':1600,'chuyen_tuyen':2,'ngan_sach':35000,'thoi_gian':180,'ban_kinh':600,'trong_so':[40,20,25,15]};p.update(extra);return p
    def test_01_db(self):
        with closing(sqlite3.connect(self.g.tep.as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('PRAGMA foreign_keys=ON')
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
        self.assertEqual(self.g.thong_ke['tuyen'],102);self.assertEqual(self.g.thong_ke['diem_dung'],6864)
    def test_02_topsis(self):
        rows=[dict(T=1,N=0,D=2,C=10),dict(T=3,N=0,D=2,C=10)]
        out,_=topsis(rows,[1,1,1,1]);self.assertEqual([x['q'] for x in out],[1.,0.]);self.assertEqual(topsis(rows[:1],[1,1,1,1])[0][0]['q'],.5)
        with self.assertRaises(ValueError):topsis(rows,[0,0,0,0])
    def test_03_overtaking(self):
        a=Chuyen('A',(0,20,40),(0,20,40),'LICH_NGUON');b=Chuyen('B',(5,12,25),(5,12,25),'LICH_NGUON')
        self.assertEqual([x.ma for _,x in LichHuong([a,b],3).tot_nhat(0,0)],['B','B'])
    def test_04_rerank(self):
        a=may_chu.tim_kiem(self.payload())['phuong_an'];b=may_chu.tim_kiem(self.payload(trong_so=[90,2,4,4]))['phuong_an']
        self.assertGreater(len(a),1);self.assertEqual(a[0]['tuyen'],['03A']);self.assertEqual(b[0]['tuyen'],['25'])
        self.assertEqual({tuple(x[k] for k in 'TNDC') for x in a},{tuple(x[k] for k in 'TNDC') for x in b})
    def test_05_constraints(self):
        for p in [self.payload(chuyen_tuyen=0,di_bo=650,ngan_sach=8000),self.payload(ngan_sach=0)]:
            a=may_chu.tim_kiem(p)['phuong_an'];self.assertTrue(all(x['N']<=p['chuyen_tuyen'] and x['D']<=p['di_bo']+1e-6 and x['C']<=p['ngan_sach'] for x in a))
            if p['ngan_sach']==0:self.assertFalse(a)
    def test_06_public_search_fields(self):
        with self.assertRaisesRegex(ValueError, 'không được hỗ trợ'):
            may_chu.tim_kiem(self.payload(vo_hieu=[next(iter(self.g.tuyen))]))
        events=[]
        may_chu.tim_kiem(self.payload(loc_pareto=True), events.append)
        self.assertNotIn('tuyen_ngung', json.dumps(events))
        self.assertNotIn('tuyen', may_chu.INIT)
    def test_07_outside_hours(self):
        self.assertFalse(may_chu.tim_kiem(self.payload('KB11'))['phuong_an'])
    def test_08_source_only(self):
        a=may_chu.tim_kiem(self.payload(che_do='nguon'))['phuong_an'];self.assertTrue(a);self.assertTrue(all(not x['co_lich_uoc_luong'] for x in a))
    def test_09_all_scenarios(self):
        rows=[];lich=self.g.lich_ngay(); trips={(h,t.ma):t for h,l in lich.items() for t in l.trs}
        for k in self.sc:
            p=self.payload(k);res=may_chu.tim_kiem(p);a=res['phuong_an'];
            self.assertEqual(bool(a),k not in ('KB08','KB11'),k)
            for x in a:
                self.assertTrue(0<=x['q']<=1);self.assertLessEqual(x['D'],1600+1e-6);self.assertLessEqual(x['C'],35000);self.assertLessEqual(x['N'],2);self.assertLessEqual(x['T'],180);self.assertAlmostEqual(sum(x['thanh_phan_phut'].values()),x['T'],places=6)
                bus=[c for c in x['chang'] if c['loai']=='xe_buyt'];walk=[c for c in x['chang'] if c['loai']=='di_bo'];self.assertEqual(x['N'],len(bus)-1);self.assertEqual(x['C'],sum(c['gia'] for c in bus));self.assertAlmostEqual(x['D'],sum(c['khoang_cach'] for c in walk),places=6)
                prev=doc_gio(p['gio']);last_stop=None
                for c in x['chang']:
                    start=doc_gio(c['bat_dau']);end=doc_gio(c['ket_thuc']);self.assertGreaterEqual(start,prev);self.assertGreaterEqual(end,start);self.assertEqual(c['ma_dau'],last_stop);last_stop=c['ma_cuoi'];prev=end
                    if c['loai']=='xe_buyt':
                        seq=self.g.diem_huong[c['ma_huong']];st=[s['ma'] for s in c['diem_dung']];idx=c['thu_tu_dau']-1;self.assertEqual(seq[idx:idx+len(st)],st);tr=trips[c['ma_huong'],c['ma_chuyen']];self.assertEqual(tr.di[idx],start);self.assertEqual(tr.den[c['thu_tu_cuoi']-1],end)
                    elif c['ma_dau'] is not None and c['ma_cuoi'] is not None:self.assertTrue(any(b==c['ma_cuoi'] and abs(d-c['khoang_cach'])<1e-6 for b,d,t in self.g.di_bo[c['ma_dau']]))
                self.assertIsNone(last_stop)
            for i,x in enumerate(a):
                for j,y in enumerate(a):
                    if i!=j:self.assertFalse(all(y[z]<=x[z]+1e-8 for z in 'TNDC'))
            top=a[0] if a else None;rows.append({'kich_ban':k,'so_phuong_an':len(a),'tuyen_de_xuat':top['tuyen'] if top else [],'T':top['T'] if top else None,'N':top['N'] if top else None,'D':top['D'] if top else None,'C':top['C'] if top else None,'q':top['q'] if top else None,'thoi_gian_ms':res['thong_ke']['thoi_gian_phan_hoi_ms'],'thong_bao':res['thong_bao']})
        output=GOC/'reports/qa/evidence/scenarios/unittest.json'
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    def test_10_bad_input(self):
        for extra in ({'trong_so':[0,0,0,0]},{'di_bo':-1},{'chuyen_tuyen':1.5},{'gio':'26:00'},{'diem_di':[99,99]}):
            with self.assertRaises(ValueError):may_chu.tim_kiem(self.payload(**extra))

    def test_11_workflow_trace(self):
        events=[]; r=may_chu.tim_kiem(self.payload(),events.append)
        done={e['nut']:e['du_lieu'] for e in events if e['trang_thai']=='done'}
        self.assertEqual(list(done),['vao','csdl','tram','tim','pareto','topsis','ra'])
        self.assertEqual(done['pareto']['so_pareto'],len(r['phuong_an']))
        self.assertEqual(done['tim']['so_ung_vien'],sum(x['ung_vien_moi'] for x in done['tim']['cac_vong']))
        self.assertEqual(done['ra']['de_xuat']['q'],r['phuong_an'][0]['q'])
        self.assertEqual(done['topsis']['ma_tran'][0]['q'],r['phuong_an'][0]['q'])
        self.assertEqual([e['ms'] for e in events],sorted(e['ms'] for e in events))
        self.assertEqual(r['phuong_an'],may_chu.tim_kiem(self.payload())['phuong_an'])
    def test_12_workflow_empty(self):
        for k in ('KB08','KB11'):
            events=[];r=may_chu.tim_kiem(self.payload(k),events.append)
            self.assertFalse(r['phuong_an'])
            self.assertTrue(any(e['nut']=='topsis' and e['trang_thai']=='skipped' for e in events))
            self.assertEqual(events[-1]['nut'],'ra');self.assertIsNone(events[-1]['du_lieu']['de_xuat'])

if __name__=='__main__':unittest.main(verbosity=2)
