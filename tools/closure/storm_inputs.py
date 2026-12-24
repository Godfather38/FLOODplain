"""Hourly features for the offline county challenger. No SFINCS inputs."""
import gzip
import hashlib
import json
import urllib.request

import numpy as np
from scipy.spatial.distance import cdist
from dataset import DATA, FLOOD, HOUR, load_mrms, status_class

TILES = {
    'N31W111': '904525c6ef3a0e527ce359bcac72f3dac18d45b4bda6845b0ae2bc4a505f37de',
    'N31W112': '0b1f0591f1114d924bd9ab4a6d97401d3b0ed5e79bcb8d5be27b29e949365521',
    'N32W111': '8bf498aa7197522aac6e5176ce88bfa92f03c3544cdaa7b7cccf3af13ec69760',
    'N32W112': 'c2430df43ccfdadf26659a265711065d7b3064afd6324731ef24b4bdb61d267e',
}


def terrain(lat, lon):
    """Mapzen terrain tiles on AWS. Approximate terrain relief, not deck height."""
    folder = DATA / 'skadi'
    folder.mkdir(exist_ok=True)
    out = np.full((len(lat), 3), np.nan)
    for tile, digest in TILES.items():
        p = folder / (tile + '.hgt.gz')
        if not p.exists():
            url = f'https://s3.amazonaws.com/elevation-tiles-prod/skadi/{tile[:3]}/{p.name}'
            with urllib.request.urlopen(url, timeout=90) as response:
                blob = response.read()
            if hashlib.sha256(blob).hexdigest() != digest:
                raise ValueError(tile)
            p.write_bytes(blob)
        if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError('Check terrain tile ' + tile)
        with gzip.open(p, 'rb') as f:
            dem = np.frombuffer(f.read(), '>i2').reshape(3601, 3601)
        south, west = int(tile[1:3]), -int(tile[4:])
        for j in np.flatnonzero((np.floor(lat)==south) & (np.floor(lon)==west)):
            r, c = round((south+1-lat[j])*3600), round((lon[j]-west)*3600)
            window = dem[max(0,r-18):r+19, max(0,c-18):c+19]
            low, mid, high = np.percentile(window[window > -32000], [10,50,90])
            out[j] = [dem[r,c], high-low, mid-float(dem[r,c])]
    if not np.all(np.isfinite(out)) or np.any(out[:,0] < -32000):
        raise ValueError('Missing terrain')
    return out


def county(ids, hours, distance, history):
    """As-of status transitions, recent field activity and historical susceptibility."""
    col = {k:i for i,k in enumerate(ids)}
    by_point = [[] for _ in ids]
    for h in history:
        if h['event'] in FLOOD and h['parent'] in col and h['time'] and h['created']:
            known = max(h['time'],h['created'])/1000
            by_point[col[h['parent']]].append((known, status_class(h['status'])))
    shape = (len(hours),len(ids))
    out = {k:np.zeros(shape,np.float32) for k in
           ['caution','fresh_caution','prior_closed','prior_caution','recent_local',
            'recent_county','closed_near','caution_near']}
    state = np.zeros(shape, np.int8)
    for k, events in enumerate(by_point):
        if not events:
            continue
        times, labels = np.array(sorted(events)).T
        idx = np.searchsorted(times,hours,side='right')-1
        state[:,k] = np.where(idx<0,0,labels[idx])
        out['caution'][:,k] = caut = state[:,k]==1
        out['fresh_caution'][:,k] = caut * np.exp(-np.maximum(0,hours-times[idx])/(4*HOUR))
        for code, key in [(2,'prior_closed'),(1,'prior_caution')]:
            days = np.unique(((times[labels==code]-7*HOUR)//86400).astype(int))
            # Count only completed days before a full seven-day blackout.
            out[key][:,k] = np.searchsorted(days,(hours-7*HOUR)//86400-7)
        for when, code in events:
            if not code:
                continue
            sl = slice(*np.searchsorted(hours,[when,when+3*HOUR]))
            weight = np.exp(-(hours[sl]-when)/HOUR)[:,None]
            out['recent_local'][sl] += weight*np.exp(-distance[k]/10)
            out['recent_county'][sl] += weight
    kernel = np.exp(-distance/12).astype(np.float32)
    np.fill_diagonal(kernel,0)
    for code, key in [(1,'caution_near'),(2,'closed_near')]:
        active = state==code
        any_active = active.any(1)
        out[key][any_active] = active[any_active].astype(np.float32) @ kernel
    return out


def lag(x,hours,n):
    j = np.searchsorted(hours,hours-n*HOUR)
    return np.where((hours[j]==hours-n*HOUR)[:,None],x[j],np.nan)


def rain_bins(now, earlier, area):
    """Current, previous and neighborhood rain define 150 possible states."""
    a = np.searchsorted([.05,1,5,15,30],now)
    b = np.searchsorted([.05,1,5,15],earlier)
    c = np.searchsorted([.05,.5,2,6],area)
    return np.where(np.isfinite(now+earlier+area),25*a+5*b+c,150).astype(np.int16)


def rain_statistics(hours, years, bins, now):
    """Next-hour rain is used ONLY as the training target for the rain table."""
    stats = {}
    for year in (2021,2022,2023,2024):
        idx = np.flatnonzero((years[:-1]==year) & (years[1:]==year) &
                             (np.diff(hours)==HOUR))
        b, target = bins[idx].ravel(), now[idx+1].ravel()
        keep = np.isfinite(target)
        stats[year] = np.vstack([np.bincount(b[keep],minlength=151),
                                np.bincount(b[keep],weights=target[keep],minlength=151)])
    return stats


def rain_table(stats, allowed):
    count, total = sum(stats[int(y)] for y in allowed)
    return (total + 25*total.sum()/count.sum()) / (count+25)


def features(t):
    ids, hours, m, _, _ = load_mrms()
    assert np.array_equal(ids,t['ids'])
    ix = np.searchsorted(hours,t['hour'])
    point = t['point']
    coords = np.column_stack((111*t['lat'],94*t['lon']))
    dist = cdist(coords,coords)
    out = {name:x[ix,point] for name,x in county(ids,hours,dist,json.loads(
        (DATA/'history.json').read_text())).items()}
    hgt = terrain(t['lat'],t['lon'])
    for i,key in enumerate(['height','relief','valley']):
        out[key] = hgt[point,i].astype(np.float32)
    now = m['qpe1h_max3'].astype(np.float32)
    prev = lag(now,hours,1)
    kernel = np.exp(-dist/8).astype(np.float32)
    kernel[dist>35] = 0
    np.fill_diagonal(kernel,0)
    denom = np.isfinite(now).astype(np.float32) @ kernel
    area = (np.nan_to_num(now) @ kernel) / np.maximum(denom,1e-6)
    area[denom==0] = np.nan
    bins = rain_bins(now,prev,area)
    years = (hours-7*HOUR).astype('datetime64[s]').astype('datetime64[Y]').astype(int)+1970
    stats = rain_statistics(hours,years,bins,now)
    out['area'] = area[ix,point]
    out['area_prior'] = lag(area,hours,1)[ix,point]
    out['rain_bin'] = bins[ix,point]
    for key,x in [('rain',now),('crest',m['crest_usf_max3'])]:
        carry = np.zeros(len(ids))
        buf = np.empty_like(now)
        for i,h in enumerate(hours):
            if not i or h-hours[i-1]!=HOUR:
                carry.fill(0)
            carry = .84*carry + np.nan_to_num(x[i])
            buf[i] = carry
        out[key+'_store'] = buf[ix,point]
    return out, stats


def history_before_fold(t,z,year):
    """Omit validation-year historical decisions from subsequent training years."""
    if year>=2024:  # No later year is trained.
        return z
    col={key:i for i,key in enumerate(t['ids'])}
    seen={1:set(),2:set()}
    for h in json.loads((DATA/'history.json').read_text()):
        code=status_class(h['status'])
        if not code or h['parent'] not in col or h['event'] not in FLOOD:
            continue
        if not h['created'] or not h['time']:
            continue
        sec=max(h['time'],h['created'])//1000 - 7*HOUR
        if np.datetime64(int(sec),'s').astype('datetime64[Y]').astype(int)+1970==year:
            seen[code].add((col[h['parent']],sec//86400))
    # Only later build rows need correction, respecting the 7-day blackout.
    changed=dict(z)
    idx=np.flatnonzero((t['year']>year)&(t['year']<=2024))
    for code,name in [(1,'prior_caution'),(2,'prior_closed')]:
        changed[name]=z[name].copy()
        count=np.zeros(len(col))
        cutoff=(t['hour'][idx]-7*HOUR)//86400-7
        for site,day in seen[code]:
            count[site]+=1
            partial=idx[:np.searchsorted(cutoff,day,side='right')]
            changed[name][partial[t['point'][partial]==site]]+=1
        changed[name][idx]-=count[t['point'][idx]]
        assert np.all(changed[name][idx]>=0)
    return changed
