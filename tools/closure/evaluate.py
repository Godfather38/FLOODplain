#!/usr/bin/env python3
"""Score every one-hour closure model the same way, on storms it never saw.

    python tools/closure/evaluate.py            # writes tools/closure/results.json

The split is by storm season, never by row: neighbouring hours of one storm are near copies
of each other, so a random row split lets a model "see" the test storm in training and look
far better than it is. Seasons 2020-2024 are for building and choosing (each one held out in
turn); 2025 and 2026 are locked and only scored at the end.

Every model gets the same rows, the same closures to find and the same scoring:
  Brier (lower is better) and its skill over always guessing the training rate,
  average precision (how well the real closures rank above everything else),
  and, at the alarm level each model picked on the build seasons, hits, misses and false alarms.
Needs numpy and scikit-learn.
"""
import json, sys
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from dataset import APP_FEATURES, DATA, FEATURES, build

HERE = Path(__file__).resolve().parent
TEST_YEARS = (2025, 2026)
SEED = 7
F = {f: i for i, f in enumerate(FEATURES)}
NO_FLASH = [f for f in FEATURES if not f.startswith('flash')]
PHYSICAL = [f for f in FEATURES if not f.startswith(('county', 'caution', 'box'))]

# Saved production weights (public/closure-status-model.js)
SAVED = json.loads((HERE.parents[1] / 'public/closure-status-model.js').read_text().split('freeze(', 1)[1].rsplit(');', 1)[0])


def train_rows(idx, y, rng, keep_neg=0.1):
    """All closures plus a tenth of the rest, weighted back up, so trees train in minutes."""
    neg = idx[~y[idx]]
    pick = np.concatenate([idx[y[idx]], rng.choice(neg, int(len(neg) * keep_neg), replace=False)])
    w = np.where(y[pick], 1.0, 1 / keep_neg)
    return pick, w


def point_history(point, day, y, idx, n_points):
    """How many days each point was reported closed, counted only from training rows."""
    sel = idx[y[idx]]
    pairs = np.unique(np.stack([point[sel], day[sel]], 1), axis=0)
    return np.bincount(pairs[:, 0], minlength=n_points).astype(np.float32)


def fit_predict(name, t, tr, te, rng):
    X, y = t['X'], t['y']
    if name == 'always the training rate':
        return np.full(len(te), y[tr].mean())
    if name.startswith('rain rule') or name.startswith('FLASH rule'):
        col = {'rain rule (3 h)': 'rain_3h_near', 'rain rule (1 h)': 'rain_1h_near',
               'FLASH rule (CREST flow)': 'flash_crest_near', 'FLASH rule (rain / guidance)': 'flash_ffg_near'}[name]
        x = np.nan_to_num(X[:, F[col]])
        if t.get('raw_scores'):
            return x[te]
        cuts = np.unique(np.quantile(x[tr][x[tr] > 0], np.linspace(0, .999, 200))) if (x[tr] > 0).any() else [1]
        best = max(cuts, key=lambda c: csi(y[tr], x[tr] >= c))
        above, below = y[tr][x[tr] >= best].mean(), y[tr][x[tr] < best].mean()
        return np.where(x[te] >= best, above, below)
    if name == 'saved gauge model (live now)':
        g = X[:, [F['gauge_flow'], F['gauge_rise']]]
        z = SAVED['intercept'] + sum((g[:, i] - SAVED['mean'][i]) / SAVED['scale'][i] * SAVED['coef'][i] for i in range(2))
        p = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        return np.where(np.isnan(p), y[tr].mean(), p)[te]
    if name == 'gauge logistic, refit':
        g = np.nan_to_num(X[:, [F['gauge_flow'], F['gauge_rise']]])
        pick, w = train_rows(tr, y, rng)
        m = LogisticRegression(max_iter=1000).fit(g[pick], y[pick], sample_weight=w)
        return m.predict_proba(g[te])[:, 1]
    if name == 'boosted trees, app inputs':
        Z = X[:, [F[c] for c in APP_FEATURES]]
        return trees(Z, y, tr, rng).predict_proba(Z[te])[:, 1]
    cols = {'boosted trees, all inputs': FEATURES, 'boosted trees, no FLASH': NO_FLASH,
            'boosted trees, weather and gauges only': PHYSICAL}[name]
    hist = point_history(t['point'], t['day'], y, tr, len(t['ids']))
    Z = np.column_stack([X[:, [F[c] for c in cols]], hist[t['point']]])
    return trees(Z, y, tr, rng).predict_proba(Z[te])[:, 1]


def trees(Z, y, tr, rng):
    """The one boosted-tree setting every tree model here uses, the app's included."""
    pick, w = train_rows(tr, y, rng)
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=300, min_samples_leaf=200,
                                          l2_regularization=1.0, random_state=SEED).fit(Z[pick], y[pick], sample_weight=w)


def csi(y, alarm):
    hit = (y & alarm).sum(); miss = (y & ~alarm).sum(); fa = (~y & alarm).sum()
    return hit / max(1, hit + miss + fa)


def score(y, p, cut, base):
    alarm = p >= cut
    hit = int((y & alarm).sum()); miss = int((y & ~alarm).sum()); fa = int((~y & alarm).sum())
    b = brier_score_loss(y, p); b0 = brier_score_loss(y, np.full(len(y), base))
    return {'rows': int(len(y)), 'closures': int(y.sum()), 'brier': b, 'brier_skill': 1 - b / b0,
            'avg_precision': float(average_precision_score(y, p)), 'roc_auc': float(roc_auc_score(y, p)),
            'alarm_level': float(cut), 'hits': hit, 'misses': miss, 'false_alarms': fa,
            'csi': hit / max(1, hit + miss + fa)}


MODELS = ['always the training rate', 'rain rule (1 h)', 'rain rule (3 h)', 'FLASH rule (CREST flow)',
          'FLASH rule (rain / guidance)', 'saved gauge model (live now)', 'gauge logistic, refit',
          'boosted trees, weather and gauges only', 'boosted trees, no FLASH', 'boosted trees, all inputs',
          'boosted trees, app inputs']


def best_cut(y, p):
    cuts = np.unique(np.quantile(p, np.linspace(0.9, 0.99999, 300)))
    return float(max(cuts, key=lambda c: csi(y, p >= c)))


def main():
    t = build()
    y, year = t['y'], t['year']
    rng = np.random.default_rng(SEED)
    dev_years = sorted(set(year) - set(TEST_YEARS))
    dev = np.flatnonzero(~np.isin(year, TEST_YEARS)); test = np.flatnonzero(np.isin(year, TEST_YEARS))
    print(f'{len(y):,} point-hours, {int(y.sum())} closure reports within the hour; '
          f'build seasons {dev_years}: {int(y[dev].sum())}, locked {list(TEST_YEARS)}: {int(y[test].sum())}', file=sys.stderr)
    results = {'rows': int(len(y)), 'closures': int(y.sum()), 'features': FEATURES, 'models': {}}
    if '--practical-only' in sys.argv:   # keep the earlier model table, redo only the practical check
        results = json.loads((HERE / 'results.json').read_text())
    for name in ([] if '--practical-only' in sys.argv else MODELS):
        # 1. Each build season held out in turn; alarm level picked from those held-out guesses.
        oof = np.zeros(len(dev))
        for yr in dev_years:
            te = np.flatnonzero(year[dev] == yr); tr = np.flatnonzero(year[dev] != yr)
            oof[te] = fit_predict(name, t, dev[tr], dev[te], rng)
        cut = best_cut(y[dev], oof)
        # 2. Train on every build season, score once on the locked seasons.
        p = fit_predict(name, t, dev, test, rng)
        results['models'][name] = {'build_seasons': score(y[dev], oof, cut, y[dev].mean()),
                                   'locked_seasons': score(y[test], p, cut, y[dev].mean())}
        r = results['models'][name]['locked_seasons']
        print(f"{name:42s} brier skill {r['brier_skill']:+.3f}  AP {r['avg_precision']:.3f}  "
              f"hits {r['hits']:4d} misses {r['misses']:4d} false alarms {r['false_alarms']:6d}", file=sys.stderr)
    # The leak, shown: the same trees scored on a random row split of the build seasons.
    if '--practical-only' in sys.argv:
        results['practical'] = practical(t, rng)
        results['routes'] = routes(t, rng)
        (HERE / 'results.json').write_text(json.dumps(results, indent=1))
        return
    perm = rng.permutation(dev); half = len(perm) // 5
    p = fit_predict('boosted trees, all inputs', t, perm[half:], perm[:half], rng)
    results['random_row_split_demo'] = score(y[perm[:half]], p, best_cut(y[perm[:half]], p), y[perm[half:]].mean())
    print('random row split (leaky):', {k: round(v, 3) for k, v in results['random_row_split_demo'].items() if isinstance(v, float)}, file=sys.stderr)
    results['practical'] = practical(t, rng)
    results['routes'] = routes(t, rng)
    (HERE / 'results.json').write_text(json.dumps(results, indent=1))


# Tucson metro box, the part of the county the app's routes run through.
METRO = (32.18, 32.56, -111.50, -110.98)
PRACTICAL = ['rain rule (3 h)', 'FLASH rule (CREST flow)', 'saved gauge model (live now)', 'boosted trees, all inputs',
             'boosted trees, app inputs']


def practical(t, rng, catch=0.5):
    """The question a driver cares about: if the app warns early enough to catch about half
    of the closures it saw in the build seasons, how many locked-season closures does it warn
    about ahead of time, and how many point-days does it warn about that never close?
    Rules are scored on their raw value, not refit, so the alarm level is just a threshold."""
    year = t['year']; dev = np.flatnonzero(~np.isin(year, TEST_YEARS)); test = np.flatnonzero(np.isin(year, TEST_YEARS))
    lat, lon = t['lat'][t['point']], t['lon'][t['point']]
    metro = (lat >= METRO[0]) & (lat <= METRO[1]) & (lon >= METRO[2]) & (lon <= METRO[3])
    out = {}
    for label, target in (('within 1 h', t['y']), ('within 3 h', t['y3'])):
        tt = dict(t, y=target, raw_scores=True)
        for name in PRACTICAL:
            oof = np.zeros(len(dev))
            for yr in sorted(set(year[dev])):
                te = np.flatnonzero(year[dev] == yr); tr = np.flatnonzero(year[dev] != yr)
                oof[te] = fit_predict(name, tt, dev[tr], dev[te], rng)
            cut = float(np.quantile(oof[target[dev]], 1 - catch))
            p = fit_predict(name, tt, dev, test, rng)
            row = {}
            for area, mask in (('county', np.ones(len(test), bool)), ('metro', metro[test])):
                yt, alarm = target[test][mask], p[mask] >= cut
                pt, dy = t['point'][test][mask], t['day'][test][mask]
                closed_pd = set(zip(pt[yt], dy[yt]))
                alarm_pd = set(zip(pt[alarm], dy[alarm]))
                row[area] = {'closures': int(yt.sum()), 'warned': int((yt & alarm).sum()),
                             'alarm_point_days': len(alarm_pd), 'alarm_point_days_no_closure': len(alarm_pd - closed_pd),
                             'closure_point_days': len(closed_pd), 'avg_precision': float(average_precision_score(yt, p[mask])),
                             'roc_auc': float(roc_auc_score(yt, p[mask]))}
            out.setdefault(label, {})[name] = {'alarm_level': cut, **row}
            c, m_ = row['county'], row['metro']
            print(f"{label} {name:34s} county warned {c['warned']}/{c['closures']} false point-days {c['alarm_point_days_no_closure']} "
                  f"AUC {c['roc_auc']:.3f} | metro warned {m_['warned']}/{m_['closures']} false point-days {m_['alarm_point_days_no_closure']} AUC {m_['roc_auc']:.3f}",
                  file=sys.stderr)
    return out


ROUTE_MODELS = ['boosted trees, app inputs', 'saved gauge model (live now)', 'FLASH rule (CREST flow)', 'rain rule (3 h)']


def route_hours(t, rows, p, route_ids, combine):
    """One row per route and hour: the route's figure from its open points, and whether any
    of them was reported Closed within the hour. Probabilities combine as 1 - prod(1 - p),
    as the app does; raw rule values take the most of the route's points."""
    ids = np.array([str(i) for i in t['ids']])
    out = []
    for route, members in route_ids.items():
        on = np.isin(ids[t['point'][rows]], [str(m) for m in members])
        if not on.any():
            continue
        r = rows[on]; hrs, inv = np.unique(t['hour'][r], return_inverse=True)
        if combine == 'prob':
            keep = np.zeros(len(hrs)); np.add.at(keep, inv, np.log1p(-np.clip(p[on], 0, 1 - 1e-12)))
            score = 1 - np.exp(keep)
        else:
            score = np.full(len(hrs), -np.inf); np.maximum.at(score, inv, p[on])
        hit = np.zeros(len(hrs), bool); np.logical_or.at(hit, inv, t['y'][r])
        day = np.zeros(len(hrs), np.int64); day[inv] = t['day'][r]
        out.append((route, hrs, day, score, hit))
    return out


def routes(t, rng, catch=0.5):
    """Scored per route, as a driver reads the app. Alarm level: the one that catches about half
    the route closure-hours in the build seasons (each season held out in turn), then applied once
    to the locked 2025-2026 seasons. Also: the figure the app shows against what happened."""
    route_ids = json.loads((DATA / 'route-points.json').read_text())
    year = t['year']; dev = np.flatnonzero(~np.isin(year, TEST_YEARS)); test = np.flatnonzero(np.isin(year, TEST_YEARS))
    tt = dict(t, raw_scores=True)
    out = {}
    for name in ROUTE_MODELS:
        combine = 'max' if 'rule' in name else 'prob'
        oof = np.zeros(len(dev))
        for yr in sorted(set(year[dev])):
            te = np.flatnonzero(year[dev] == yr); tr = np.flatnonzero(year[dev] != yr)
            oof[te] = fit_predict(name, tt, dev[tr], dev[te], rng)
        dv = route_hours(t, dev, oof, route_ids, combine)
        ds, dh = np.concatenate([d[3] for d in dv]), np.concatenate([d[4] for d in dv])
        cut = float(np.quantile(ds[dh], 1 - catch))
        p = fit_predict(name, tt, dev, test, rng)
        ts = route_hours(t, test, p, route_ids, combine)
        score_, hit = np.concatenate([d[3] for d in ts]), np.concatenate([d[4] for d in ts])
        alarm_days, closed_days = set(), set()
        for route, hrs, day, sc, h in ts:
            alarm_days |= {(route, d) for d in day[sc >= cut]}; closed_days |= {(route, d) for d in day[h]}
        row = {'alarm_level': cut, 'route_hours': int(len(hit)), 'closure_hours': int(hit.sum()), 'warned': int((hit & (score_ >= cut)).sum()),
               'alarm_route_days': len(alarm_days), 'alarm_route_days_no_closure': len(alarm_days - closed_days),
               'closure_route_days': len(closed_days), 'roc_auc': float(roc_auc_score(hit, score_)),
               'avg_precision': float(average_precision_score(hit, score_))}
        if combine == 'prob':   # the shown figure against what happened, in bands
            bands = [0, .01, .05, .2, 1.01]
            row['calibration'] = [{'shown': f'{lo:.0%}-{hi:.0%}', 'route_hours': int(((score_ >= lo) & (score_ < hi)).sum()),
                                   'mean_shown': float(score_[(score_ >= lo) & (score_ < hi)].mean()) if ((score_ >= lo) & (score_ < hi)).any() else None,
                                   'closed': float(hit[(score_ >= lo) & (score_ < hi)].mean()) if ((score_ >= lo) & (score_ < hi)).any() else None}
                                  for lo, hi in zip(bands, bands[1:])]
        out[name] = row
        print(f"routes {name:34s} warned {row['warned']}/{row['closure_hours']} route-hours, alarm route-days {row['alarm_route_days']} "
              f"({row['alarm_route_days_no_closure']} with no closure), AUC {row['roc_auc']:.3f}", file=sys.stderr)
    return out


if __name__ == '__main__':
    main()
