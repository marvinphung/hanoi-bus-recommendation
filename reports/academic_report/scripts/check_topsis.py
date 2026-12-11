from pathlib import Path
import json,math
p=Path(__file__).resolve().parents[1]/'evidence'
out={}
for name in ('balanced','pareto','time','walk','custom3','before'):
 raw=json.loads((p/(name+'.json')).read_text())
 d=raw['trace'][-1]['du_lieu']
 a=d['phuong_an']
 x=[[j[k] for k in 'TNDC'] for j in a]
 w=raw['request']['trong_so']
 norms=list(map(lambda v:math.hypot(*v),zip(*x)))
 r=[[v/n if n else 0 for v,n in zip(row,norms)] for row in x]
 v=[[t*b/sum(w) for t,b in zip(row,w)] for row in r]
 best=list(map(min,zip(*v)))
 worst=list(map(max,zip(*v)))
 dist=[[math.dist(row,best),math.dist(row,worst)] for row in v]
 q=[b/(a1+b) for a1,b in dist]
 err=max(abs(q[i]-j['q']) for i,j in enumerate(a))
 assert err<1e-12 and all(q[i]>=q[i+1]-1e-12 and a[i]['hang']==i+1 for i in range(len(q)-1))
 out[name]=dict(M=x,R=r,V=v,best=best,worst=worst,dist=dist,q=q,max_error=err)
 print(name,len(a),raw['elapsed_ms'],err,[(j['tuyen'],j['hang'],j['T'],j['N'],j['D'],j['C'],j['q']) for j in a[:2]])
 if name=='balanced':
  ids={j['id_hanh_trinh'] for j in a}
  front={j['id_hanh_trinh'] for j,row in zip(a,x) if not any(all(t<=u+1e-8 for t,u in zip(test,row)) and any(t<u-1e-8 for t,u in zip(test,row)) for test in x)}
 if name=='pareto':
  assert front=={j['id_hanh_trinh'] for j in a}
  for j in a:
   print(j['tuyen'],j['T'],j['N'],j['D'],j['C'],j['q'])
  assert abs(sum(a[1]['thanh_phan_phut'].values())-a[1]['T'])<1e-8
 if name in ('time','walk','custom3','before'):
  assert ids=={j['id_hanh_trinh'] for j in a}
(p/'topsis_independent.json').write_text(json.dumps(out,indent=1))
