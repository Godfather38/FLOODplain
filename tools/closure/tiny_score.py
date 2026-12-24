"""One-hour closure benchmark. Reuse the app bench's threshold and route rules."""
import json
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
from dataset import DATA
from evaluate import TEST_YEARS, METRO, route_hours


def metrics(y, pred, key, cut, base):
    alarm = pred >= cut
    warned = np.unique(key[alarm])
    actual = np.unique(key[y])
    brier = np.mean((pred-y)**2)
    return dict(rows=len(y), closures=int(y.sum()), hits=int((y & alarm).sum()),
                false_days=int(len(np.setdiff1d(warned, actual))), alarm_days=len(warned),
                expected_reports=float(pred.sum()), brier=float(brier),
                brier_skill=float(1-brier/np.mean((base-y)**2)),
                ap=float(average_precision_score(y, pred)), auc=float(roc_auc_score(y, pred)))


def report(t, p):
    year, y, pt = t['year'], t['y'], t['point']
    hold = np.isin(year, TEST_YEARS)
    base = y[~hold].mean()
    cut = float(np.median(p[~hold & y]))
    s, n, west, east = METRO
    lat, lon = t['lat'][pt], t['lon'][pt]
    metro = (s <= lat) & (lat <= n) & (west <= lon) & (lon <= east)
    key = t['day']*len(t['ids']) + pt
    out = dict(cut=cut)
    for label, mask in [('county', hold), ('metro', hold & metro),
                        ('2025', year == 2025), ('2026', year == 2026)]:
        out[label] = metrics(y[mask], p[mask], key[mask], cut, base)
    # For equal alert budgets, rank days by peak score. Descriptive only:
    # cannot pick tomorrow's top days in advance. Include all ties at boundary.
    _, inv = np.unique(key[hold], return_inverse=True)
    peaks = np.zeros(inv.max()+1)
    np.maximum.at(peaks, inv, p[hold])
    out['budget'] = {}
    for budget in (1000, 5000, 10000):
        threshold = np.partition(peaks, -budget)[-budget]
        selected = peaks >= threshold
        out['budget'][str(budget)] = dict(days=int(selected.sum()),
            hits=int((y[hold] & (p[hold] >= threshold)).sum()),
            false_days=int(selected.sum() - len(np.unique(inv[y[hold] & selected[inv]]))))
    routes = json.loads((DATA / 'route-points.json').read_text())
    def route_rows(mask):
        rows = np.flatnonzero(mask)
        parts = route_hours(t, rows, p[rows], routes, 'prob')
        return [np.concatenate([a[i] if i != 2 else a[i]*len(routes)+k
                                for k, a in enumerate(parts)]) for i in (4, 3, 2)]
    dy, dp, _ = route_rows(~hold)
    route_cut = float(np.median(dp[dy]))
    out['routes'] = dict(cut=route_cut, **metrics(*route_rows(hold), route_cut, dy.mean()))
    print(out['county'], flush=True)
    return out
