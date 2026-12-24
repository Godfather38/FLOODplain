"""Package point-in-time HRRR weather and lagged USGS / RFCD summaries.
Run from tools/closure. No SFINCS, no county labels and no reserve storms in the output.
"""
import csv
import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from numcodecs import blosc
from scipy.ndimage import maximum_filter

from acquire_alert import SITES as TIPS
from acquire_flow import SITES as FLOW
from dataset import DATA, AZ, HOUR, gauge_inputs

OUT = Path(__file__).resolve().parent/'release'
START = int(datetime(2021,1,1,tzinfo=AZ).timestamp())
STOP = int(datetime(2026,10,8,tzinfo=AZ).timestamp())
BEGIN_TEST = int(datetime(2025,1,8,tzinfo=AZ).timestamp())
BEGIN_RESERVE = int(datetime(2026,10,15,tzinfo=AZ).timestamp())


def project(lat, lon):
    """HRRR spherical Lambert conformal, grid origin in metres, x east and y north."""
    r=np.pi/180
    n=np.sin(38.5*r)
    a=6371229*np.cos(38.5*r)/n
    rho=a*(np.tan(np.pi/4+38.5*r/2)/np.tan(np.pi/4+lat*r/2))**n
    east=rho*np.sin(n*(lon+97.5)*r)
    north=a-rho*np.cos(n*(lon+97.5)*r)
    return np.rint((east+2697520.14252193)/3000).astype(int),np.rint((north+1587306.15255666)/3000).astype(int)


def tile(p):
    data=p.read_bytes()
    if data[3] not in (2,4):
        raise ValueError(p)
    return np.frombuffer(blosc.decompress(data),'<f'+str(data[3])).astype('f4').reshape(-1,150,150)


def weather(hours,lat,lon):
    x,y=project(lat,lon)
    if np.any(x//150!=3) or np.any(y//150!=2):
        raise ValueError('Outside HRRR Arizona chunk')
    pixels,idx=np.unique((y%150)*150+x%150,return_inverse=True)
    days,day_idx=np.unique((hours-7*HOUR)//86400,return_inverse=True)
    rain=np.full((len(hours),len(pixels)),np.nan,'f4')
    nearby=rain.copy()
    soil=np.full((len(days),len(pixels)),np.nan,'f4')
    for k,day in enumerate(days):
        stamp=str(np.datetime64(int(day),'D')).replace('-','')
        sel=np.flatnonzero(day_idx==k)
        # 00 UTC run, forecast index 0 ends at 01 UTC. An issue at 07 UTC
        # needs index 7, covering 07-08 UTC, not analysis or later rain.
        lead=(hours[sel]-day*86400)//HOUR
        assert lead.min()>=7 and lead.max()<=30
        fp=DATA/'hrrr'/stamp
        if fp.exists() and stamp != "20210823":  # incomplete 47-step cycle, alignment uncertain
            raw=tile(fp)
            if len(raw)!=48:
                raise ValueError(fp)
            vals=raw[lead,:45,:49].copy()
            vals[(vals<0)|(vals>500)]=np.nan
            ii,jj=pixels//150,pixels%150
            rain[sel]=vals[:,ii,jj]
            nearby[sel]=maximum_filter(np.nan_to_num(vals,nan=-1),size=(1,5,5))[:,ii,jj]
        sp=DATA/'mstav'/stamp
        if sp.exists():
            z=tile(sp).reshape(-1)[pixels]
            soil[k]=np.where((z>=0)&(z<=100),z,np.nan)
    nearby[nearby<0]=np.nan
    return dict(pixel=idx.astype('i2'),day_index=day_idx.astype('i2'),
                qpf=rain,area_qpf=nearby,mstav=soil)


def tips_at(hours, times, level):
    """Cumulative counter increments only. Exclude resets, flagged spikes and long gaps."""
    inc=np.diff(level)
    ok=(inc>0)&(inc<=4)&(np.diff(times)<=86400)
    tip_times=times[1:][ok]
    mm=np.r_[0,np.cumsum(inc[ok]*25.4)]
    # Conservative 15-minute lag before using a gauge packet.
    issue=hours-900
    def cumulative(end):
        return mm[np.searchsorted(tip_times,end,side='right')]
    prev=np.searchsorted(times,issue,side='right')-1
    fresh=(prev>=0)&(issue-times[prev]<=86400)
    return [np.where(fresh,cumulative(issue)-cumulative(issue-h*3600),np.nan) for h in (1,6)]


def add_sensors(hours):
    station_map={a['site']:a for a in json.loads((DATA/'tips'/'stations.json').read_text())['data']}
    result={}
    counts={}
    for source,sites in [('tips',TIPS),('newflow',FLOW)]:
        meta,signals,ids=[],[],[]
        counts[source]={}
        for site in sites:
            vals={}
            for path in sorted((DATA/source).glob(site+'-*.csv.gz')):
                with gzip.open(path,'rt',errors='replace') as f:
                    for row in csv.reader(f):
                        if source=='tips':
                            if len(row)<3 or row[0]!=site or '*' in ''.join(row) or not row[2].strip():
                                continue
                            ts=int(datetime.fromisoformat(row[1]).replace(tzinfo=AZ).timestamp())
                            try:
                                value=float(row[2])
                            except ValueError:
                                continue
                            lat,lon=map(float,(station_map[site]['latitude'],station_map[site]['longitude']))
                        else:
                            ts=int(row[0])
                            lat,lon,value=map(float,row[1:])
                        if START<=ts<STOP and np.isfinite(value) and value>=0:
                            vals[ts]=value
            if not vals:
                continue
            counts[source][site]=len(vals)
            times=np.array(sorted(vals))
            levels=np.array([vals[t] for t in times])
            if source=='tips':
                arr=tips_at(hours,times,levels)
            else:
                arr=gauge_inputs(hours.astype(float)-900,times,levels)
            meta.append([lat,lon])
            signals.append(arr)
            ids.append(site)
        if not meta:
            raise ValueError(source)
        result[source]=np.array(signals,dtype='f4')
        result[source+'_coords']=np.array(meta)
        result[source+'_ids']=np.array(ids)
    return result,counts


def inventory():
    hours=[]
    for path in sorted(DATA.glob('mrms-hourly-*.npz')):
        with np.load(path) as z:
            ids=z['ids']
            h=z['hours']
            hours.extend(h[(h>=START)&(h<STOP)].tolist())
    points={c['id']:c for c in json.loads((DATA/'closures.json').read_text())}
    return np.sort(hours),ids,np.array([points[k]['lat'] for k in ids]),np.array([points[k]['lon'] for k in ids])


def main():
    hours,ids,lat,lon=inventory()
    z=weather(hours,lat,lon)
    sensor,counts=add_sensors(hours)
    meta=dict(hours=len(hours),points=len(ids),distinct_pixels=z['qpf'].shape[1],
              qpf_hours=int(np.isfinite(z['qpf']).any(1).sum()),
              soil_days=int(np.isfinite(z['mstav']).any(1).sum()),days=len(z['mstav']),
              station_rows=counts)
    for name,cols in [('forecast',z),('stations',sensor)]:
        p=OUT/f'{name}.npz'
        np.savez_compressed(p,hours=hours,ids=ids,**cols)
        meta[name+'_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
    (OUT/'sources.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(meta)


if __name__=='__main__':
    main()
