#!/usr/bin/env python3
"""1-HOUR PREDICTOR (percent chance), route level. Not the scorecard.

How should the percent chances of a route's barricade points combine into one route percent?
Treating them as separate (1 - product of (1 - p)) counts one storm several times, because
neighbouring points close together. This measures how much the other points add:

    route = 1 - (1 - highest p) * (product of (1 - p) over the other points) ** SHARE

SHARE 1 is the old rule, 0 is "just the highest point". SHARE is picked on 2021-2024 only, from
each season's held-out percents, then checked once on 2025-2026 with the shipped weights.
The point model is not refit or changed for the check.

    python tools/closure/route_chance.py /path/to/research/tools/closure

The research checkout is experiment/storm-release-1h (f16bcd3) with the closure-data MRMS files in
its data/ folder, set up as its README says. Writes route_chance.json beside this file.
"""
import json
import sys
from pathlib import Path

import numpy as np

RESEARCH = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(RESEARCH))
import storm_1h as v1  # noqa: E402
from dataset import DATA, build  # noqa: E402
from storm_inputs import features  # noqa: E402

GRID = np.linspace(0, 1, 21)
SIZES = (6, 8, 10)  # nearest-point groups the size of a busy route


def main():
    t = build()
    z, stats = features(t)
    shipped = json.loads((RESEARCH / 'storm_model.json').read_text())
    year, y = t['year'], t['y']
    raw, _, _ = v1.run(t, z, stats)  # each build season predicted by a fit that never saw it
    build_rows = year < 2025
    p = v1.calibrate(raw, v1.calibration(y[build_rows], raw[build_rows]))
    test = np.flatnonzero(~build_rows)
    p[test] = v1.calibrate(v1.predict(t, z, test, np.array(shipped['weights']), np.array(shipped['rainTableMm'])),
                           shipped['calibration'])

    hours, hi = np.unique(t['hour'], return_inverse=True)
    n = len(t['ids'])
    hazard, closed, open_ = np.zeros((len(hours), n)), np.zeros((len(hours), n), bool), np.zeros((len(hours), n), bool)
    hazard[hi, t['point']] = -np.log1p(-p)
    closed[hi, t['point']] = y
    open_[hi, t['point']] = True
    season, week = np.zeros(len(hours), int), np.zeros(len(hours), int)
    season[hi], week[hi] = year, t['day'] // 7
    seasons = {'build 2021-2024': season < 2025, 'locked 2025-2026': season >= 2025}

    xy = np.c_[t['lat'] * 111, t['lon'] * 94]
    near = np.argsort(np.sqrt(((xy[:, None] - xy[None]) ** 2).sum(-1)), 1)
    column = {str(k): i for i, k in enumerate(t['ids'])}
    routes = [np.array([column[m] for m in members if m in column])
              for members in json.loads((DATA / 'route-points.json').read_text()).values()]
    nearby = {k: [near[i, :k] for i in range(0, n, 4)] for k in SIZES}

    def score(groups, mask, share):
        """Expected and reported closure hours, log likelihood by week, and Brier score."""
        by_week, sq, count, expected, seen = np.zeros(week.max() + 1), 0., 0, 0., 0
        for g in groups:
            use = open_[np.ix_(mask, g)].any(1)
            h, hit = hazard[np.ix_(mask, g)][use], closed[np.ix_(mask, g)].any(1)[use]
            top = h.max(1)
            s = top + share * (h.sum(1) - top)
            chance = -np.expm1(-s)
            by_week += np.bincount(week[mask][use], np.where(hit, np.log(np.maximum(chance, 1e-300)), -s), len(by_week))
            sq += ((chance - hit) ** 2).sum(); count += len(hit); expected += chance.sum(); seen += int(hit.sum())
        return dict(expected=expected, reported=seen, log_likelihood=by_week.sum(), brier=sq / count), by_week

    picking = [g for k in SIZES for g in nearby[k]]
    curve = [score(picking, seasons['build 2021-2024'], s)[0]['log_likelihood'] for s in GRID]
    share = float(round(GRID[int(np.argmax(curve))], 2))
    out = dict(share=share, picked_on='2021-2024 held-out seasons, groups of the 6, 8 and 10 nearest points', checks={})
    weeks = {k: np.unique(week[m]) for k, m in seasons.items()}
    for label, mask in seasons.items():
        for name, groups in [('the app\'s routes', routes), *((f'{k} nearest points', g) for k, g in nearby.items())]:
            (old, a), (new, b) = score(groups, mask, 1.), score(groups, mask, share)
            gain = (b - a)[weeks[label]]
            draws = np.random.default_rng(1).choice(gain, (5000, len(gain))).sum(1)
            row = dict(reported=old['reported'], expected_separate=round(old['expected'], 1),
                       expected_new=round(new['expected'], 1), brier_separate=old['brier'], brier_new=new['brier'],
                       log_likelihood_gain=round(float(gain.sum()), 1),
                       gain_95=np.round(np.percentile(draws, [2.5, 97.5]), 1).tolist())
            out['checks'].setdefault(label, {})[name] = row
            print(label, name, row)
    Path(__file__).with_name('route_chance.json').write_text(json.dumps(out, indent=1) + '\n')
    print('share', share)


if __name__ == '__main__':
    main()
