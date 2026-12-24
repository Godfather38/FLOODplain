"""Replay the frozen 255-hit model on the separately preserved autumn archive."""
import hashlib,json
from datetime import date,datetime
from pathlib import Path
from unittest.mock import patch
import numpy as np
from scipy.spatial.distance import cdist
import dataset,storm_inputs
from dataset import DATA,AZ
from evaluate import route_hours
from storm_1h import predict,calibrate
from release_bench import metrics,posted

OUT=DATA.parent/'release'
def read(path):return json.loads(path.read_text())
def check(path,digest):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError(path)


def samples(a):
    """Use only the reserved radar. Every block follows an archive gap, resetting stores."""
    h=a['hourly_hours']
    assert np.all(np.diff(h)>0)
    assert np.array_equal(h,a['radar_hours'])
    for key in ['radar','daily']:assert np.array_equal(a['hourly_ids'],a[key+'_ids'])
    def load():
        cols={k:a['hourly_'+k] for k in ['crest_usf','crest_usf_max3','qpe_ffg1h_max3']}
        for suffix in ['','_max3']:cols['qpe1h'+suffix]=a['radar_rqpe1h'+suffix]
        return a['hourly_ids'],h,cols,a['daily_hours'],dict(qpe72h_max3=a['daily_qpe72h_max3'])
    with patch.object(dataset,'load_mrms',load),patch.object(storm_inputs,'load_mrms',load):
        t=dataset.build()
        z,_=storm_inputs.features(t)
    return t,z


def main():
    ref=read(OUT/'v1_reference.json')
    model=OUT.parent/'storm_model.json'
    check(model,ref['version'])
    m=read(model)
    assert len(m['weights'])==47
    meta=read(OUT/'reserved_inputs.json')
    file=OUT/'reserved_inputs.npz'
    check(file,meta['sha256'])
    seal=read(OUT/'reserve.json')
    for name in ['history.json','closures.json']:check(DATA/name,seal['sha256'][name])
    a=np.load(file)
    t,z=samples(a)
    rows=np.arange(len(t['y']))
    y,pt,day=t['y'],t['point'],t['day']
    key=day*len(t['ids'])+pt
    p=calibrate(predict(t,z,rows,np.array(m['weights']),np.array(m['rainTableMm'])),m['calibration'])
    assert np.all(np.isfinite(p))
    cut=ref['budgets'][-1]['threshold']
    assert ref['budgets'][-1]['expected_hits']==255
    assert set(np.unique(day))=={date.fromisoformat(d).toordinal() for b in seal['blocks'] for d in b}
    def subset(mask):
        return metrics(y[mask],key[mask],p[mask],cut)
    result=dict(sha256=ref['version'],dates=len(np.unique(day)),hours=len(np.unique(t['hour'])),
                locations=len(np.unique(pt)),cutoff=cut,primary=subset(rows),
                original=dict(cutoff=m['testCut'],**metrics(y,key,p,m['testCut'])),
                development_match=dict(cutoff=ref['cutoff'],**metrics(y,key,p,ref['cutoff'])))
    result['blocks']={}
    for b in seal['blocks']:
        mask=np.isin(day,[date.fromisoformat(d).toordinal() for d in b])
        result['blocks'][b[0]+' to '+b[-1]]=subset(mask)
    # Reuse the latency sensitivity code with the end of this separate archive.
    with patch('release_bench.STOP',int(t['hour'].max()+7200)):
        keep,late=posted(t,rows)
    result['posted_15']=metrics(late[keep],key[keep],p[keep],cut)
    routes=read(DATA/'route-points.json')
    parts=route_hours(t,rows,p,routes,'prob')
    ry,rk,rp=[np.concatenate([item[j] if j!=2 else item[j]*len(routes)+i
                               for i,item in enumerate(parts)]) for j in [4,2,3]]
    threshold=ref['routes']['cutoff']
    result['routes']=dict(cutoff=threshold,**metrics(ry,rk,rp,threshold))
    result['route_events']=[dict(route=route,issue=datetime.fromtimestamp(int(h),AZ).isoformat(),
                                probability=float(value),hit=bool(value>=threshold))
                            for route,hours,_,values,hits in parts for h,value in zip(hours[hits],values[hits])]
    # New measurements enter only *after* the scores are final. Compare weather regimes.
    ix=np.searchsorted(a['hourly_hours'],t['hour'])
    pix=a['pixel'][pt]
    scale=np.array([111,94])
    sites=np.c_[t['lat'],t['lon']]*scale
    groups={'HRRR forecasts measurable rain (>=0.25 mm)':(a['qpf'][ix,pix],.25),
            'MSTAV >=50 percent':(a['mstav'][a['day_index'][ix],pix],50)}
    for name,source,limit in [('rain gauge >=1 mm in 1h','tips',1),('streamflow >=1 cfs','newflow',1)]:
        dist=cdist(sites,a[source+'_coords']*scale)
        near=np.argsort(dist,axis=1)[:,:3]
        vals=a[source][:,0][near[pt],ix[:,None]]
        groups[name]=(np.fmax.reduce(vals,axis=1),limit)
    result['slices']={}
    for name,(values,floor) in groups.items():
        result['slices'][name]={k:subset(mask) for k,mask in
            [('yes',values>=floor),('no',values<floor),('unknown',~np.isfinite(values))] if mask.any()}
    result['misses']=[dict(point=str(t['ids'][pt[i]]),issue=datetime.fromtimestamp(int(t['hour'][i]),AZ).isoformat(),
                          probability=float(p[i]),forecast_mm=float(a['qpf'][ix[i],pix[i]]))
                      for i in np.flatnonzero(y & (p<cut))]
    assert sum(s['hits'] for s in result['blocks'].values())==result['primary']['hits']
    (OUT/'v1_benchmark.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for k in ['primary','original','development_match','posted_15','routes','blocks']:print(k,result[k])

if __name__=='__main__':main()
