"""1-hour predictor: does live.py, reading NOAA's archive, give the numbers the model was trained and scored on? Needs the training workspace.
    python test_live.py WORK 2026-09-14T02 ..."""
import sys,os,csv,json,gzip
from datetime import datetime,timezone
import numpy as np
os.chdir(sys.argv[1]);sys.path.insert(0,sys.argv[1]);import design as d
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import live
d.set_prior(None);m=np.load('margins.npz');sg=live.sig;ref=(m['D_log']+live.logp(sg(m['U_log'].astype(float)))+live.logp(sg(m['C'].astype(float))))/2
W=[]
for w in csv.DictReader(open(d.B+'fetch/nws_warnings.csv')):
    if (w['year'],w['eventid'])!=('2021','61'): W.append(([tuple(map(float,q.split())) for q in w['polygon'].split(';')],d.ts(w['issue_utc']),d.ts(w['expire_utc'])))
ev=[[] for _ in range(526)]
for k,tm,s,c in d.ev: ev[s].append((k,c))
from dataset import usgs,gauge_inputs
G=live.Grids();fl={s:usgs(s) for s in live.GAUGES}
for a in sys.argv[2:]:
    T=int(datetime.fromisoformat(a+':00+00:00').timestamp());i=np.searchsorted(d.hours,T);assert d.hours[i]==T
    ga={s:tuple(float(v[0]) for v in gauge_inputs(np.array([float(T)]),*fl[s])) for s in fl}
    G.load([(k,T-3600*j) for j in range(live.STORE) for k in('rain','crest','hp')]+[('rain15',T-900*j) for j in range(4)])
    X=live.features(T,T+360,G,ev,ga,W,(live.Z['wet_day'],live.Z['wet_site']));r=np.flatnonzero(d.hx==i);A,B=d.X[r],X[d.pt[r]]
    off=[(n,round(float(np.nanmax(np.abs(A[:,j]-B[:,j]))),3),int((np.isnan(A[:,j])!=np.isnan(B[:,j])).sum())) for j,n in enumerate(d.names) if np.nanmax(np.abs(np.nan_to_num(A[:,j])-np.nan_to_num(B[:,j])))>.02*max(1,np.nanmax(np.abs(np.nan_to_num(A[:,j]))))]
    for n in('rain_72h',):
        j=d.names.index(n);q=np.nanargmax(np.abs(A[:,j]-B[:,j]));print('  ',n,'training',A[q,j],'live',B[q,j],'site',d.pt[r][q],'sites off',int((np.abs(A[:,j]-B[:,j])>.1).sum()))
    print('   any difference:',sorted(((int((np.abs(np.nan_to_num(A[:,j])-np.nan_to_num(B[:,j]))>1e-4*(1e-2+np.abs(np.nan_to_num(A[:,j])))).sum()),n) for j,n in enumerate(d.names)),reverse=True)[:12])
    mg=live.trees(B);e=np.abs(mg-ref[r]);same=np.abs(live.trees(A)-ref[r]).max()
    print(a,'points',len(r),'tree walk max diff %.1e'%same,'| live vs scored: median %.3f, 95th %.3f, max %.3f'%tuple(np.percentile(e,[50,95,100])),'rank corr %.4f'%np.corrcoef(np.argsort(np.argsort(mg)),np.argsort(np.argsort(ref[r])))[0,1]);print('   inputs off by >2%:',off)
