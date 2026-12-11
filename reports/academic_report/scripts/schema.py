"""Run from reports/academic_report with Python 3, ReportLab, Noto Sans and pdftocairo."""
from pathlib import Path
import json, sqlite3,hashlib,collections,os
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
db=Path(os.getenv('HANOIBUS_DB','../../database/xe_buyt_ha_noi.sqlite3'))
Path('evidence').mkdir(exist_ok=True)
Path('figures/diagrams').mkdir(exist_ok=True,parents=True)
con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
con.row_factory=sqlite3.Row
def rows(s): return list(map(dict,con.execute(s)))
def val(s):return con.execute(s).fetchone()[0]
ddl=rows("select name,sql from sqlite_master where type='table' and name not like 'sqlite_%' order by rowid")
L=[a['name'] for a in ddl]
assert len(L)==21 and L[6]=='THOI_GIAN_CHANG'
info={'sha256':hashlib.sha256(db.read_bytes()).hexdigest(),'bytes':db.stat().st_size,'integrity':val('pragma integrity_check'),'foreign_key_check':rows('pragma foreign_key_check'),'segments':val('select count(*) from (select distinct MA_HUONG,THU_TU_DAU,THU_TU_CUOI from THOI_GIAN_CHANG)'),'scope':rows('select TRANG_THAI,count(*) as n,max(SO_LAN_DOI_IO_TOI_DA) as transitions from PHAM_VI_TUYEN group by 1'),'tables':ddl}
assert info['integrity']=='ok' and not info['foreign_key_check']
edges=[]
for i,t in enumerate(ddl):
 n=L[i]; cols=t['columns']=rows(f'pragma table_xinfo({n})')
 t['count']=val(f'select count(*) from {n}')
 pk=t['pk']=[c['name'] for c in sorted(cols,key=lambda c:c['pk']) if c['pk']]
 uq=t['uq']=[]
 for x in (t.setdefault('indexes',rows(f'pragma index_list({n})'))):
  x['fields']=rows('pragma index_info("'+x['name']+'")')
  if x['unique'] and x['origin']!='pk' and not x['partial']:uq.append([z['name'] for z in x['fields']])
 f=t['fk']={}
 for x in rows(f'pragma foreign_key_list({n})'):
  g=f.setdefault(x['id'],dict(table=x['table'],src=[],dst=[]));g['src'].append(x['from']);g['dst'].append(x['to'])
 for k,g in f.items():
  g['optional']=any(not c['notnull'] and not(c['type']=='INTEGER' and [c['name']]==pk) for c in cols if c['name'] in g['src'])
  g['unique']=any(set(key)<=set(g['src']) for key in [pk]+uq)
  edges.append((i,L.index(g['table']),k))
info['relationships']=len(edges)
Path('evidence/schema.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
print({k:v for k,v in info.items() if k!='tables'})
fn=['Nguồn và giả định thu thập','Tuyến trong từng không gian mã','Vị trí và tên trạm','Chiều chạy và mẫu dừng','Vị trí trạm trên từng hướng','Khoảng phục vụ theo ngày và khung giờ','Thời lượng giữa hai vị trí liên tiếp','Giá theo tuyến và loại vé','Liên kết đi bộ có hướng','Thuộc tính mô tả bộ dữ liệu','Phân khoảng thời gian trong ngày','Quy tắc phục vụ hằng tuần','Ngày bổ sung hoặc hủy dịch vụ','Chuyến khởi hành trên một hướng','Giờ đến và rời trạm theo chuyến','Đối chiếu tọa độ và tên gốc','Hiệu lực và căn cứ tính giá','Chính sách giá toàn mạng','Bằng chứng giữ hoặc loại tuyến','Đối chiếu mã mới với mã nguồn','Xuất xứ theo trường và trạng thái']
def tex(s):return s.replace('_',r'\_')
def num(n):return f'{n:,}'.replace(',','.')
import math,subprocess
for key,font in [('N','Regular'),('B','Bold')]:
 pdfmetrics.registerFont(TTFont(key,os.environ.get('NOTO','/usr/share/fonts/truetype/noto/')+'NotoSans-'+font+'.ttf'))
core=set(range(9))|set(range(10,15))
blue='#166492';green='#176D60'
def text(x,y,msg,bold=False,size=18,col='#142B3C',w=286):
 f='B' if bold else 'N';size=min(size,size*w/pdfmetrics.stringWidth(msg,f,size));C.setFillColor(HexColor(col));C.setFont(f,size);C.drawString(x,y,msg)
def box(x,y,w,h,col):
 C.setFillColor(HexColor(col));C.rect(x,y,w,h,fill=1,stroke=0)
def line(points,col='#203849',arrow=True):
 C.setLineWidth(2.5);C.setStrokeColor(HexColor(col));C.setFillColor(HexColor(col))
 for p,q in zip(points,points[1:]):C.line(*p,*q)
 if arrow:
  x,y=q;ang=math.atan2(y-p[1],x-p[0]);C.saveState();C.translate(x,y);C.rotate(math.degrees(ang))
  path=C.beginPath();path.moveTo(0,0);path.lineTo(-12,5);path.lineTo(-12,-5);path.close();C.drawPath(path,fill=1);C.restoreState()
def card(i,wide):
 global C
 t=ddl[i];w=438 if wide else 214;ys=12.8;fs=10 if wide else 8.6
 h=ys*len(t['columns'])+53
 fnm='figures/schema/'+L[i]+'.pdf';C=canvas.Canvas(fnm,pagesize=(w,h));C.setTitle(L[i])
 tint='#D4E8F7' if i in core else '#D5EFE8'
 box(0,h-19,w,19,tint);text(5,h-13,L[i],True,10,blue if i in core else green,w-10)
 box(0,h-34,w,15,'#EDF1F5')
 col=[0,70,303,w] if wide else [0,46,153,w]
 for j,txt in enumerate(['Kiểu','Thuộc tính','Khóa']):text(col[j]+4,h-30,txt,True,fs,w=col[j+1]-col[j]-7)
 for m,c in enumerate(t['columns']):
  n=c['name'];keys=['PK'] if c['pk'] else []
  keys += ['FK'+str(k+1) for k,g in t['fk'].items() if n in g['src']]+['UQ'+str(k+1) for k,g in enumerate(t['uq']) if n in g]
  y=h-34-(m+1)*ys
  if m%2: box(0,y,w,ys,'#F3F7FA')
  for j,msg in enumerate([c['type'],n,', '.join(keys)]):
   if msg:text(col[j]+4,y+4,msg,False,fs,w=col[j+1]-col[j]-7)
 C.setStrokeColor(HexColor('#7992A4'));C.setLineWidth(.55)
 C.rect(.35,19,w-.7,h-19.35,fill=0)
 for x in col[1:3]:C.line(x,19,x,h-19)
 C.line(0,h-34,w,h-34)
 text(1,6,fn[i]+' ('+num(t['count'])+' dòng).',False,9.2,w=w-2)
 C.save()
 return r'\includegraphics[width='+('1' if wide else '.472')+r'\linewidth]{'+fnm+'}'
def row(*ids):
 return r'\par\smallskip\noindent '+r'\hfill '.join(r'\raisebox{-\height}{'+card(i,len(ids)==1)+'}' for i in ids)+'\n'
Path('figures/schema').mkdir(exist_ok=True,parents=True)
s=r'''\chapter{Thiết kế cơ sở dữ liệu}
\section{Tuyến, trạm và hướng chạy}
SQLite lưu 21 bảng trong tệp '''+f"{info['bytes']/2**20:.2f}".replace('.',',')+r''' MiB. Trong đó, 14 bảng nghiệp vụ và dữ liệu nền có tiêu đề xanh lam, 7 bảng bổ trợ có tiêu đề xanh lục. PK là khóa chính, FK là khóa ngoại, UQ là ràng buộc duy nhất. Các cột cùng mã khóa trong một khung tạo thành một tổ hợp. Chẳng hạn, số hiệu tuyến chỉ duy nhất trong từng không gian mã.
'''+row(0,1)+row(2,3)+row(4,7)+r'''
\nopagebreak[0]\noindent\begin{minipage}{\linewidth}Mạng có 102 tuyến, 204 hướng và 6.864 điểm dừng. Cặp (MA\_HUONG, THU\_TU) xác định một lần xuất hiện của trạm trên hướng. Mỗi cặp tuyến và loại vé có một mức giá không âm.\end{minipage}
\section{Lịch và thời điểm qua trạm}
Lịch tuần xác định ngày hoạt động trong khoảng hiệu lực. Bảng ngoại lệ có thể thêm hoặc hủy dịch vụ theo ngày, hiện không có bản ghi. Giờ qua trạm tính bằng giây từ đầu ngày dịch vụ.
'''+row(10,12)+row(11,5)+row(13,14)+r'''
\noindent\begin{minipage}{\linewidth}Khóa ngoại của GIO\_DUNG\_CHUYEN chỉ trỏ đến CHUYEN\_XE. Để kiểm tra thứ tự, cần lấy MA\_HUONG của chuyến rồi đối chiếu từng THU\_TU với mẫu dừng trên hướng đó. Quan hệ suy ra này không phải khóa ngoại trực tiếp.\end{minipage}
\section{Chặng xe và liên kết đi bộ}
Có 6.660 chặng theo vị trí trên hướng và 33.300 dòng thời gian trong năm khung giờ. Cả hai khóa ghép của THOI\_GIAN\_CHANG đều trỏ tới (MA\_HUONG, THU\_TU) của DIEM\_DUNG\_THEO\_HUONG. FK1 dùng vị trí cuối, FK2 dùng vị trí đầu. Ràng buộc $\mathrm{THU\_TU\_CUOI}=\mathrm{THU\_TU\_DAU}+1$ buộc hai vị trí kề nhau.
'''+row(6)+row(8)+r'''
Thời lượng chặng xe phải dương. Liên kết đi bộ có hướng giữa hai mã trạm khác nhau được phép có khoảng cách và thời gian bằng 0 khi hai trạm trùng tọa độ.
\section{Bảy bảng bổ trợ}
Dữ liệu bổ trợ lưu căn cứ tính giá, vị trí gốc và nguồn hình thành từng trường. Tách dữ liệu này khỏi lịch chuyến giúp truy xuất nguồn mà vẫn giữ nguyên cấu trúc khi tra giờ.
'''+row(15)+row(16,17)+row(9,20)+r'''
Mỗi trạm và mỗi mức giá theo tuyến có tối đa một bản ghi chi tiết vì khóa tham chiếu cũng là khóa chính. Giá toàn mạng là dữ liệu tham khảo.
'''+row(18)+row(19,)+r'''
Trong 112 tuyến được khảo sát, bảng phạm vi giữ lại bằng chứng của cả 10 tuyến bị loại. Một hướng của tuyến 60A đổi trạng thái trong và ngoài Vành đai 3 chín lần theo thứ tự điểm dừng. Bảng ánh xạ giữ cặp tên bảng và mã mới, đồng thời phân biệt mã gốc theo không gian mã.

Kiểm tra toàn vẹn trên tệp SQLite trả về \texttt{ok}. \texttt{PRAGMA foreign\_key\_check} không trả về dòng vi phạm nào. Hai phép kiểm tra này xác nhận tính nhất quán của tệp và tham chiếu đã khai báo, nhưng không thay thế việc so sánh giờ dừng với mẫu dừng trên từng hướng.
'''
Path('c4.tex').write_text(s)
def diagram(kind,grid):
 global C
 fname='figures/diagrams/erd_'+kind
 W=340*len(grid[0])+10; H=222*len(grid)+128
 P={i:(173+340*x,H-92-222*y) for y,row in enumerate(grid) for x,i in enumerate(row) if i is not None}
 assert set(P)==(core if kind=='nghiep_vu' else set(range(21)))
 C=canvas.Canvas(fname+'.pdf',pagesize=(W,H));C.setTitle('Hà Nội | '+kind)
 drawn=[]
 for i,j,k in edges:
  if i not in P:continue
  assert j in P
  x,y=P[i];X,Y=P[j];g=ddl[i]['fk'][k]
  drawn.append((L[i],tuple(g['src']),L[j],tuple(g['dst'])))
  if j==0:continue # direct named reference at each FK instead of shared bus
  if (i,j)==(6,3):
   line([(x-90,y+78),(x-90,y+114),(x-168,y+114),(x-168,y+217)],arrow=False)
   line([(x-168,y+227),(x-168,Y),(X-149,Y)])
  elif (i,j)==(13,11):
   line([(x+60,y-78),(x+60,y-102),(X-40,y-102),(X-40,Y+78)])
  elif (i,j)==(5,3):
   line([(x-93,y+78),(x-93,y+98),(X+50,y+98),(X+50,Y-78)])
  elif X==x:
   d=1 if Y>y else -1
   off=(47 if 'CUOI' in g['src'][-1] else -47) if (i,j) in [(6,4),(8,2)] else 0
   line([(x+off,y+d*78),(X+off,Y-d*78)])
   if off:text(x+off+6,y+d*106-5,'Cuối' if off>0 else 'Đầu',True,15)
  else:
   assert y==Y,(i,j)
   d=1 if X>x else -1
   line([(x+d*149,y),(X-d*149,Y)])
 for i,(x,y) in P.items():
  t=ddl[i];C.setStrokeColor(HexColor('#4F6575'));C.setLineWidth(1.8);C.setFillColor(HexColor('#FFFFFF'))
  C.rect(x-149,y-78,298,156,fill=1)
  C.setFillColor(HexColor('#D4E8F7' if i in core else '#D5EFE8'));C.rect(x-149,y+45,298,33,fill=1)
  text(x-141,y+54,L[i]+('   [S]' if i==0 else ''),True,19,w=282)
  content=[('PK   '+', '.join(t['pk']),'#142B3C')]
  for k,g in t['fk'].items():
   note='  [0..1]' if g['optional'] else '  [UQ]' if g['unique'] else ''
   src=g['table']==L[0]
   content.append(('FK'+str(k+1)+'   '+', '.join(g['src'])+note+(' -> [S]' if src else ''),blue if src else '#142B3C'))
  step=min(25,118/len(content))
  for l,(msg,col) in enumerate(content):text(x-141,y+45-(l+1)*step+3,msg,False,step*.86,col,282)
 text(24,135,'PK: khóa chính. FK: khóa ngoại. UQ: duy nhất. Mũi tên nối bảng con đến bảng cha. Mỗi FK ghép là một quan hệ.',size=21,w=W-55)
 text(24,98,'Mỗi con có 1 cha, mỗi cha có 0..N con. [0..1] cho phép thiếu cha. [UQ] giới hạn mỗi cha có tối đa 1 con.',size=21,w=W-55)
 text(24,61,'[S] là đầu nối đến NGUON_DU_LIEU.MA_NGUON. Mỗi dòng FK xanh lam biểu diễn một tham chiếu riêng.',size=21,col=blue,w=W-55)
 text(24,24,'Tiêu đề xanh lam: nghiệp vụ và dữ liệu nền. Xanh lục: bổ trợ. Đầu và Cuối chỉ hai vai trò của hai khóa riêng.',size=21,w=W-55)
 C.save()
 subprocess.run(['pdftocairo','-svg',fname+'.pdf',fname+'.svg'],check=True)
 expected=[]
 for i in P:
  rel=collections.defaultdict(list)
  for e in rows('pragma foreign_key_list('+L[i]+')'):rel[e['id']].append(e)
  for fs in rel.values():
   fs.sort(key=lambda e:e['seq'])
   expected.append((L[i],tuple(e['from'] for e in fs),fs[0]['table'],tuple(e['to'] for e in fs)))
 assert sorted(drawn)==sorted(expected)
 return dict(node_count=len(P),nodes=[L[i] for i in P],relationship_count=len(drawn),relationships=drawn,fk_columns=sum(len(e[1]) for e in drawn),matches_metadata=True,source_connectors=sum(e[2]==L[0] for e in drawn))
validation=dict(nghiep_vu=diagram('nghiep_vu',[[0,1,7,None],[None,3,13,14],[2,4,5,11],[8,6,10,12]]),
 tong_the=diagram('tong_the',[[18,1,7,16,17],[15,3,13,14,0],[2,4,5,11,12],[8,6,10,20,19],[9]]))
Path('../final_revision').mkdir(exist_ok=True)
Path('../final_revision/ERD_VALIDATION.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))
print([(k,v['relationship_count']) for k,v in validation.items()])
