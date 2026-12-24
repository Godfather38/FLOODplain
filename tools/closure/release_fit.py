"""Fit development-only folds, choose cutoffs, and write a fixed model."""
import json
from time import perf_counter
from pathlib import Path
import numpy as np
from sklearn.metrics import average_precision_score
from evaluate import SEED,fit_predict,route_hours
from release_inputs import base,enrich,DATA,OUT
from storm_inputs import history_before_fold
import storm_1h as old


def volume_threshold(key,p,days):
    _,idx=np.unique(key,return_inverse=True)
    top=np.full(idx.max()+1,-np.inf)
    np.maximum.at(top,idx,p)
    return float(np.partition(top,-days)[-days])


def folds(t,z,stats,which):
    rng=np.random.default_rng(SEED)
    p=np.full(len(t['y']),np.nan)
    for yr in range(2021,2025):
        tr=np.flatnonzero((t['year']<2025)&(t['year']!=yr))
        te=np.flatnonzero(t['year']==yr)
        if which=='trees':
            p[te]=fit_predict('boosted trees, app inputs',t,tr,te,rng)
        else:
            zz=history_before_fold(t,z,yr)
            w,table=which.fit(t,zz,stats,tr,rng)
            del zz
            p[te]=which.predict(t,z,te,w,table)
        print('Fold',yr,flush=True)
    return p,rng


def route_cut(t,rows,p):
    routes=json.loads((DATA/'route-points.json').read_text())
    parts=route_hours(t,rows,p,routes,'prob')
    return float(np.median(np.concatenate([s[y] for _,_,_,s,y in parts])))


def prepare():
    from pickle import dump
    t,z,stats=base()
    for name,which in [('trees','trees'),('v1',old)]:
        p,_=folds(t,z,stats,which)
        np.save(name+'_dev.npy',p)
    zz=enrich(t,z)
    with open('dev_cache.pkl','wb') as f:dump((t,zz,stats),f,protocol=5)
    print('Ready')


def train():
    import release_model as model
    import pickle
    with open('dev_cache.pkl','rb') as f:t,z,stats=pickle.load(f)
    start=perf_counter()
    dev=np.flatnonzero(t['year']<2025)
    y=t['y'][dev]
    key=t['day'][dev]*len(t['ids'])+t['point'][dev]
    tree=np.load('trees_dev.npy')[dev]
    threshold=float(np.median(tree[y]))
    days=len(np.unique(key[tree>=threshold]))
    p,rng=folds(t,z,stats,model)
    curve=old.calibration(y,p[dev])
    scores=old.calibrate(p[dev],curve)
    cut=volume_threshold(key,scores,days)
    w,table=model.fit(t,z,stats,dev,rng)
    secs=perf_counter()-start
    v1=json.loads((OUT.parent/'storm_model.json').read_text())
    prior=old.calibrate(np.load('v1_dev.npy')[dev],v1['calibration'])
    release=dict(target='County flooding closure within 60 minutes',trained='2021–2024',weights=w.tolist(),
                 h=model.HYDRO,c=model.COUNTY,calibration=curve,rainTableMm=table.tolist(),
                 cutoff=cut,routeCut=route_cut(t,dev,scores),treeCut=threshold,
                 treeRouteCut=route_cut(t,dev,tree),v1RouteCut=route_cut(t,dev,prior),
                 v1VolumeCut=volume_threshold(key,prior,days),developmentDays=days)
    results=dict(rows=len(y),closures=int(y.sum()),fit_seconds=secs)
    for name,s,c in [('trees',tree,threshold),('v1',prior,release['v1VolumeCut']),('v2',scores,cut)]:
        results[name]=dict(ap=float(average_precision_score(y,s)),brier=float(np.mean((s-y)**2)),
                           hits=int((s[y]>=c).sum()),days=len(np.unique(key[s>=c])))
    print(results)
    for k,obj in [('model',release),('development',results)]:
        (OUT/(k+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    import sys
    if sys.argv[1:] == ['prepare']:prepare()
    elif sys.argv[1:] == ['train']:train()
    else:raise SystemExit('Choose prepare or train.')
