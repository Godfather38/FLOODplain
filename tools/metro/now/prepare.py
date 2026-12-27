"""Make as-of examples. Never train here. Requires NumPy only."""
from pathlib import Path
import argparse, hashlib, json
import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / 'inputs'
H = 3600
YEARS = {'train': range(2021,2025), 'validation': [2025], 'test': [2026]}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def reports(data):
    events = {}
    for e in json.loads((data/'history.json').read_text()):
        if not e['time'] or not e['created'] or e['event'] not in ('Flooding','Ponding Area (Hazard)','Ponding Area Hazard'):
            continue
        status = e['status'].strip().lower()
        state = 2 if status.startswith(('closed','road closed')) else 1 if status.startswith(('proceed','road open with')) else 0 if status=='open' else -1
        events.setdefault(e['parent'], []).append((max(e['time'],e['created']) / 1000, state))
    return events

def asof(events, issue):
    if not events:
        return np.zeros(len(issue),dtype=np.int8)
    times,code = map(np.asarray,zip(*sorted(events)))
    ix = np.searchsorted(times, issue, side='right') - 1
    active = np.where(ix < 0, 0, code[ix])
    # A long-standing notice is neither a fresh positive nor a negative.
    return np.where((active>0)&(issue-times[ix]>3*H), -1, active).astype('i1')

def year_data(data, year, pins, events, start):
    with np.load(data/f'mrms-radar-{year}.npz') as a, np.load(data/f'mrms-hourly-{year}.npz') as b:
        ids = a['ids'].tolist()
        t = a['hours'].astype('i8')
        assert len(set(ids))==len(ids) and np.all(np.diff(t)>0)
        assert np.array_equal(t,b['hours']) and np.array_equal(a['ids'],b['ids'])
        cols = [ids.index(p['id']) for p in pins]
        rain = a['rqpe1h_max3'][:,cols].astype('f4')
        crest = b['crest_usf_max3'][:,cols].astype('f4')
        ffg = b['qpe_ffg1h_max3'][:,cols].astype('f4')
    # Simulate 15 minutes to receive the radar products. Historical publication times unknown.
    issue = t + 900
    ok = ((t - np.roll(t,2))==2*H)&((t-np.roll(t,1))==H)
    prev = np.roll(rain,1,axis=0)
    three = rain + prev + np.roll(rain,2,axis=0)
    rise = crest - np.roll(crest,1,axis=0)
    raw = np.stack([rain,prev,three,crest,rise,ffg], axis=2)
    valid = ok[:,None] & np.isfinite(raw).all(2) & (raw[:,:,[0,1,2,3,5]]>=0).all(2) & (rise<=crest)
    y = np.stack([asof(events.get(p['id'],[]),issue) for p in pins], axis=1)
    valid &= (y>=0) & (t[:,None]-2*H>=start)
    # Weather-only storm grouping across all county pins. No label-based selection.
    wet = np.any((rain>=2.54)|((rise>=.1)&(crest>=.5)&ok[:,None]),axis=1)
    return t,wet,valid,raw,y

def prepare(data):
    base = {p['id']:p for p in json.loads((data/'closures.json').read_text())}
    pins = [p for p in json.loads((INPUT/'points.json').read_text()) if not p['city'] and p.get('profile')]
    start = np.array([base[p['id']]['created']/1000 for p in pins])
    assert all(np.hypot((base[p['id']]['lat']-p['lat'])*111000,(base[p['id']]['lon']-p['lon'])*94000)<20 for p in pins)
    assert len(set(p['id'] for p in pins))==len(pins)
    sources = [data/'history.json',data/'closures.json',INPUT/'points.json',INPUT/'frozen.json']
    sources += [data/f'mrms-{k}-{y}.npz' for y in range(2021,2027) for k in ('hourly','radar')]
    summary = {'sha256':{p.name:digest(p) for p in sources},'pins':len(pins),'splits':{}}
    events = reports(data)
    years = {y:year_data(data,y,pins,events,start) for y in range(2021,2027)}
    active = np.concatenate([t[wet] for t,wet,*_ in years.values()])
    assert np.all(np.diff(active)>0)
    clusters = np.split(active, np.flatnonzero(np.diff(active)>12*H)+1)
    # Entire wet cluster and six-hour tail must belong to the same split.
    group = {}
    for times in clusters:
        for hour in range(int(times[0]),int(times[-1])+6*H+1,H):
            group[hour]=int(times[0])
    seen=set()
    last=None
    topo=np.clip(np.array([p['profile'][1:4] for p in pins],dtype='f4'),-3,3)
    for split,years_in_split in YEARS.items():
        rows=[]
        for year in years_in_split:
            t,wet,valid,raw,y=years[year]
            g=np.array([group.get(int(h),0) for h in t])
            h,j=np.where(valid)
            rows.append((raw[h,j],j.astype('i2'),t[h],g[h],y[h,j]))
        x,pin,t,g,y=map(np.concatenate,zip(*rows))
        unique=set(g.tolist())-{0}
        assert seen.isdisjoint(unique) and (last is None or t.min()-last>24*H), 'storm or feature window crosses split'
        seen.update(unique)
        last=t.max()
        dest=INPUT/(split+'.npz')
        np.savez_compressed(dest,x=x,pin=pin,scan=t,storm=g,y=y,topo=topo)
        summary['splits'][split]=dict(rows=len(y),hours=len(np.unique(t)),storms=len(unique),
            reported_storms=len(set(g[y>0].tolist())-{0}),reported_hours=int((y>0).sum()),
            closed_hours=int((y==2).sum()),background_hours=int((g==0).sum()),
            first_scan=int(t.min()),last_scan=int(t.max()),sha256=digest(dest))
    (INPUT/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary['splits'],indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('data', type=Path)
    prepare(parser.parse_args().data)
