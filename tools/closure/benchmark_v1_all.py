"""Read-only frozen V1 benchmark. No training, cutoff selection or calibration fit."""
import argparse,hashlib,json
from datetime import datetime
from collections import Counter,defaultdict
import numpy as np
from sklearn.metrics import average_precision_score
from dataset import DATA,AZ,FLOOD,status_class,build
from storm_inputs import features
from storm_1h import predict,calibrate
from evaluate import route_hours
from release_bench import metrics,posted
from benchmark_v1 import check,read,OUT
from unittest.mock import patch


def reconcile(t):
    """Count raw Closed entries before applying the app's eligibility rules."""
    sites={r['id']:r for r in read(DATA/'closures.json')}
    events=defaultdict(list)
    for r in read(DATA/'history.json'):
        if r['time'] and r['event'] in FLOOD:
            events[r['parent']].append((r['time']/1000,status_class(r['status'])))
    hours=set(np.unique(t['hour']))
    audit={str(y):Counter() for y in range(2021,2027)}
    for key,changes in events.items():
        seen=set()
        for when,c in sorted(changes):
            if c!=2:continue
            h=int((when-.001)//3600)*3600
            yr=str(datetime.fromtimestamp(h,AZ).year)
            if yr not in audit:continue
            prev=max(((at,state) for at,state in changes if at<=h),default=(0,0))[1]
            if h not in hours:reason='no_sample'
            elif key not in sites or h<(sites[key]['created'] or 0)/1000:reason='no_prior_site'
            elif prev==2:reason='already_closed'
            elif h in seen:reason='same_point_hour'
            else:reason='eligible'
            audit[yr][reason]+=1
            seen.add(h)
    for yr,c in audit.items():
        assert c['eligible']==t['y'][t['year']==int(yr)].sum()
    return audit


def main(dev_file):
    ref=read(OUT/'v1_reference.json')
    check(OUT.parent/'storm_model.json',ref['version'])
    m=read(OUT.parent/'storm_model.json')
    cut=ref['budgets'][-1]['threshold']
    assert len(m['weights'])==47 and cut==0.0008185309980277522
    t=build()
    z,_=features(t)
    idx=np.flatnonzero(np.isin(t['year'],[2025,2026]))
    y=t['y'][idx]
    p=calibrate(predict(t,z,idx,np.array(m['weights']),np.array(m['rainTableMm'])),m['calibration'])
    assert np.isfinite(p).all()
    day=t['day'][idx]
    key=day*len(t['ids'])+t['point'][idx]
    def summary(mask):
        return metrics(y[mask],key[mask],p[mask],cut)
    rows=np.arange(len(y))
    reserve=t['hour'][idx]>=datetime(2026,10,15,tzinfo=AZ).timestamp()
    result=dict(model_sha256=ref['version'],cutoff=cut,dates=len(np.unique(day)),
                issue_hours=len(np.unique(t['hour'][idx])),pooled=summary(rows),
                by_year={str(k):summary(t['year'][idx]==k) for k in [2025,2026]},
                earlier=summary(~reserve),autumn=summary(reserve),eligibility=reconcile(t),
                development_cut=dict(cutoff=ref['cutoff'],**metrics(y,key,p,ref['cutoff'])),
                original_cut=dict(cutoff=m['testCut'],**metrics(y,key,p,m['testCut'])))
    for name,expected in [('earlier',ref['budgets'][-1]['expected_hits']),
                          ('autumn',read(OUT/'v1_benchmark.json')['primary']['hits'])]:
        assert result[name]['hits']==expected
    with patch('release_bench.STOP',int(t['hour'].max()+7200)):
        keep,late=posted(t,idx)
    result['posted_15']=metrics(late[keep],key[keep],p[keep],cut)
    routes=read(DATA/'route-points.json')
    parts=route_hours(t,idx,p,routes,'prob')
    ry,rk,rp=[np.concatenate([item[j] if j!=2 else item[j]*len(routes)+i
                               for i,item in enumerate(parts)]) for j in [4,2,3]]
    threshold=ref['routes']['cutoff']
    result['routes']=dict(cutoff=threshold,**metrics(ry,rk,rp,threshold))
    # Optional pre-existing out-of-fold development ranks. Never score fit rows
    # with final weights or combine their metrics with the locked test.
    if dev_file:
        dev=np.flatnonzero(t['year']<2025)
        raw=np.load(dev_file,allow_pickle=False)
        assert np.all(np.isfinite(raw[dev])) and np.isnan(raw[len(dev):]).all()
        result['development_diagnostic']={}
        for year in (2021,2022,2023,2024,'all'):
            sel=dev if year=='all' else dev[t['year'][dev]==year]
            result['development_diagnostic'][str(year)]=dict(rows=len(sel),closures=int(t['y'][sel].sum()),
                raw_out_of_fold_ap=float(average_precision_score(t['y'][sel],raw[sel])))
    check(OUT.parent/'storm_model.json',ref['version'])
    print(result)
    (OUT/'v1_all.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dev-oof',help='Optional uncalibrated V1 fold predictions from release_fit.py prepare')
    main(parser.parse_args().dev_oof)
