#!/usr/bin/env python3
"""1-hour predictor benchmark: pack the raw NOAA samples into data/. Usage: prepare.py WORKDIR REPO"""
import csv, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; OUT = HERE/'data'
W, R = Path(sys.argv[1]), Path(sys.argv[2])
FILES = {'crest': None, 'ffg1h': None, 'sac': 'FLASH_SAC_MAXUNITSTREAMFLOW_00.00', 'hp': 'FLASH_HP_MAXUNITSTREAMFLOW_00.00',
         'ffgmax': 'FLASH_QPE_FFGMAX_00.00', 'arimax': 'FLASH_QPE_ARIMAX_00.00'}

def inside(poly, lat, lon):
    x, y = np.array(poly).T; n = len(x); c = np.zeros(len(lat), bool)
    for i in range(n):
        j = i-1; cross = (y[i] > lat) != (y[j] > lat)
        c ^= cross & (lon < (x[j]-x[i])*(lat-y[i])/np.where(y[j] == y[i], 1, y[j]-y[i])+x[i])
    return c

def save(name, **k): np.savez_compressed(OUT/f'{name}.npz', **{a: (b.astype('f4') if b.dtype == float else b) for a, b in k.items()})

def main():
    z = [np.load(f) for f in sorted((W/'data').glob('mrms-hourly-*.npz')) if len(np.load(f)['hours'])]
    ids = z[0]['ids'].astype(str); hours = np.concatenate([a['hours'] for a in z]); o = np.argsort(hours); hours = hours[o]
    info = {c['id']: c for c in json.loads((R/'tools/closure/data/closures.json').read_text())}
    lat = np.array([info[i]['lat'] for i in ids]); lon = np.array([info[i]['lon'] for i in ids])
    metro = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', "import {points} from './public/metro-model.js'; console.log(JSON.stringify(points.filter(p=>!p.city).map(p=>p.id)))"], cwd=R))
    routes = json.loads((R/'tools/closure/data/route-points.json').read_text()); rp = {p for v in routes.values() for p in v}
    km = np.hypot((lat[:, None]-lat[None])*111, (lon[:, None]-lon[None])*94)
    save('points', ids=ids, lat=lat, lon=lon, km=km, metro=np.isin(ids, metro), route=np.isin(ids, list(rp)), location=np.array([str(info[i]['location']) for i in ids]))
    np.save(OUT/'hours.npy', hours); print(len(ids), 'points', np.isin(ids, metro).sum(), 'metro', np.isin(ids, list(rp)).sum(), 'route;', len(hours), 'hours')
    cat = lambda k: np.concatenate([a[k] for a in z])[o]
    save('crest', ids=ids, hours=hours, cell=cat('crest_usf'), max3=cat('crest_usf_max3'))
    save('ffg1h', ids=ids, hours=hours, cell=cat('qpe_ffg1h'), max3=cat('qpe_ffg1h_max3'))
    r = [np.load(f) for f in sorted((W/'data').glob('mrms-radar-*.npz'))]; rh = np.concatenate([a['hours'] for a in r]); q = np.argsort(rh); assert (rh[q] == hours).all()
    for k in ('cell', 'max3'): globals()['R_'+k] = np.concatenate([a['rqpe1h'+('' if k == 'cell' else '_max3')] for a in r])[q]
    save('rain1h', ids=ids, hours=hours, cell=R_cell, max3=R_max3)
    def three(x):
        t = np.nan_to_num(x).copy()
        for n in (1, 2):
            j = np.clip(np.searchsorted(hours, hours-3600*n), 0, len(hours)-1); k = hours[j] == hours-3600*n; t[k] += np.nan_to_num(x[j[k]])
        return t
    save('rain3h', ids=ids, hours=hours, cell=three(R_cell), max3=three(R_max3))
    for name, f in FILES.items():
        if f and (W/f'out/{f}.npz').exists():
            d = np.load(W/f'out/{f}.npz'); assert (d['hours'] == hours).all(); save(name, ids=ids, hours=hours, cell=d['cell'], max3=d['max3'])
    if (W/'out/hrrr.npz').exists():
        d = np.load(W/'out/hrrr.npz'); assert (d['hours'] == hours).all(); save('hrrr', ids=ids, hours=hours, cell=d['cell'], near15km=d['near15km'])
    d = np.load(W/'out/nwm.npz'); near = json.load(open(W/'data/nwm_near.json'))['near']; assert (d['hours'] == hours).all()
    save('nwm', hours=hours, feature=d['feature'], q=d['q'], near_feature=np.array([[a[0] for a in n] for n in near]), near_km=np.array([[a[1] for a in n] for n in near]))
    ts = lambda s: datetime.strptime(s, '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc).timestamp()
    call = hours+360; I = np.zeros((len(hours), len(ids)), bool); used = off = 0
    for w in csv.DictReader(open(HERE/'fetch/nws_warnings.csv')):
        if (w['year'], w['eventid']) == ('2021', '61'): continue   # office-wide, cancelled after 4 minutes: an error
        m = inside([tuple(map(float, p.split())) for p in w['polygon'].split(';')], lat, lon)
        if not m.any(): continue
        a, b = ts(w['issue_utc']), ts(w['expire_utc']); on = (call >= a) & (call < b); used += 1; I |= on[:, None] & m[None]
        off += not (((hours//3600*3600 >= a-3600) & (hours <= b)).any())
    save('warnings', ids=ids, hours=hours, inside=I); print(used, 'warnings over a county barricade,', off, 'of them outside the sampled days')
    if (W/'out/live_model.npz').exists():
        d = np.load(W/'out/live_model.npz'); assert (d['hours'] == hours).all(); np.savez_compressed(HERE/'predictions/live model (47 weights).npz', ids=ids, hours=hours, p=d['p'])
main()
