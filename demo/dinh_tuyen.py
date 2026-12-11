"""Đồ thị xe buýt có hướng và tìm hành trình đa tiêu chí theo vòng.
Chỉ đọc CSDL nguồn. Lịch demo mặc định 12/06/2018, vé lượt lịch sử.
"""
from __future__ import annotations
from contextlib import closing
from dataclasses import dataclass
from collections import defaultdict
from functools import lru_cache
from bisect import bisect_left
from datetime import date
from pathlib import Path
import math, sqlite3, time

GOC = Path(__file__).resolve().parents[1]
NGAY_DEMO = date(2018,6,12)
VAN_TOC_DI_BO = 1.33
HE_SO_DI_BO = 1.3
DEM_CHUYEN_TUYEN = 60
GIOI_HAN_NHAN = 5


def khoang_cach(a, b):
    lat1,lon1,lat2,lon2 = map(math.radians, (*a,*b))
    x=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371000*2*math.asin(math.sqrt(min(1,x)))


def gio(t):
    t=max(0,round(t)); h,r=divmod(t,3600); m,s=divmod(r,60)
    return f'{h:02d}:{m:02d}:{s:02d}'


def doc_gio(s):
    if not isinstance(s,str): raise ValueError('Giờ phải có dạng HH:MM.')
    p=s.split(':')
    if len(p) not in (2,3): raise ValueError('Giờ phải có dạng HH:MM.')
    h,m=map(int,p[:2]); sec=int(p[2]) if len(p)==3 else 0
    if not (0<=h<24 and 0<=m<60 and 0<=sec<60): raise ValueError('Giờ không hợp lệ.')
    return h*3600+m*60+sec


@dataclass(slots=True, frozen=True)
class Chuyen:
    ma: str
    den: tuple
    di: tuple
    nguon: str


@dataclass(slots=True, frozen=True)
class Nhan:
    thoi_diem: float
    di_bo: float
    tien: int
    truoc: Nhan | None
    chang: tuple | None
    huong_cu: int | None = None


def chiem_uu_the(a,b):
    return a.thoi_diem<=b.thoi_diem+1e-8 and a.di_bo<=b.di_bo+1e-8 and a.tien<=b.tien


def them_nhan(ds, n, moc, thong_ke, gioi_han=GIOI_HAN_NHAN):
    if any(chiem_uu_the(x,n) for x in ds): return False
    ds[:] = [x for x in ds if not chiem_uu_the(n,x)]
    ds.append(n)
    if len(ds)>gioi_han:
        # Giữ các cực trị và các nhãn có tổng chi phí chuẩn hóa tốt.
        thong_ke['nhan_cat_gioi_han']+=1
        giu=[]
        for key in (lambda x:x.thoi_diem,lambda x:x.di_bo,lambda x:x.tien):
            x=min(ds,key=key)
            if not any(y is x for y in giu): giu.append(x)
        for x in sorted(ds,key=lambda x:(x.thoi_diem-moc)/3600+x.di_bo/1000+x.tien/15000):
            if len(giu)>=gioi_han: break
            if not any(y is x for y in giu): giu.append(x)
        ds[:]=giu
    return any(x is n for x in ds)


class DoThi:
    def __init__(self, tep=GOC/'database/xe_buyt_ha_noi.sqlite3'):
        self.tep=Path(tep).resolve()
        with closing(sqlite3.connect(self.tep.as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('PRAGMA foreign_keys=ON')
            self.diem={i:(ten,lat,lon) for i,ten,lat,lon in c.execute('SELECT MA_DIEM_DUNG,TEN_DIEM_DUNG,VI_DO,KINH_DO FROM DIEM_DUNG')}
            self.tuyen={i:(so,ten) for i,so,ten in c.execute('SELECT MA_TUYEN,SO_HIEU_TUYEN,TEN_TUYEN FROM TUYEN_DUONG')}
            self.huong={i:(r,d) for i,r,d in c.execute('SELECT MA_HUONG,MA_TUYEN,CHIEU_DI FROM HUONG_TUYEN')}
            self.diem_huong=defaultdict(list); self.vi_tri=defaultdict(list)
            for h,k,s in c.execute('SELECT MA_HUONG,THU_TU,MA_DIEM_DUNG FROM DIEM_DUNG_THEO_HUONG ORDER BY MA_HUONG,THU_TU'):
                self.vi_tri[s].append((h,len(self.diem_huong[h]))); self.diem_huong[h].append(s)
            self.di_bo=defaultdict(list)
            for a,b,d,t in c.execute('SELECT MA_DIEM_DAU,MA_DIEM_CUOI,KHOANG_CACH_MET,THOI_GIAN_GIAY FROM KET_NOI_DI_BO ORDER BY MA_DIEM_DAU,MA_DIEM_CUOI'):
                self.di_bo[a].append((b,d,t))
            self.gia=dict(c.execute("SELECT MA_TUYEN,SO_TIEN FROM BANG_GIA_VE WHERE LOAI_VE='VE_LUOT'"))
            self.khung=list(c.execute('SELECT MA_KHUNG_GIO,GIAY_BAT_DAU,GIAY_KET_THUC FROM KHUNG_GIO ORDER BY GIAY_BAT_DAU'))
            tg={(h,k,kg):t*60 for h,k,kg,t in c.execute('SELECT MA_HUONG,THU_TU_DAU,KHUNG_GIO,THOI_GIAN_PHUT FROM THOI_GIAN_CHANG')}
            self.thoi_gian=tg
            self.lich=list(c.execute('SELECT MA_HUONG,NGAY_HOAT_DONG,GIAY_BAT_DAU,GIAY_KET_THUC,GIAN_CACH_PHUT,TRANG_THAI FROM LICH_HOAT_DONG ORDER BY MA_HUONG,GIAY_BAT_DAU'))
            self.dich_vu={r[0]:r[1:] for r in c.execute('SELECT MA_DICH_VU,THU_2,THU_3,THU_4,THU_5,THU_6,THU_7,CHU_NHAT,NGAY_BAT_DAU,NGAY_KET_THUC FROM LICH_DICH_VU')}
            self.ngoai_le={(a,b):k for a,b,k in c.execute('SELECT MA_DICH_VU,NGAY,LOAI_NGOAI_LE FROM NGOAI_LE_LICH')}
            meta={i:(h,dv) for i,h,dv in c.execute('SELECT MA_CHUYEN,MA_HUONG,MA_DICH_VU FROM CHUYEN_XE')}
            self.chuyen_goc=defaultdict(list); buf=defaultdict(list)
            for i,k,a,b in c.execute('SELECT MA_CHUYEN,THU_TU,GIAY_DEN,GIAY_DI FROM GIO_DUNG_CHUYEN ORDER BY MA_CHUYEN,THU_TU'):
                buf[i].append((k,a,b))
            for i,(h,dv) in meta.items():
                rows=buf[i]; n=len(self.diem_huong[h])
                if len(rows)!=n or [r[0] for r in rows]!=list(range(1,n+1)): continue
                if any(x[2]>y[1] for x,y in zip(rows,rows[1:])): continue
                self.chuyen_goc[h].append((dv,Chuyen(str(i),tuple(r[1] for r in rows),tuple(r[2] for r in rows),'LICH_NGUON')))
            self.che_do=dict(c.execute('SELECT KHOA,GIA_TRI FROM THONG_TIN_BO_DU_LIEU'))
        self.thong_ke={'tuyen':len(self.tuyen),'huong':len(self.huong),'diem_dung':len(self.diem),'canh_di_xe':sum(len(v)-1 for v in self.diem_huong.values()),'canh_di_bo':sum(map(len,self.di_bo.values())),'canh_len_xe':sum(len(v)-1 for v in self.diem_huong.values()),'canh_xuong_xe':sum(len(v)-1 for v in self.diem_huong.values()),'chuyen_nguon':sum(map(len,self.chuyen_goc.values()))}
        self.thong_ke['dinh']=len(self.diem)+sum(map(len,self.diem_huong.values()))

    def khung_gio(self,t):
        for k,a,b in self.khung:
            if a<=t<b:return k
        return self.khung[0][0] if t<self.khung[0][1] else self.khung[-1][0]

    def hoat_dong(self,dv,ngay):
        ngay_s=ngay.isoformat()
        if (dv,ngay_s) in self.ngoai_le: return self.ngoai_le[dv,ngay_s]==1
        v=self.dich_vu[dv]
        return v[7]<=ngay_s<=v[8] and v[ngay.weekday()]

    @lru_cache(maxsize=4)
    def lich_ngay(self,ngay=NGAY_DEMO,che_do='lai'):
        result=defaultdict(list)
        for h,trs in self.chuyen_goc.items():
            for dv,tr in trs:
                if self.hoat_dong(dv,ngay): result[h].append(tr)
        if che_do=='lai':
            for h,dv,a,b,g,tt in self.lich:
                if tt not in ('UOC_LUONG','MO_PHONG') or not self.hoat_dong(dv,ngay): continue
                n=len(self.diem_huong[h])
                da_co={tr.di[0] for tr in result[h]}
                for dep in range(a,b+1,max(1,round(g*60))):
                    if dep in da_co: continue
                    arr=[dep]; t=dep
                    for i in range(1,n):
                        t+=max(1,round(self.thoi_gian[h,i,self.khung_gio(t)])); arr.append(t)
                    result[h].append(Chuyen(f'U{h}-{dep}',tuple(arr),tuple(arr),'UOC_LUONG' if tt=='UOC_LUONG' else 'MO_PHONG'))
                    da_co.add(dep)
        # Với mỗi vị trí lên xe, lập danh sách chuyến sắp theo giờ đi.
        return {h:LichHuong(trs,len(self.diem_huong[h])) for h,trs in result.items() if trs}

    def gan(self,p,ban_kinh,max_walk):
        res={}
        for s,(_,lat,lon) in self.diem.items():
            if abs(p[0]-lat)>ban_kinh/110000 or abs(p[1]-lon)>ban_kinh/100000: continue
            d=khoang_cach(p,(lat,lon))
            if d<=ban_kinh and d*HE_SO_DI_BO<=max_walk: res[s]=d*HE_SO_DI_BO
        return res

    @lru_cache(maxsize=32)
    def tim(self,*args,**kwargs):
        return self._tim(*args,**kwargs)

    def _tim(self,o,d,t0,ngay,so_lan_chuyen_tuyen=2,khoang_cach_toi_da=1600,chi_phi_toi_da=35000,thoi_gian_toi_da=180,ban_kinh=600,che_do='lai',theo_doi=None, *, truoc_pareto=False, gioi_han_nhan=GIOI_HAN_NHAN):
        """Sinh tập ứng viên Pareto xấp xỉ: một vòng = một lượt lên xe.
        Mỗi lần chuyển dùng tối đa một liên kết đi bộ đã có trong CSDL.
        """
        bat_dau=time.perf_counter()
        tk={'nhan_cat_gioi_han':0,'so_vong':0,'so_ung_vien':0,'so_diem_gan_di':0,'so_diem_gan_den':0}
        def bao(id,tt,du_lieu):
            if theo_doi: theo_doi(id,tt,du_lieu)
        if o==d:
            for nut in (('tram','tim') if truoc_pareto else ('tram','tim','pareto')):
                bao(nut,'skipped',{'ly_do':'Điểm đi và điểm đến trùng nhau.'})
            return [],tk,'Điểm đi và điểm đến trùng nhau; không cần đi xe buýt.'
        bao('tram','running',{'ban_kinh_met':ban_kinh,'di_bo_toi_da_met':khoang_cach_toi_da})
        dau=self.gan(o,ban_kinh,khoang_cach_toi_da); cuoi=self.gan(d,ban_kinh,khoang_cach_toi_da)
        tk.update(so_diem_gan_di=len(dau),so_diem_gan_den=len(cuoi))
        def mau_tram(ds):
            return [{'ma':s,'ten':self.diem[s][0],'khoang_cach_met':round(k,2)} for s,k in sorted(ds.items(),key=lambda x:x[1])[:10]]
        if theo_doi: bao('tram','done',{'so_tram_gan_di':len(dau),'so_tram_gan_den':len(cuoi),'10_tram_gan_di_nhat':mau_tram(dau),'10_tram_gan_den_nhat':mau_tram(cuoi),'phuong_phap':'Haversine × 1,3; bán kính kiểm tra theo khoảng cách đường thẳng'})
        if not dau or not cuoi:
            bao('tim','skipped',{'ly_do':'Không có trạm phù hợp ở một đầu hành trình.'})
            if not truoc_pareto: bao('pareto','skipped',{'ly_do':'Không có ứng viên.'})
            return [],tk,'Không có điểm dừng phù hợp trong bán kính tìm kiếm.'
        bao('tim','running',{'so_vong_toi_da':so_lan_chuyen_tuyen+1,'gioi_han_nhan':gioi_han_nhan,'phuong_phap':'Định tuyến đa tiêu chí theo vòng; một vòng là một lượt lên xe.'})
        lich=self.lich_ngay(ngay,che_do)
        han=t0+thoi_gian_toi_da*60
        dang_cho={s:[Nhan(t0+k/VAN_TOC_DI_BO,k,0,None,('di_bo',None,s,t0,t0+k/VAN_TOC_DI_BO,k))] for s,k in dau.items()}
        ket_qua=[]
        so_loai_rang_buoc=0

        def ket_thuc(n, s, vong):
            nonlocal so_loai_rang_buoc
            k=cuoi[s]
            t=n.thoi_diem+k/VAN_TOC_DI_BO
            if n.di_bo+k<=khoang_cach_toi_da+1e-8 and t<=han:
                nn=Nhan(t,n.di_bo+k,n.tien,n,('di_bo',s,None,n.thoi_diem,t,k),n.huong_cu)
                ket_qua.append((nn,vong))
            else:
                so_loai_rang_buoc+=1
        cac_vong=[]
        for vong in range(1,so_lan_chuyen_tuyen+2):
            truoc_vong=time.perf_counter(); so_ung_vien_truoc=len(ket_qua); so_nhan_dau=sum(map(len,dang_cho.values())); so_tram_dau=len(dang_cho)
            tk['so_vong']=vong
            den=defaultdict(list)
            # Cạnh lên xe và các cạnh đi xe theo đúng thứ tự trong hướng.
            for s,nhans in dang_cho.items():
                for h,k in self.vi_tri[s]:
                    r=self.huong[h][0]; gia=self.gia.get(r)
                    if gia is None or h not in lich or k>=len(self.diem_huong[h])-1: continue
                    ds_diem=self.diem_huong[h]
                    lh=lich[h]
                    for n in nhans:
                        if n.tien+gia>chi_phi_toi_da: continue
                        san_sang=n.thoi_diem+(DEM_CHUYEN_TUYEN if vong>1 else 0)
                        for j,tr in lh.tot_nhat(k,san_sang):
                            a=tr.den[j]
                            if a>han: continue
                            stop=ds_diem[j]; ds=den[stop]
                            direct = truoc_pareto and vong==1 and stop in cuoi
                            dominated = any(x.thoi_diem<=a and x.di_bo<=n.di_bo+1e-8 and x.tien<=n.tien+gia for x in ds)
                            if dominated and not direct:
                                continue
                            step=('xe_buyt',h,k,j,tr.ma,tr.nguon,n.thoi_diem,san_sang,tr.di[k],a,gia)
                            nhan=Nhan(a,n.di_bo,n.tien+gia,n,step,h)
                            if direct:
                                # Giữ tuyến thẳng khả thi ngay cả khi nhãn của nó thua tại trạm cuối.
                                ket_thuc(nhan,stop,vong)
                            if not dominated:
                                them_nhan(ds,nhan,t0,tk,gioi_han_nhan)
            if not den:
                vv={'vong':vong,'so_tram_dau':so_tram_dau,'so_nhan_dau':so_nhan_dau,'so_tram_den':0,'so_nhan_den':0,'ung_vien_moi':0,'thoi_gian_ms':round((time.perf_counter()-truoc_vong)*1000)}
                cac_vong.append(vv); bao('tim','progress',vv)
                break
            if not (truoc_pareto and vong==1):
                for s in cuoi:
                    for n in den.get(s,[]):
                        ket_thuc(n,s,vong)
            vv={'vong':vong,'so_tram_dau':so_tram_dau,'so_nhan_dau':so_nhan_dau,'so_tram_den':len(den),'so_nhan_den':sum(map(len,den.values())),'ung_vien_moi':len(ket_qua)-so_ung_vien_truoc,'thoi_gian_ms':round((time.perf_counter()-truoc_vong)*1000)}
            cac_vong.append(vv); bao('tim','progress',vv)
            if vong==so_lan_chuyen_tuyen+1:break
            # Cạnh xuống xe và chuyển sang điểm dừng khác. Không nối chuỗi đi bộ.
            dang_cho={s:ns.copy() for s,ns in den.items()}
            for s,ns in den.items():
                for b,dist,dt in self.di_bo[s]:
                    for n in ns:
                        if n.di_bo+dist>khoang_cach_toi_da or n.thoi_diem+dt+DEM_CHUYEN_TUYEN>han: continue
                        ds=dang_cho.setdefault(b,[]); t=n.thoi_diem+dt; w=n.di_bo+dist
                        if any(x.thoi_diem<=t+1e-8 and x.di_bo<=w+1e-8 and x.tien<=n.tien for x in ds): continue
                        them_nhan(ds,Nhan(t,w,n.tien,n,('di_bo',s,b,n.thoi_diem,t,dist),n.huong_cu),t0,tk,gioi_han_nhan)
        tk['so_ung_vien']=len(ket_qua)
        bao('tim','done',{'cac_vong':cac_vong,'so_ung_vien':len(ket_qua),'nhan_cat_gioi_han':tk['nhan_cat_gioi_han'],'ghi_chu':'Ràng buộc thời gian, giá, đi bộ và số lượt được áp dụng ngay trong quá trình sinh ứng viên.'})
        if truoc_pareto:
            tk['thoi_gian_tim_ms']=round((time.perf_counter()-bat_dau)*1000,2)
            tk['so_loai_rang_buoc']=so_loai_rang_buoc
            msg='' if ket_qua else 'Không tìm thấy hành trình xe buýt thỏa giới hạn trong mô hình lịch đã chọn.'
            return [self.xuat(n,v,o,d,t0) for n,v in ket_qua],tk,msg
        bao('pareto','running',{'so_ung_vien':len(ket_qua),'tieu_chi':['T','N','D','C']})
        # Lọc Pareto 4 tiêu chí, giữ một hành trình nếu trùng hẳn vector tiêu chí.
        front=[]
        def vector(item): n,v=item;return (n.thoi_diem-t0,v-1,n.di_bo,n.tien)
        for item in sorted(ket_qua,key=vector):
            a=vector(item)
            if any(all(x<=y+1e-8 for x,y in zip(vector(p),a)) for p in front):continue
            front=[p for p in front if not all(x<=y+1e-8 for x,y in zip(a,vector(p)))]
            front.append(item)
        tk['so_pareto']=len(front);tk['thoi_gian_tim_ms']=round((time.perf_counter()-bat_dau)*1000)
        if theo_doi:
            bao('pareto','done',{'ma_tran_ung_vien':[dict(zip('TNDC',(a/60,b,c,d))) for a,b,c,d in map(vector,ket_qua)],'so_ung_vien':len(ket_qua),'so_pareto':len(front),'so_loai_hoac_trung':len(ket_qua)-len(front),'ma_tran_quyet_dinh':[dict(zip('TNDC',(a/60,b,c,d))) for n,v in front for a,b,c,d in [vector((n,v))]],'ghi_chu':'Pareto trên tập ứng viên đã sinh; không cam kết tối ưu toàn cục.'})
        if not front:return [],tk,'Không tìm thấy hành trình xe buýt thỏa giới hạn trong mô hình lịch đã chọn.'
        return [self.xuat(n,v,o,d,t0) for n,v in front],tk,''

    def xuat(self,n,v,o,d,t0):
        ds=[]; cur=n
        while cur:
            if cur.chang:ds.append(cur.chang)
            cur=cur.truoc
        ds.reverse(); chang=[]; tong={'di_bo':0.,'cho_xe':0.,'di_xe':0.,'chuyen_tuyen':0.}
        def toa(s,p):return [self.diem[s][2],self.diem[s][1]] if s is not None else [p[1],p[0]]
        def ten(s,default):return self.diem[s][0] if s is not None else default
        for x in ds:
            if x[0]=='di_bo':
                _,a,b,t,u,k=x;tong['di_bo']+=u-t
                chang.append({'loai':'di_bo','ten_dau':ten(a,'Điểm đi'),'ten_cuoi':ten(b,'Điểm đến'),'ma_dau':a,'ma_cuoi':b,'bat_dau':gio(t),'ket_thuc':gio(u),'giay':u-t,'khoang_cach':k,'toa_do':[toa(a,o),toa(b,d)],'nguon':'UOC_LUONG'})
            else:
                _,h,k,j,ma,nguon,t,san_sang,dep,arr,gia=x
                r=self.huong[h][0]; st=self.diem_huong[h][k:j+1]; a,b=st[0],st[-1]
                tong['chuyen_tuyen']+=san_sang-t;tong['cho_xe']+=dep-san_sang;tong['di_xe']+=arr-dep
                chang.append({'loai':'xe_buyt','ma_tuyen':r,'so_hieu':self.tuyen[r][0],'ten_tuyen':self.tuyen[r][1],'ma_huong':h,'chieu':self.huong[h][1],'ma_chuyen':ma,'nguon':nguon,'ma_dau':a,'ma_cuoi':b,'ten_dau':ten(a,''),'ten_cuoi':ten(b,''),'bat_dau':gio(dep),'ket_thuc':gio(arr),'gio_den_tram':gio(t),'giay_cho':dep-san_sang,'giay_dem':san_sang-t,'giay':arr-dep,'gia':gia,'thu_tu_dau':k+1,'thu_tu_cuoi':j+1,'so_chang':j-k,'diem_dung':[{'ma':s,'ten':self.diem[s][0],'toa_do':toa(s,o)} for s in st],'toa_do':[toa(s,o) for s in st]})
        return {'T':(n.thoi_diem-t0)/60,'N':v-1,'D':n.di_bo,'C':n.tien,'gio_den':gio(n.thoi_diem),'thanh_phan_phut':{k:t/60 for k,t in tong.items()},'tuyen':[x['so_hieu'] for x in chang if x['loai']=='xe_buyt'],'chang':chang,'co_lich_uoc_luong':any(x['loai']=='xe_buyt' and x['nguon']!='LICH_NGUON' for x in chang)}


class LichHuong:
    """Xử lý cả khả năng chuyến sau đến trước; chọn chuyến đến sớm nhất tới từng trạm."""
    def __init__(self,trs,n):
        self.n=n; self.trs=tuple(trs); self.ds=[]
        for k in range(n-1):
            a=sorted(trs,key=lambda x:x.di[k]); deps=tuple(t.di[k] for t in a)
            fifo=all(all(x.den[j]<=y.den[j] for j in range(k+1,n)) for x,y in zip(a,a[1:]))
            if fifo: self.ds.append((deps,a,None)); continue
            # Bảng suffix-min theo điểm xuống xe: không giả định FIFO trên các chuyến lai.
            best=[]
            for j in range(k+1,n):
                inds=[0]*len(a); idx=len(a)-1
                for i in range(len(a)-1,-1,-1):
                    if a[i].den[j]<=a[idx].den[j]:idx=i
                    inds[i]=idx
                best.append(inds)
            self.ds.append((deps,a,best))
    def tot_nhat(self,k,t):
        deps,a,best=self.ds[k]; idx=bisect_left(deps,t-1e-8)
        if idx==len(a):return
        for j in range(k+1,self.n): yield j,a[idx if best is None else best[j-k-1][idx]]


def topsis(ds, w):
    if len(w)!=4 or any(not math.isfinite(x) or x<0 for x in w) or max(w)<=0:raise ValueError('Cần 4 trọng số không âm, tổng lớn hơn 0.')
    scale=max(w)
    w=[x/scale for x in w]
    total=math.fsum(w)
    w=[x/total for x in w]; keys=['T','N','D','C']
    if not ds:return [],{'trong_so':w,'chuan':[],'ly_tuong_tot':[],'ly_tuong_xau':[]}
    if any(not math.isfinite(p[k]) or p[k]<0 for p in ds for k in keys):
        raise ValueError('Tiêu chí phải hữu hạn và không âm.')
    chuan=[math.hypot(*(p[k] for p in ds)) for k in keys]
    ma_tran=[[w[j]*(p[k]/chuan[j]) if chuan[j] else 0. for j,k in enumerate(keys)] for p in ds]
    tot=[min(v[j] for v in ma_tran) for j in range(4)];xau=[max(v[j] for v in ma_tran) for j in range(4)]
    out=[]
    for p,v in zip(ds,ma_tran):
        a=math.dist(v,tot);b=math.dist(v,xau);q=b/(a+b) if a+b else .5
        out.append(dict(p,q=q,S_tot=a,S_xau=b,ma_tran_co_trong_so=v))
    out.sort(key=lambda p:(-p['q'],p['T'],p['N'],p['D'],p['C']))
    for i,p in enumerate(out):p['hang']=i+1
    return out,{'trong_so':w,'chuan':chuan,'ly_tuong_tot':tot,'ly_tuong_xau':xau}
