#!/usr/bin/env python3
"""1-hour predictor benchmark: what happened. (Not the 1-5 scorecard.)

One row per sampled hour T and county barricade point. Every call is made at T + 6 minutes, because
NOAA posts the FLASH file for T about 5 minutes after T and the radar file about 3 minutes after.
  eligible[h, p]  the point existed and was not already closed at the call
  closes[h, p]    the county closed it for flooding in the 60 minutes after the call
Writes data/truth.npz. Usage: truth.py <tools/closure/data> <hours.npy>
"""
import json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
LAG, HOUR = 360, 3600
FLOOD = ('Flooding', 'Ponding Area (Hazard)', 'Ponding Area Hazard')
closed = lambda s: (s or '').lower().startswith(('closed', 'road closed'))


def main(src, hours_file):
    src = Path(src); hours = np.load(hours_file)
    ids = np.load(HERE/'data/points.npz')['ids'].astype(str)
    info = {c['id']: c for c in json.loads((src/'closures.json').read_text())}
    ev = {i: [] for i in ids}
    for h in json.loads((src/'history.json').read_text()):
        if h['event'] in FLOOD and h['time'] and h['parent'] in ev:
            ev[h['parent']].append((h['time']/1000, max(h['time'], h['created'] or 0)/1000, closed(h['status'])))
    call = hours + LAG
    eligible = np.zeros((len(hours), len(ids)), bool); closes = np.zeros_like(eligible)
    ctime, cpoint, crow, skipped = [], [], [], {'outside sampled hours': 0, 'point added that hour': 0, 'posted before the call': 0}
    for k, i in enumerate(ids):
        ok = hours >= (info[i]['created'] or 0)/1000
        if ev[i]:
            for col in (0, 1):      # by the county's stated time, and by when the record was posted
                e = sorted((x[col], x[2]) for x in ev[i]); t = np.array([x[0] for x in e]); c = np.array([x[1] for x in e])
                j = np.searchsorted(t, call, side='right')-1
                ok &= ~((j >= 0) & c[np.clip(j, 0, None)])
            was = False
            for t, _, c in sorted(ev[i]):
                if c and not was and t >= hours[0]:
                    r = np.searchsorted(call, t, side='left')-1
                    if r < 0 or t-call[r] > HOUR: skipped['outside sampled hours'] += 1
                    elif hours[r] < (info[i]['created'] or 0)/1000: skipped['point added that hour'] += 1
                    elif not ok[r]: skipped['posted before the call'] += 1
                    elif not closes[r, k]: closes[r, k] = True; ctime.append(t); cpoint.append(k); crow.append(r)
                was = c
        eligible[:, k] = ok
    # quiet: no closure or caution posted anywhere in the county in the 6 hours before the call
    post = np.sort([max(h['time'], h['created'] or 0)/1000 for h in json.loads((src/'history.json').read_text())
                    if h['event'] in FLOOD and h['time'] and h['parent'] in ev and not (h['status'] or '').lower().startswith('open')])
    j = np.searchsorted(post, call, side='right')-1; quiet = call-post[np.clip(j, 0, None)] > 6*HOUR
    np.savez_compressed(HERE/'data/truth.npz', quiet=quiet, ids=ids, hours=hours, eligible=eligible, closes=closes,
                        closure_time=np.array(ctime), closure_point=np.array(cpoint), closure_row=np.array(crow))
    print(len(ctime), 'closures to call;', skipped)


if __name__ == '__main__':
    main(*sys.argv[1:3])
