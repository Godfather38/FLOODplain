"""Development comparison on 2021-24 only, each season predicted by a fit that left it out. Never touches 2025-26."""
import sys;sys.dont_write_bytecode=True;B='/mnt/project-files/floodplain/noaa-benchmark/';sys.path[:0]=[B,'/home/claude/work/shim']
import numpy as np,score
from sklearn.metrics import average_precision_score as AP
t,pt=score.load();m=np.load('/home/claude/work/margins.npz');hx,px=m['hx'],m['pt'];H,P=t['eligible'].shape
def g(v): a=np.full((H,P),-np.inf,'f4');a[hx,px]=v;return a
sg=lambda a:1/(1+np.exp(-a));lg=lambda p:np.log(np.clip(p,1e-12,1))
live=np.load(B+'predictions/live model (47 weights).npz')['p'];L=lg(np.nan_to_num(live))
S={'live':L,'D_bal':g(m['D_bal']),'D_log':g(m['D_log']),'UxC':g(lg(sg(m['U_log']))+lg(sg(m['C'])))}
S['trees']=(S['D_log']+S['UxC'])/2;S['trees+live']=(S['trees']+L)/2;S['all4']=(S['D_log']+S['D_bal']+S['UxC']+L)/4
if __name__=='__main__':
    M=score.Area(t,np.flatnonzero(pt['metro']));C=score.Area(t,np.arange(P));BU=(2151,4302,8604)
    for n,s in S.items():
        o=[]
        for A in(M,C):
            x=np.exp(np.maximum(s[:,A.points],-60)) # fair() ignores non-positive values
            ok=A.ok&A.build[:,None];o.append((AP(A.y[ok],x[ok])*100,*[A.fair(x,A.build,b)[0].sum() for b in BU]))
            if A is M: o.append([round(AP(A.y[ok&(A.year==q)[:,None]],x[ok&(A.year==q)[:,None]])*100,2) for q in(2021,2022,2023,2024)])
        print(f'{n:11s} metro AP {o[0][0]:.2f} caught',[round(float(v)) for v in o[0][1:]],'of',len([1 for e in M.events if M.build[e[2]]]),'by yr',o[1],f'| county AP {o[2][0]:.2f}',[round(float(v)) for v in o[2][1:]])
