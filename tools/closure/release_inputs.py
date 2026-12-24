"""Rebuild the admitted rows, with no post-reservation observations."""
import json
from unittest.mock import patch

import numpy as np
from scipy.spatial.distance import cdist
import dataset
import storm_inputs
from dataset import DATA,FLOOD,status_class
from release_data import START,STOP,OUT


def base():
    ids,h,m,d,v=dataset.load_mrms()
    take=(h>=START)&(h<STOP)
    day=(d>=START)&(d<STOP)
    def restricted():
        return ids,h[take],{k:x[take] for k,x in m.items()},d[day],{k:x[day] for k,x in v.items()}
    assert np.all(np.isin((h[take]-25200)//86400,(d[day]-25200)//86400))
    with patch.object(dataset,'load_mrms',restricted),patch.object(storm_inputs,'load_mrms',restricted):
        t=dataset.build()
        z,stats=storm_inputs.features(t)
    del t['raw'],t['y3']
    assert t['hour'].max()+3600<=STOP
    return t,z,stats


def field_activity(t,hours,loc):
    """Fresh county activity at other sites. Only use records already entered."""
    pos={k:i for i,k in enumerate(t['ids'])}
    dist=cdist(loc,loc)
    np.fill_diagonal(dist,np.inf)
    closed=np.zeros((len(hours),len(pos)),dtype='f4')
    caution=np.zeros_like(closed)
    legacy={k:[set() for _ in pos] for k in [1,2]}
    for a in json.loads((DATA/'history.json').read_text()):
        if a['event'] not in FLOOD or a['parent'] not in pos or not a['time'] or not a['created']:
            continue
        at=max(a['time'],a['created'])/1000
        code=status_class(a['status'])
        if not code or at>=STOP:continue
        site=pos[a['parent']]
        if at<START:
            legacy[code][site].add(int((at-25200)//86400))
            continue
        i,j=np.searchsorted(hours,[at,at+7200])
        w=np.exp(-(hours[i:j]-at)/2100)[:,None]*np.exp(-dist[site]/6)
        target=closed if code==2 else caution
        target[i:j]+=w
    return closed,caution,legacy


def enrich(t,z):
    z=dict(z)
    pt=t['point']
    scale=np.array([111,94])
    loc=np.c_[t['lat'],t['lon']]*scale
    with np.load(OUT/'forecast.npz') as f:
        assert np.array_equal(t['ids'],f['ids'])
        hours=f['hours']
        ix=np.searchsorted(hours,t['hour'])
        assert np.array_equal(hours[ix],t['hour'])
        pix=f['pixel'][pt]
        for k in ('qpf','area_qpf'):
            z[k]=f[k][ix,pix]
        z['mstav']=f['mstav'][f['day_index'][ix],pix]
    closed,caution,legacy=field_activity(t,hours,loc)
    z['burst_closed']=closed[ix,pt]
    z['burst_caution']=caution[ix,pt]
    # Prior counts in V1 included summer 2020. Remove them for this head.
    for key,code in [('prior_closed',2),('prior_caution',1)]:
        z[key]=z[key]-np.array(list(map(len,legacy[code])),dtype='f4')[pt]
        assert np.min(z[key])>=0
    with np.load(OUT/'stations.npz') as g:
        assert np.array_equal(t['ids'],g['ids']) and np.array_equal(hours,g['hours'])
        for kind,keys,radius in [('tips',['rain_gauge','rain_gauge6'],10),('newflow',['stream','stream_rise'],18)]:
            distance=cdist(loc,g[kind+'_coords']*scale)
            data=g[kind]
            for j,key in enumerate(keys):
                # Max positive reading of the three nearest stations, distance discounted.
                out=np.full((len(hours),len(loc)),np.nan,dtype='f4')
                for rank in np.argsort(distance,axis=1)[:,:3].T:
                    weight=np.exp(-distance[np.arange(len(loc)),rank]/radius).astype('f4')
                    out=np.fmax(out,np.maximum(0,data[rank,j].T)*weight)
                z[key]=out[ix,pt]
    return z
