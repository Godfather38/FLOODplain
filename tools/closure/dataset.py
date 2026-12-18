#!/usr/bin/env python3
"""Build the one-hour closure table: one row per barricade point per hour, while the point
isn't already closed, with the answer "did the county report it Closed within the next hour?"

Inputs (tools/closure/data/): history.json and closures.json and usgs-*.csv.gz from
fetch_labels.py, and the MRMS samples (mrms-hourly-YYYY.npz, mrms-daily-YYYY.npz) from the
closure-mrms workflow, which closure-publish copies to the closure-data branch. Everything here is known at the hour the row is issued:
nothing from after it goes into a feature. Needs numpy.
"""
import csv, gzip, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np

AZ = timezone(timedelta(hours=-7))
DATA = Path(__file__).resolve().parent / 'data'
FLOOD = ('Flooding', 'Ponding Area (Hazard)', 'Ponding Area Hazard')
HOUR = 3600
GAUGES = {  # public/config.js USGS_SITES
    '09486500': (32.3507, -111.0959), '09486520': (32.4716, -111.3020), '09486055': (32.3028, -111.0114),
    '09486350': (32.3362, -111.0421), '09487000': (32.0757, -111.3387), '09482500': (32.2212, -110.9818),
}
FEATURES = [
    'rain_1h', 'rain_1h_near', 'rain_prev_1h_near', 'rain_3h_near', 'rain_72h',
    'flash_crest', 'flash_crest_near', 'flash_crest_rise', 'flash_ffg_near',
    'gauge_flow', 'gauge_rise',
    'caution_now', 'county_closed_now', 'county_caution_now', 'monsoon',
    'box_closed_now', 'box_caution_now',
]
# The app only reads county points inside public/config.js CLOSURE_BOUNDS (west, south, east, north),
# so the in-app model counts other closed and caution points inside that box. Keep in step.
APP_BOX = (-111.31426, 32.224, -110.97614, 32.46369)
# The inputs the app can compute live from MRMS, USGS and the county list: no 72-hour rain,
# no county-wide counts and no per-point history (a new barricade would have none).
APP_FEATURES = ['rain_1h_near', 'rain_3h_near', 'flash_crest_near', 'flash_crest_rise', 'flash_ffg_near',
                'gauge_flow', 'gauge_rise', 'caution_now', 'box_closed_now', 'box_caution_now', 'monsoon']


def status_class(s):
    s = (s or '').lower()
    return 2 if s.startswith(('closed', 'road closed')) else 1 if s.startswith(('proceed', 'road open with')) else 0


def load_mrms():
    hourly = sorted(DATA.glob('mrms-hourly-*.npz'))
    daily = sorted(DATA.glob('mrms-daily-*.npz'))
    if not hourly:
        raise SystemExit('No MRMS samples in tools/closure/data: download the closure-mrms artifacts there first')
    parts = [z for z in map(np.load, hourly) if len(z['hours'])]
    ids = parts[0]['ids']
    hours = np.concatenate([p['hours'] for p in parts])
    cols = {k: np.concatenate([p[k] for p in parts]) for k in parts[0].files if k not in ('ids', 'hours')}
    dparts = [z for z in map(np.load, daily) if len(z['hours'])]
    dhours = np.concatenate([p['hours'] for p in dparts])
    dcols = {k: np.concatenate([p[k] for p in dparts]) for k in dparts[0].files if k not in ('ids', 'hours')}
    for p in parts + dparts:
        assert (p['ids'] == ids).all()
    order = np.argsort(hours)
    hours, cols = hours[order], {k: v[order] for k, v in cols.items()}
    # Radar-only hourly rain posts within minutes, so it is the rain the app can read live; it
    # replaces the gauge-corrected MultiSensor rain (posted about 15 minutes after the hour).
    radar = [z for z in map(np.load, sorted(DATA.glob('mrms-radar-*.npz'))) if len(z['hours'])]
    if radar:
        rh = np.concatenate([z['hours'] for z in radar]); pos = {h: i for i, h in enumerate(rh)}
        for z in radar:
            assert (z['ids'] == ids).all()
        idx = np.array([pos.get(h, -1) for h in hours])
        for k in ('rqpe1h', 'rqpe1h_max3'):
            v = np.concatenate([z[k] for z in radar])
            cols[k.replace('rqpe1h', 'qpe1h')] = np.where(idx[:, None] >= 0, v[np.clip(idx, 0, None)], np.nan)
        print(f'rain: radar-only for {(idx >= 0).sum()} of {len(hours)} hours', file=sys.stderr)
    return ids, hours, cols, dhours, dcols


def usgs(site):
    with gzip.open(DATA / f'usgs-{site}.csv.gz', 'rt') as f:
        rows = list(csv.reader(f))[1:]
    a = np.array(rows, dtype=float)
    return a[:, 0] / 1000, a[:, 1]


def gauge_inputs(t, flow_t, flow_q):
    """Same rules as public/closure-predictor.js: the last reading at or before the hour
    (no more than 2 h old) and the last reading at least 1 h before that (no more than 2 h)."""
    i = np.searchsorted(flow_t, t, side='right') - 1
    ok = i >= 0
    latest_t = np.where(ok, flow_t[np.clip(i, 0, None)], np.nan)
    ok &= t - latest_t <= 2 * HOUR
    j = np.searchsorted(flow_t, latest_t - HOUR, side='right') - 1
    ok &= j >= 0
    prev_t = np.where(j >= 0, flow_t[np.clip(j, 0, None)], np.nan)
    ok &= latest_t - prev_t <= 2 * HOUR
    q = np.where(ok, flow_q[np.clip(i, 0, None)], np.nan)
    rate = np.where(ok, (q - flow_q[np.clip(j, 0, None)]) / ((latest_t - prev_t) / HOUR), np.nan)
    return q, rate


def build():
    history = json.loads((DATA / 'history.json').read_text())
    closures = {c['id']: c for c in json.loads((DATA / 'closures.json').read_text())}
    ids, hours, m, dhours, d = load_mrms()
    H, P = len(hours), len(ids)

    # Each point's flooding status over time, from its change log.
    changes = {}
    for h in history:
        if h['event'] in FLOOD and h['time'] and h['parent'] in closures:
            changes.setdefault(h['parent'], []).append((h['time'] / 1000, status_class(h['status'])))
    state = np.zeros((H, P), np.int8)            # status in effect at the hour
    closes = np.zeros((H, P), bool)              # a Closed report in the next hour
    closes3 = np.zeros((H, P), bool)             # ... or in the next three hours
    created = np.array([(closures[i]['created'] or 0) / 1000 for i in ids])
    for k, pid in enumerate(ids):
        ch = sorted(changes.get(pid, []))
        if not ch:
            continue
        times = np.array([c[0] for c in ch]); cls = np.array([c[1] for c in ch])
        i = np.searchsorted(times, hours, side='right') - 1
        state[:, k] = np.where(i >= 0, cls[np.clip(i, 0, None)], 0)
        closed_times = times[cls == 2]
        a = np.searchsorted(closed_times, hours, side='right')
        b = np.searchsorted(closed_times, hours + HOUR, side='right')
        closes[:, k] = b > a
        closes3[:, k] = np.searchsorted(closed_times, hours + 3 * HOUR, side='right') > a

    # Rain over the last 3 hours, and the hour before, by looking up the earlier rows.
    pos = {h: i for i, h in enumerate(hours)}
    def back(col, n):
        idx = np.array([pos.get(h - n * HOUR, -1) for h in hours])
        out = np.where(idx[:, None] >= 0, col[np.clip(idx, 0, None)], np.nan)
        return out
    prev1 = back(m['qpe1h_max3'], 1)
    rain3 = m['qpe1h_max3'] + prev1 + back(m['qpe1h_max3'], 2)
    crest_rise = m['crest_usf_max3'] - back(m['crest_usf_max3'], 1)
    day_idx = np.searchsorted(dhours, hours, side='right') - 1   # that Arizona day's midnight
    rain72 = d['qpe72h_max3'][np.clip(day_idx, 0, None)]

    # Two nearest USGS gauges to each point: highest flow and highest rise of the pair.
    lat = np.array([closures[i]['lat'] for i in ids]); lon = np.array([closures[i]['lon'] for i in ids])
    sites = list(GAUGES)
    dist = np.array([np.hypot((lat - GAUGES[s][0]) * 111, (lon - GAUGES[s][1]) * 94) for s in sites])
    near = np.argsort(dist, axis=0)[:2]
    per_site = {s: gauge_inputs(hours.astype(float), *usgs(s)) for s in sites}
    flow = np.full((H, P), np.nan); rise = np.full((H, P), np.nan)
    for k in range(P):
        f = np.stack([per_site[sites[g]][0] for g in near[:, k]]); r = np.stack([per_site[sites[g]][1] for g in near[:, k]])
        flow[:, k] = np.where(np.isnan(f).all(0), np.nan, np.nanmax(np.where(np.isnan(f), -1, f), 0))
        rise[:, k] = np.where(np.isnan(r).all(0), np.nan, np.nanmax(np.where(np.isnan(r), -1e9, r), 0))

    county_closed = (state == 2).sum(1, keepdims=True) * np.ones((1, P))
    county_caution = (state == 1).sum(1, keepdims=True) * np.ones((1, P))
    inbox = (lon >= APP_BOX[0]) & (lon <= APP_BOX[2]) & (lat >= APP_BOX[1]) & (lat <= APP_BOX[3])
    box_closed = ((state == 2) & inbox).sum(1, keepdims=True) - ((state == 2) & inbox)
    box_caution = ((state == 1) & inbox).sum(1, keepdims=True) - ((state == 1) & inbox)
    month = np.array([datetime.fromtimestamp(h, AZ).month for h in hours])
    feats = {
        'rain_1h': m['qpe1h'], 'rain_1h_near': m['qpe1h_max3'], 'rain_prev_1h_near': prev1,
        'rain_3h_near': rain3, 'rain_72h': rain72,
        'flash_crest': m['crest_usf'], 'flash_crest_near': m['crest_usf_max3'], 'flash_crest_rise': crest_rise,
        'flash_ffg_near': m['qpe_ffg1h_max3'],
        'gauge_flow': np.log1p(flow), 'gauge_rise': np.log1p(np.maximum(0, rise)),
        'caution_now': (state == 1).astype(float), 'county_closed_now': county_closed - (state == 2),
        'county_caution_now': county_caution - (state == 1),
        'box_closed_now': box_closed.astype(float), 'box_caution_now': box_caution.astype(float), 'monsoon': np.repeat(((month >= 6) & (month <= 10))[:, None], P, 1).astype(float),
    }
    # Rows: the point exists and isn't already closed.
    keep = (state != 2) & (hours[:, None] >= created[None, :])
    hh, pp = np.nonzero(keep)
    X = np.stack([feats[f][hh, pp] for f in FEATURES], 1).astype(np.float32)
    y = closes[hh, pp]
    day = np.array([datetime.fromtimestamp(h, AZ).date().toordinal() for h in hours])[hh]
    year = np.array([datetime.fromtimestamp(h, AZ).year for h in hours])[hh]
    raw = {'flow': flow[hh, pp], 'rise': rise[hh, pp]}
    return {'X': X, 'y': y, 'y3': closes3[hh, pp], 'hour': hours[hh], 'point': pp, 'day': day, 'year': year,
            'ids': ids, 'lat': lat, 'lon': lon, 'raw': raw}


if __name__ == '__main__':
    t = build()
    print(len(t['y']), 'rows', int(t['y'].sum()), 'closures within the hour')
