"""Fit on 2021-24 with each season held out in turn, then refit on all four and predict 2025-26 (saved, not scored here)."""
import time;from design import *
import xgboost as xgb
T0=time.time();DEV=yr<2025;SEEDS=5
# tree settings from Pillosu et al. 2026 (flash flood reports, XGBoost): depth 4, 343 rounds, rate .029, row/column sampling .98
PUB=dict(max_depth=4,eta=.029,subsample=.98,colsample_bytree=.98,tree_method='hist',nthread=4,objective='binary:logistic',max_bin=128)
def fit(rows,lab,seed,bal,mcw):
    r=np.random.default_rng(seed);pos=rows[lab[rows]];neg=rows[~lab[rows]];neg=r.choice(neg,len(neg)//10,replace=False)
    i=np.r_[pos,neg];w=np.r_[np.ones(len(pos)),np.full(len(neg),10.)]
    if bal: w[len(pos):]*=len(pos)/(10*len(neg))
    base=(len(pos)/(len(pos)+10*len(neg))) if not bal else .5
    return xgb.train(dict(PUB,seed=seed,min_child_weight=mcw,base_score=float(base)),xgb.DMatrix(X[i],lab[i],weight=w,feature_names=names,nthread=4),343)
def ens(rows,lab,te,bal,mcw):
    out=0;dt=xgb.DMatrix(X[te],feature_names=names,nthread=4);ms=[]
    for s in range(SEEDS):
        b=fit(rows,lab,s,bal,mcw);out=out+b.predict(dt,output_margin=True)/SEEDS;ms.append(b)
    return out,ms
res={k:np.full(len(y),np.nan,'f4') for k in('D_bal','D_log','U_log','C')}
final={}
for V in(2021,2022,2023,2024,None):
    set_prior(V);tr=np.flatnonzero(DEV&(yr!=V)) if V else np.flatnonzero(DEV);te=np.flatnonzero(yr==V) if V else np.flatnonzero(~DEV)
    res['D_bal'][te],m1=ens(tr,y,te,True,1e0);res['D_log'][te],m2=ens(tr,y,te,False,2);res['U_log'][te],m3=ens(tr,yu,te,False,2)
    # closed rather than caution, given a report
    i=tr[yu[tr]];c=[xgb.train(dict(PUB,seed=s,min_child_weight=5,eta=.03,subsample=.8,colsample_bytree=.5),xgb.DMatrix(X[i],y[i],feature_names=names),150) for s in range(SEEDS)]
    dt=xgb.DMatrix(X[te],feature_names=names);res['C'][te]=np.mean([b.predict(dt,output_margin=True) for b in c],0)
    if V is None: final=dict(D_bal=m1,D_log=m2,U_log=m3,C=c)
    print(V,len(tr),int(y[tr].sum()),int(yu[tr].sum()),f'{time.time()-T0:.0f}s',flush=True)
np.savez('/home/claude/work/margins.npz',hx=hx,pt=pt,**res)
pickle.dump({k:[b.save_raw('json') for b in v] for k,v in final.items()},open('/home/claude/work/final_models.pkl','wb'));json.dump(names,open('/home/claude/work/names.json','w'))
imp={}
for b in final['D_log']:
    for k,v in b.get_score(importance_type='total_gain').items(): imp[k]=imp.get(k,0)+v
print(sorted(((round(v),k) for k,v in imp.items()),reverse=True)[:30])
