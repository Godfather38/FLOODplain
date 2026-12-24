"""Fit one-hour road exposure on non-city county points, freeze before city comparisons.
Run from repo root. Pass a directory containing closure-data NPZs, closures.json,
history.json, points and profiles, and an output path. Requires numpy and sklearn.
"""
from pathlib import Path
import json,sys,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits
root=Path(sys.argv[1])
def read(name):return json.loads((root/name).read_text())
pts=read('points')
prof=read('profiles')
base={x['id']:x for x in read('closures.json')}
changes={}
for x in read('history.json'):
 if x['time'] and x['created'] and x['event'] in ('Flooding','Ponding Area (Hazard)','Ponding Area Hazard'):
  changes.setdefault(x['parent'],[]).append((max(x['time'],x['created'])/1000,x['status'].lower().startswith(('closed','road closed'))))
train=[p for p in pts if not p['city'] and not p['area'].startswith('Ward ') and p['id'] in prof]
def rows(y):
 a=np.load(root/f'mrms-radar-{y}.npz')
 b=np.load(root/f'mrms-hourly-{y}.npz')
 assert np.array_equal(a['hours'],b['hours']) and np.array_equal(a['ids'],b['ids'])
 t=a['hours'];idx=[list(a['ids']).index(p['id']) for p in train]
 rain=a['rqpe1h_max3'][:,idx];crest=b['crest_usf_max3'][:,idx]
 prev=np.roll(rain,1,axis=0)
 ok=(t-np.roll(t,1)==3600)[:,None]&np.isfinite(rain+prev+crest)
 labels=np.zeros_like(ok)
 for j,p in enumerate(train):
  id=p['id'];events=sorted(changes.get(id,[]))
  ok[:,j]&=t>=base[id]['created']/1000
  if not events:continue
  tt,z=map(np.array,zip(*events));ix=np.searchsorted(tt,t,side='right')-1
  ok[:,j]&=~((ix>=0)&z[ix])
  start=tt[z]
  labels[:,j]=np.searchsorted(start,t+3600,side='right')>np.searchsorted(start,t,side='right')
 h,j=np.where(ok);r,prior,flow=rain[h,j],prev[h,j],crest[h,j]
 # Relative road features, in metres. Avoid interpreting absolute elevation as depth.
 topo=np.array([prof[p['id']][1:4] for p in train])
 dip,clear,sag=np.clip(topo[j],-3,3).T
 X=np.column_stack([np.log1p(r),np.log1p(prior),np.log1p(10*flow),dip,clear,sag])
 return X,labels[ok]
def combine(years):
 return [np.concatenate(q) for q in zip(*(rows(y) for y in years))]
X,y=combine(range(2021,2025));T,z=combine([2025,2026])
out={'points':len(train),'train':int(y.sum()),'validation':int(z.sum()),'hours':len(z)}
with threadpool_limits(limits=1):
 for label,n in [('weather',3),('height',6)]:
  model=LogisticRegression(C=.5,solver='lbfgs',tol=1e-9,max_iter=250).fit(X[:,:n],y)
  ranks=model.decision_function(T[:,:n])
  cuts=np.quantile(model.decision_function(X[y,:n]),[.1,.4,.75])
  out[label]=dict(weights=[model.intercept_[0],*model.coef_[0]],cuts=cuts.tolist(),
   ap=float(average_precision_score(z,ranks)),top10000=int(z[np.argsort(-ranks,kind='stable')[:10000]].sum()))
print(out)
Path(sys.argv[2]).write_text(json.dumps(out,indent=2))
