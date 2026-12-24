"""One locked comparison. All model choices are loaded before test scoring."""
import hashlib,json
from time import perf_counter
import numpy as np
from sklearn.metrics import average_precision_score
from dataset import DATA,FLOOD,status_class
from evaluate import SEED,F,METRO,fit_predict,route_hours,train_rows
from storm_bench import fixed_budget,paired_blocks
import storm_1h as v1
import release_model as v2
from release_inputs import base,enrich
from release_data import BEGIN_TEST,STOP,OUT


def posted(t,rows):
    """Sensitivity at :15. Keep original common rows, remove now-closed sites."""
    events={k:[] for k in t['ids']}
    for r in json.loads((DATA/'history.json').read_text()):
        if r['event'] in FLOOD and r['parent'] in events and r['time'] and r['created']:
            at=max(r['time'],r['created'])/1000
            if at<STOP:events[r['parent']].append((at,status_class(r['status'])))
    times=t['hour'][rows]+900
    keep=times+3600<STOP
    y=np.zeros(len(rows),bool)
    pts=t['point'][rows]
    order=np.argsort(pts)
    offsets=np.searchsorted(pts[order],np.arange(len(events)+1))
    for i,changes in enumerate(events.values()):
        if not changes:continue
        idx=order[offsets[i]:offsets[i+1]]
        when,code=np.array(sorted(changes)).T
        k=np.searchsorted(when,times[idx],side='right')-1
        keep[idx]&=(k<0)|(code[k]!=2)
        closed=when[code==2]
        y[idx]=np.searchsorted(closed,times[idx]+3600,side='right')>np.searchsorted(closed,times[idx],side='right')
    return keep,y


def metrics(y,key,p,cut,prob=True):
    alarm=p>=cut
    warned=np.unique(key[alarm])
    hit=int(alarm[y].sum())
    result=dict(rows=len(y),closures=int(y.sum()),hits=hit,missed=int(y.sum())-hit,
                warning_days=len(warned),false_days=len(np.setdiff1d(warned,key[y])),
                ap=float(average_precision_score(y,p)) if y.any() else None)
    if prob:
        result.update(expected=float(p.sum()),brier=float(np.mean((p-y)**2)))
    return result


def paired(day,y,a,b):
    out=paired_blocks(day,y,a,b)
    _,ix=np.unique(day[y]//7,return_inverse=True)
    gain=np.bincount(ix,weights=a[y].astype(int)-b[y].astype(int))
    out['blocks_won_tied_lost']=[int(x.sum()) for x in (gain>0,gain==0,gain<0)]
    out['net_excluding_best_block']=int(gain.sum()-gain.max())
    return out


def evaluate(t,te,scores,cuts,route_cuts):
    y=t['y'][te]
    day=t['day'][te]
    point=t['point'][te]
    key=day*len(t['ids'])+point
    south,north,west,east=METRO
    lat,lon=t['lat'][point],t['lon'][point]
    late,updated=posted(t,te)
    routes=json.loads((DATA/'route-points.json').read_text())
    masks={'county':np.ones(len(te),bool),'2025':t['year'][te]==2025,'2026':t['year'][te]==2026,
           'metro':(lat>=south)&(lat<=north)&(lon>=west)&(lon<=east),
           'jul_sep':np.isin(((t['hour'][te]-25200).astype('datetime64[s]').astype('datetime64[M]').astype(int)%12)+1,[7,8,9])}
    results,alarms,budget={}, {}, {}
    for name,p in scores.items():
        prob=name!='FLASH'
        cut=cuts[name]
        alarms[name]=p>=cut
        obj=dict(cutoff=cut)
        for label,m in masks.items():
            obj[label]=metrics(y[m],key[m],p[m],cut,prob)
        obj['posted_15']=metrics(updated[late],key[late],p[late],cut,prob)
        obj['budgets']=[fixed_budget(key,y,p,k) for k in [1000,5000,10000]]
        budget[name]=p>=obj['budgets'][-1]['threshold']
        if prob:
            parts=route_hours(t,te,p,routes,'prob')
            ry,rk,rp=[np.concatenate([a[j] if j!=2 else a[j]*len(routes)+i
                                     for i,a in enumerate(parts)]) for j in [4,2,3]]
            obj['routes']=dict(cutoff=route_cuts[name],**metrics(ry,rk,rp,route_cuts[name]))
        results[name]=obj
    results['differences']={}
    for other in ['trees','v1']:
        results['differences'][other]={
            'fixed':paired(day,y,alarms['v2'],alarms[other]),
            'posted_15':paired(day[late],updated[late],alarms['v2'][late],alarms[other][late]),
            'budget_10000_including_ties':paired(day,y,budget['v2'],budget[other])}
    return results


def main():
    frozen=(OUT/'model.json').read_bytes()
    model=json.loads(frozen)
    prior=json.loads((OUT.parent/'storm_model.json').read_text())
    t,z,stats=base()
    dev=np.flatnonzero(t['year']<2025)
    te=np.flatnonzero((t['hour']>=BEGIN_TEST)&(t['hour']<STOP))
    # Repeat the previous tree sampler's four development draws.
    rng=np.random.default_rng(SEED)
    for yr in range(2021,2025):
        train_rows(dev[t['year'][dev]!=yr],t['y'],rng)
    trees=fit_predict('boosted trees, app inputs',t,dev,te,rng)
    flash=np.nan_to_num(t['X'][:,F['flash_crest_near']])
    def score(impl,inputs,obj):
        raw=impl.predict(t,inputs,te,np.array(obj['weights']),np.array(obj['rainTableMm']))
        return v1.calibrate(raw,obj['calibration'])
    previous=score(v1,z,prior)
    zz=enrich(t,z)
    start=perf_counter()
    challenger=score(v2,zz,model)
    elapsed=perf_counter()-start
    cuts=dict(v2=model['cutoff'],trees=model['treeCut'],v1=model['v1VolumeCut'],
              FLASH=float(np.median(flash[dev][t['y'][dev]])))
    routes=dict(v2=model['routeCut'],trees=model['treeRouteCut'],v1=model['v1RouteCut'])
    results=evaluate(t,te,dict(trees=trees,v1=previous,v2=challenger,FLASH=flash[te]),cuts,routes)
    results.update(model_sha256=hashlib.sha256(frozen).hexdigest(),score_seconds=elapsed,
                   issue_hours=len(np.unique(t['hour'][te])),dates=len(np.unique(t['day'][te])),
                   coverage={k:float(np.isfinite(zz[k][te]).mean()) for k in ['mstav','qpf','rain_gauge','stream']})
    (OUT/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    print('Complete',results['model_sha256'])

if __name__=='__main__':main()
