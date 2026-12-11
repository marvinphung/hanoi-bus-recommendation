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
L=['TUYEN_DUONG','HUONG_TUYEN','DIEM_DUNG','DIEM_DUNG_THEO_HUONG',
   'LICH_HOAT_DONG','THOI_GIAN_CHANG','BANG_GIA_VE','KET_NOI_DI_BO',
   'KHUNG_GIO','LICH_DICH_VU','CHUYEN_XE','GIO_DUNG_CHUYEN']
assert sorted(L)==sorted(t['name'] for t in ddl)
ddl.sort(key=lambda t:L.index(t['name']))
info={'sha256':hashlib.sha256(db.read_bytes()).hexdigest(),'bytes':db.stat().st_size,'integrity':val('pragma integrity_check'),'foreign_key_check':rows('pragma foreign_key_check'),'segments':val('select count(*) from (select distinct MA_HUONG,THU_TU_DAU,THU_TU_CUOI from THOI_GIAN_CHANG)'),'tables':ddl}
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
fn=['Tuyến và số hiệu','Chiều chạy của tuyến','Vị trí và tên trạm','Thứ tự trạm theo hướng',
    'Khung phục vụ và giãn cách','Thời lượng giữa hai trạm kề nhau','Giá vé theo tuyến',
    'Lối đi bộ giữa các trạm','Phân khoảng trong ngày','Ngày hiệu lực và thứ phục vụ',
    'Lượt xe trên một hướng','Giờ đến và rời từng trạm']
def num(n):return f'{n:,}'.replace(',','.')
import math,subprocess
for key,font in [('N','Regular'),('B','Bold')]:
 pdfmetrics.registerFont(TTFont(key,os.environ.get('NOTO','/usr/share/fonts/truetype/noto/')+'NotoSans-'+font+'.ttf'))
blue='#166492'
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
 t=ddl[i];w=438 if wide else 214;ys=13.5;fs=10.7 if wide else 9.1
 h=ys*len(t['columns'])+53
 fnm='figures/schema/'+L[i]+'.pdf';C=canvas.Canvas(fnm,pagesize=(w,h),invariant=1);C.setTitle(L[i])
 tint='#D4E8F7'
 box(0,h-19,w,19,tint);text(5,h-13,L[i],True,10,blue,w-10)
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
def count(i):return num(ddl[i]['count'])
s=r'''\chapter{Cơ sở dữ liệu}
\section{Tổng quan cơ sở dữ liệu}
Tệp SQLite lịch sử gồm '''+num(len(L))+r''' bảng. Mạng có '''+count(0)+r''' tuyến, '''+count(1)+r''' hướng và '''+count(2)+r''' điểm dừng. Một tuyến có thể phục vụ nhiều trạm và một trạm có thể đón nhiều tuyến. Cặp (MA\_HUONG, THU\_TU) phân biệt các lần xe qua cùng một trạm trên một hướng.

\section{Cấu trúc các bảng dữ liệu}
Trong mỗi khung, PK là khóa chính, FK là khóa ngoại và UQ là ràng buộc duy nhất. Các trường có cùng mã khóa trong một bảng tạo thành một tổ hợp. Ví dụ, số hiệu tuyến chỉ duy nhất trong từng không gian mã.
'''+row(0,1)+row(2,3)+r'''
\clearpage
\noindent\textbf{Lịch phục vụ.} Mỗi chuyến gắn với một hướng và một lịch tuần. Khi tra giờ tại trạm, hệ thống lấy mã chuyến và thứ tự dừng để xác định giờ đến, giờ đi theo giây kể từ đầu ngày dịch vụ. Lịch theo khung giờ cung cấp giãn cách để ước lượng các lượt bổ sung. Giá vé được tra theo tuyến và loại vé khi lên xe.
'''+row(8,9)+row(4,10)+row(11,6)+r'''
\clearpage
\noindent\textbf{Chặng xe và đi bộ.} Mạng có '''+num(info['segments'])+r''' chặng xe theo thứ tự dừng. Với '''+count(8)+r''' khung giờ, bảng thời gian có '''+count(5)+r''' dòng. Liên kết đi bộ có hướng, cho phép khoảng cách bằng 0 giữa hai mã trạm khác nhau nếu trùng tọa độ.
'''+row(5)+row(7)+r'''
\par\noindent\textbf{Đối chiếu giờ dừng.} Bảng GIO\_DUNG\_CHUYEN chỉ tham chiếu trực tiếp đến CHUYEN\_XE. Nhóm kiểm tra từng thứ tự dừng qua hướng của chuyến. Phép đối chiếu này giúp phát hiện giờ dừng thiếu hoặc sai vị trí mà khóa ngoại tới chuyến không thể kiểm tra.
\section{Sơ đồ thực thể liên kết}
Hình~\ref{fig:erdtong} mô tả '''+num(len(edges))+r''' quan hệ khóa ngoại. Hai khóa ghép của THOI\_GIAN\_CHANG đều tham chiếu cặp (MA\_HUONG, THU\_TU) của DIEM\_DUNG\_THEO\_HUONG. Vị trí cuối bằng vị trí đầu cộng một. Hai khóa của KET\_NOI\_DI\_BO lại tham chiếu hai mã trạm, với vai trò điểm đầu và điểm cuối riêng.
\begin{landscape}
\begin{figure}[p]\centering
\includegraphics[width=\linewidth,height=.90\textwidth,keepaspectratio]{figures/diagrams/erd_tong_the.pdf}
\caption{Sơ đồ thực thể liên kết của mạng xe buýt Hà Nội}\label{fig:erdtong}
\end{figure}
\end{landscape}
'''
Path('c5.tex').write_text(s)
# Place related keys on adjacent rows, reserving the aisles for multi-bend links.
grid=[[7,0,6,11],[2,1,10,9],[3,5,8,4]]
P={i:(155+375*col,862-332*r) for r,row_ in enumerate(grid) for col,i in enumerate(row_)}
assert set(P)==set(range(len(L)))
fname='figures/diagrams/erd_tong_the'
C=canvas.Canvas(fname+'.pdf',pagesize=(1435,970),invariant=1)
C.setTitle('Mạng xe buýt Hà Nội')
drawn=[]
for i,j,k in edges:
 x,y=P[i];X,Y=P[j];g=ddl[i]['fk'][k]
 assert not g['unique'] and not g['optional'], 'Adjust multiplicity labels to new constraints'
 if (i,j)==(11,10):
  path=[(x-70,y-92),(x-70,y-163),(X+62,y-163),(X+62,Y+92)]
 elif (i,j)==(3,1):
  path=[(x+82,y+92),(x+82,y+167),(X-65,y+167),(X-65,Y-92)]
 elif (i,j)==(4,1):
  path=[(x-53,y+92),(x-53,y+167),(X+65,y+167),(X+65,Y-92)]
 elif x==X:
  sign=1 if Y>y else -1
  off=(70 if 'CUOI' in g['src'][-1] else -70) if (i,j)==(7,2) else 0
  path=[(x+off,y+sign*92),(X+off,Y-sign*92)]
  if off:text(x+off+9,(y+Y)/2-6,'Cuối' if off>0 else 'Đầu',True,17)
 elif y==Y:
  sign=1 if X>x else -1
  off=(42 if 'CUOI' in g['src'][-1] else -42) if (i,j)==(5,3) else 0
  path=[(x+sign*149,y+off),(X-sign*149,Y+off)]
  if off:text((X+x)/2-18,y+off+8,'Cuối' if off>0 else 'Đầu',True,17)
 else:raise ValueError((L[i],L[j]))
 for (a,b),(c,d) in zip(path,path[1:]):
  assert a==c or b==d
  for tx,ty in P.values():
   assert max(a,c)<=tx-149 or min(a,c)>=tx+149 or max(b,d)<=ty-92 or min(b,d)>=ty+92
 line(path,blue)
 drawn.append((L[i],tuple(g['src']),L[j],tuple(g['dst'])))
for i,(x,y) in P.items():
 t=ddl[i];C.setStrokeColor(HexColor('#4F6575'));C.setLineWidth(1.8);C.setFillColor(HexColor('#FFFFFF'))
 C.rect(x-149,y-92,298,184,fill=1)
 C.setFillColor(HexColor('#D4E8F7'));C.rect(x-149,y+53,298,39,fill=1)
 text(x-141,y+65,L[i],True,20,w=282)
 content=['PK   '+', '.join(t['pk'])]
 for k,g in t['fk'].items():content.append('FK'+str(k+1)+'   '+', '.join(g['src']))
 step=min(29,135/len(content))
 for l,msg in enumerate(content):text(x-141,y+52-(l+1)*step+3,msg,False,20,w=282)
text(10,60,'PK: khóa chính. FK: khóa ngoại. Mỗi mũi tên đi từ bảng con đến bảng cha. Mỗi khóa ghép chỉ tạo một quan hệ.',size=21,w=1410)
text(10,19,'Bội số từng quan hệ: mỗi dòng con có đúng 1 dòng cha. Mỗi dòng cha có thể được 0 đến N dòng con tham chiếu.',size=21,w=1410,col=blue)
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
validation=dict(node_count=len(P),nodes=[L[i] for i in P],relationship_count=len(drawn),relationships=drawn,fk_columns=sum(len(e[1]) for e in drawn),matches_metadata=True,child_to_parent='1',parent_to_children='0..N',sha256=info['sha256'],no_edges_through_tables=True)
Path('../final_v3').mkdir(exist_ok=True)
Path('../final_v3/ERD_VALIDATION.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))
print(validation['relationship_count'])
