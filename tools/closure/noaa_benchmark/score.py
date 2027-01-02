#!/usr/bin/env python3
"""Scoreboard for the 1-hour predictor: NOAA's tools, the live model, and any new model, on the same
storms, crossings and hours. (The 1-hour predictor is a percent chance of closure. Not the 1-5 scorecard.)

    python score.py            reads data/*.npz and predictions/*.npz, writes results.json and RESULTS.md

To score a model, save predictions/<name>.npz with
    ids    the 526 county point ids, in data/points.npz order
    hours  the sampled hours T, in data/truth.npz order (unix seconds, UTC)
    p      float array [hours, points]: chance of closure in the 60 minutes after T + 6 min, using only what
           was posted by then. 2021-24 values must come from fits that left that season out (they set the
           alarm level). 2025-26 values must come from a model frozen on 2021-24. NaN counts as no alarm.

Rules, the same for every tool:
  * Setting (which variant) and alarm level are picked on 2021-24 only, then used unchanged on 2025-26.
  * Alarm levels are set so each tool flags the same number of barricade-days in 2021-24.
  * Caught: flagged at the last call before the closure. Lead time runs back through unbroken flagged calls.
  * False alarm: a barricade flagged on an Arizona day when the county never closed it. Flagged hours are
    shown too, because a tool can stay on all day and still count one barricade-day.
  * First closures: no other county closure or caution posted anywhere in the area in the 6 hours before the
    call. Models can read the county's own reports and NOAA's tools can't, so this shows what each does cold.
  * Head to head: NOAA's tool gets the alarm level that gives it exactly as many flagged barricade-days on
    2025-26 as the model used. That favours NOAA, since the model keeps the level it picked in advance.
    The same is done with flagged barricade-hours. Against warnings, the model gets the warnings' volume.
  * Uncertainty: 7-day blocks of storms are resampled, because closures in one storm are not separate evidence.
Needs numpy only.
"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
AZ, DAY, LAG = 7*3600, 86400, 360
LABEL = {
    'crest': 'NOAA FLASH, CREST water model', 'sac': 'NOAA FLASH, SAC-SMA water model', 'hp': 'NOAA FLASH, hydrophobic model',
    'ffg1h': 'NOAA FLASH, 1 h rain vs flash flood guidance', 'ffgmax': 'NOAA FLASH, worst rain vs guidance, 1 to 6 h',
    'arimax': 'NOAA FLASH, rain rarity (worst of 30 min to 24 h)', 'rain1h': 'NOAA radar rain, last hour', 'rain3h': 'NOAA radar rain, last 3 hours',
    'blend': 'All NOAA tools blended by us (NOAA does not publish this)', 'hrrr': 'NOAA HRRR forecast rain, next hour', 'nwm': 'NOAA National Water Model, flow in 1 hour',
}
PUBLISHED = [  # settings from published evaluations, used as they stand; see SOURCES.md
    ('crest', 4.25, 'CREST at 4.25 m3/s/km2'), ('sac', 1.5, 'SAC-SMA at 1.5 m3/s/km2'), ('hp', 10.5, 'hydrophobic at 10.5 m3/s/km2'),
    ('ffg1h', 200, '1 h rain at 200% of guidance'), ('arimax', 10, 'rain rarity at 10 years')]


def load():
    t = dict(np.load(HERE/'data/truth.npz')); pt = dict(np.load(HERE/'data/points.npz'))
    assert (t['ids'].astype(str) == pt['ids'].astype(str)).all()
    return t, pt


def trail(x, hours, n):
    """Highest value over this hour and the n-1 before it, where those hours were sampled."""
    out = np.nan_to_num(x).copy()
    for k in range(1, n):
        j = np.clip(np.searchsorted(hours, hours-3600*k), 0, len(hours)-1); ok = hours[j] == hours-3600*k
        out[ok] = np.maximum(out[ok], np.nan_to_num(x[j[ok]]))
    return out


def around(x, near):
    """Highest value over the barricade points inside a radius."""
    return np.stack([x[:, n].max(1) for n in near], 1)


class Area:
    """One area (Metro, his routes, the county): its rows, split into build seasons and scored seasons."""
    def __init__(s, t, points):
        s.points, s.hours = points, t['hours']
        s.ok, s.y = t['eligible'][:, points], t['closes'][:, points]
        az = (t['hours']-AZ); s.day = az//DAY; s.year = az.astype('datetime64[s]').astype('datetime64[Y]').astype(int)+1970
        s.build, s.test = s.year <= 2024, s.year >= 2025
        pos = {p: k for k, p in enumerate(points)}
        s.events = [(pos[p], c, r) for p, c, r in zip(t['closure_point'], t['closure_time'], t['closure_row']) if p in pos]
        s.cold = {(k, r) for (k, c, r), q in zip(s.events, [t['quiet'][r] for k, c, r in s.events]) if q}
        s.real = {(k, s.day[r]) for k, c, r in s.events} | {(k, (c-AZ)//DAY) for k, c, r in s.events}

    def daymax(s, x, sel):
        d, ix = np.unique(s.day[sel], return_inverse=True)
        v = np.where(s.ok[sel], x[sel], -np.inf); out = np.full((len(d), v.shape[1]), -np.inf); np.maximum.at(out, ix, v)
        return d, out

    def level(s, x, sel, budget):
        """Alarm level whose flagged barricade-days come closest to the budget. Zero is never an alarm."""
        v = s.daymax(x, sel)[1].ravel(); v = np.sort(v[v > 0])[::-1]
        if not len(v): return np.inf
        u, first = np.unique(-v, return_index=True); n = np.append(first[1:], len(v))
        return float(-u[np.argmin(abs(n-budget))])

    def count(s, x, cut, sel):
        d, m = s.daymax(x, sel); a, b = np.nonzero(m >= cut); flagged = {(k, d[i]) for i, k in zip(a, b)}
        ev = [(k, c, r) for k, c, r in s.events if sel[r]]; hit = np.array([x[r, k] >= cut for k, c, r in ev], bool); lead = []
        for (k, c, r), h in zip(ev, hit):
            if not h: continue
            q = r
            while q > 0 and s.hours[q]-s.hours[q-1] == 3600 and x[q-1, k] >= cut and s.ok[q-1, k] and r-q < 12: q -= 1
            lead.append((c-s.hours[q]-LAG)/60)
        days = np.array([f[1] for f in flagged]); false = np.array([f[1] for f in flagged if f not in s.real])
        cold = np.array([(k, r) in s.cold for k, c, r in ev], bool)
        return dict(level=float(cut), closures=len(ev), caught=int(hit.sum()), flagged_days=len(flagged), false_days=len(false),
                    flagged_hours=int(((x[sel] >= cut) & s.ok[sel]).sum()), first_closures=int(cold.sum()), first_caught=int((cold & hit).sum()),
                    lead_median_min=float(np.median(lead)) if lead else None,
                    ), hit, np.array([s.day[r] for k, c, r in ev]), false

    def fair(s, x, sel, n, hourly=False):
        """Closures caught when the tool flags exactly n barricade-days (or hours). Ties at the last level share the credit."""
        v = x[sel][s.ok[sel]] if hourly else s.daymax(x, sel)[1].ravel(); v = np.where(v > 0, v, -np.inf); k = np.isfinite(v).sum()
        ev = np.array([x[r, p] for p, c, r in s.events if sel[r]])
        if n >= k: return (ev > 0).astype(float), 0.
        cut = np.partition(v, -n)[-n]; f = (n-(v > cut).sum())/(v == cut).sum()
        return (ev > cut) + f*(ev == cut), float(cut)


def variants(name, t, pt):
    """NOAA's tool as posted, with the looser readings a careful user might try: nearby points, recent hours."""
    d = np.load(HERE/f'data/{name}.npz'); hours = t['hours']; km = pt['km']
    assert (d['hours'] == hours).all()
    if name == 'nwm':   # flow as a multiple of that reach's own high flow in the 2021-24 sample
        yr = (hours-AZ).astype('datetime64[s]').astype('datetime64[Y]').astype(int)+1970
        q = d['q']; high = np.nanquantile(q[yr <= 2024], .995, axis=0); r = np.nan_to_num(q/np.maximum(high, .05)); pos = {f: i for i, f in enumerate(d['feature'])}
        for lab, far in (('nearest reach', 0), ('reaches within 1.5 km', 1.5), ('reaches within 3 km', 3)):
            pick = [[pos[f] for f, x in zip(a, b) if x <= far] or [pos[a[0]]] for a, b in zip(d['near_feature'], d['near_km'])]
            base = np.stack([r[:, p].max(1) for p in pick], 1)
            for n in (1, 3, 6, 12): yield f'{lab}, last {n} run(s)', trail(base, hours, n)
        return
    grids = [(k, d[k]) for k in d.files if k not in ('ids', 'hours')]
    for g, x in grids:
        for n in (1, 3, 6, 12):
            b = trail(x, hours, n); what = {'cell': 'own 1 km cell', 'max3': '3 km box', 'near15km': '15 km box'}[g]
            yield f'{what}, last {n} h', b
            if g == 'max3':
                for r in (5, 10): yield f'barricades within {r} km, last {n} h', around(b, [np.flatnonzero(km[k] <= r) for k in range(len(km))])


def blocks(days_a, w_a, seed=17, n=10000):
    b, ix = np.unique(days_a//7, return_inverse=True); g = np.bincount(ix, weights=w_a)
    s = np.random.default_rng(seed).choice(g, size=(n, len(g))).sum(1)
    return [float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))], int(len(g)), float(g.sum()-g.max())


def pick(job):
    """One NOAA tool: its best setting on 2021-24, judged at all three alarm volumes together."""
    name, budgets = job; t, pt = load(); M = Area(t, np.flatnonzero(pt['metro'])); best = None
    for lab, x in variants(name, t, pt):
        s = sum(M.fair(x[:, M.points], M.build, b)[0].sum() for b in budgets)
        if best is None or s > best[0]: best = (s, lab, x.astype('f4'))
    return name, best[1], best[2]


def logistic(X, y, w, ridge=1.):
    b = np.zeros(X.shape[1]); R = np.eye(len(b))*ridge; R[0, 0] = 0
    for _ in range(40):
        p = 1/(1+np.exp(-np.clip(X@b, -30, 30))); g = X.T@(w*(y-p))-R@b; H = (X*(w*p*(1-p))[:, None]).T@X+R
        step = np.linalg.solve(H, g); b += step
        if abs(step).max() < 1e-6: break
    return b


def blend(fields, A, year):
    """NOAA's own tools and warnings combined into one ranking: the hardest NOAA bar we can build. Each 2021-24
    season is ranked by a fit that left it out; 2025-26 by a fit on 2021-24. Uses no county reports."""
    names = [n for n in fields if not n.startswith('model:')]
    scale = {n: max(1e-6, float(np.quantile(fields[n][A.build][fields[n][A.build] > 0], .9))) for n in names}
    X = np.stack([np.log1p(9*np.nan_to_num(fields[n])/scale[n]) for n in names], 2); H, P, K = X.shape
    X = np.concatenate([np.ones((H, P, 1), 'f4'), X.astype('f4')], 2); out = np.zeros((H, P), 'f4'); rng = np.random.default_rng(17)
    use = np.zeros((H, P), bool); use[:, A.points] = True; ok = np.zeros((H, P), bool); ok[:, A.points] = A.ok
    y = np.zeros((H, P), bool); y[:, A.points] = A.y; keep = y | (rng.random((H, P)) < .1); w = np.where(y, 1., 10.)
    for yr in (2021, 2022, 2023, 2024, 'scored'):
        tr = A.build & (year != yr); te = A.test if yr == 'scored' else year == yr
        m = use & ok & keep & tr[:, None]; b = logistic(X[m].astype(float), y[m].astype(float), w[m]); out[te] = 1/(1+np.exp(-X[te]@b))
    return out


def compare(job):
    """Head to head for one model against every other field, for one alarm volume and area."""
    m, b, a = job; A, x = G['areas'][a], G['fields'][m][:, G['areas'][a].points]; res = {}
    r, hit, day, _ = A.count(x, G['cuts'][m, b], A.test); ev = [(q, k) for k, c, q in A.events if A.test[q]]
    for o in G['fields']:
        if o == m or (o, b) not in G['cuts']: continue
        z = G['fields'][o][:, A.points]; w = A.count(z, G['cuts'][o, b], A.test)[0]; res[o] = {}
        for basis, key in (('same flagged days', 'flagged_days'), ('same flagged hours', 'flagged_hours')):
            if o == 'warnings': mine, other, n = A.fair(x, A.test, max(1, w[key]), basis.endswith('hours'))[0], np.array([z[q, k] >= G['cuts'][o, b] for q, k in ev], float), w[key]
            else: mine, other, n = hit.astype(float), A.fair(z, A.test, max(1, r[key]), basis.endswith('hours'))[0], r[key]
            if not len(ev): continue
            ci, nb, drop = blocks(day, mine-other)
            res[o][basis] = {'model_caught': float(mine.sum()), 'other_caught': float(other.sum()), 'flagged': n, 'gain': float((mine-other).sum()),
                             'interval95': ci, 'seven_day_blocks': nb, 'gain_without_best_block': drop}
    return m, b, a, res


G = {}


def main():
    t, pt = load(); n = len(pt['ids'])
    areas = {'metro': Area(t, np.flatnonzero(pt['metro'])), 'routes': Area(t, np.flatnonzero(pt['route'])), 'county': Area(t, np.arange(n))}
    M = areas['metro']; warn = np.load(HERE/'data/warnings.npz')['inside']
    # A warning in force ranks highest, then one that ended in the last 1, 2 or 3 hours, since washes outlast the rain.
    wfield = np.max([(4-k)*trail(warn, t['hours'], k+1) for k in range(4)], 0).astype('f4')
    v = M.count(warn[:, M.points].astype(float), 1, M.build)[0]['flagged_days']
    budgets = {'NWS warning volume': v, 'half that': v//2, 'double that': 2*v}
    out = {'what': '1-hour predictor: chance the county closes a crossing in the next hour. Not the 1-5 scorecard.',
           'budgets_build_barricade_days': budgets, 'areas': {}, 'tools': {}, 'head_to_head': {}}
    for a, A in areas.items():
        c = np.sort([c for k, c, r in A.events if A.test[r]])
        out['areas'][a] = {'points': len(A.points), 'closures_build': sum(bool(A.build[r]) for k, c_, r in A.events), 'closures_scored': len(c),
            'storms_scored': int(1+(np.diff(c) > DAY).sum()) if len(c) else 0, 'seven_day_blocks_scored': len({(x-AZ)//DAY//7 for x in c}),
            'days_sampled_scored': len(np.unique(A.day[A.test])), 'calls_scored': int(A.ok[A.test].sum())}
    have = [n for n in LABEL if (HERE/f'data/{n}.npz').exists()]; print('NOAA tools with data:', have)
    with Pool(4) as pool: got = pool.map(pick, [(n, list(budgets.values())) for n in have], chunksize=1)
    fields = {n: x for n, lab, x in got}; chosen = {n: lab for n, lab, x in got}
    fields['warnings'], chosen['warnings'] = wfield, 'inside the warning at the call; at the double volume, also for a time after it ends'
    fields['blend'], chosen['blend'] = blend(fields, M, M.year), 'logistic fit of all the tools above'
    for f in sorted((HERE/'predictions').glob('*.npz')):
        d = np.load(f); assert (d['hours'] == t['hours']).all() and (d['ids'].astype(str) == pt['ids'].astype(str)).all(), f
        fields['model:'+f.stem], chosen['model:'+f.stem] = np.nan_to_num(d['p']).astype('f4'), 'as submitted'
    cuts = {}
    for name, x in fields.items():
        row = {'label': LABEL.get(name, 'National Weather Service flash flood warnings' if name == 'warnings' else name[6:]), 'setting': chosen[name]}
        for b, v in budgets.items():
            if name == 'warnings':
                if b == 'half that': continue   # a warning is on or off, so it can't be made stricter
                cut = 4. if b == 'NWS warning volume' else M.level(x[:, M.points], M.build, v)
            else: cut = M.level(x[:, M.points], M.build, v)
            cuts[name, b] = cut
            row[b] = {a: {'build': A.count(x[:, A.points], cut, A.build)[0], 'scored': A.count(x[:, A.points], cut, A.test)[0]} for a, A in areas.items()}
        out['tools'][name] = row
    G.update(fields=fields, areas=areas, cuts=cuts)
    with Pool(4) as pool:
        for m, b, a, res in pool.imap(compare, [(m, b, a) for m in fields if m.startswith('model:') for b in budgets for a in areas]):
            out['head_to_head'].setdefault(m[6:], {}).setdefault(b, {})[a] = res
    out['published_settings'] = []
    for name, cut, lab in PUBLISHED:
        if name not in fields: continue
        x = np.nan_to_num(np.load(HERE/f'data/{name}.npz')['max3'])
        out['published_settings'].append({'tool': name, 'label': lab, **{a: A.count(x[:, A.points], cut, A.test)[0] for a, A in areas.items()}})
    (HERE/'results.json').write_text(json.dumps(out, indent=1))
    report(out)


def report(o):
    L = ['# NOAA scoreboard for the 1-hour predictor', '', 'Chance the county closes a crossing in the next hour. This is not the 1 to 5 scorecard.', '']
    for a, lab in (('metro', 'All of Metro'), ('routes', "The app's own routes"), ('county', 'Whole county')):
        i = o['areas'][a]; L += [f"## {lab}", '', f"{i['closures_scored']} closures at {i['points']} barricades in 2025 and 2026, from {i['storms_scored']} separate storms.", '']
        for b, v in o['budgets_build_barricade_days'].items():
            L += [f"**Alarm level: {b}** ({v:,} flagged Metro barricade-days in 2021 to 2024)", '', '| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |', '|---|---:|---:|---:|---:|---:|']
            rows = [(r['label'], r[b][a]['scored']) for r in o['tools'].values() if b in r]
            for n, s in sorted(rows, key=lambda r: -r[1]['caught']):
                L.append(f"| {n} | {s['caught']} of {s['closures']} | {s['false_days']:,} | {s['flagged_hours']:,} | {'' if s['lead_median_min'] is None else str(round(s['lead_median_min']))+' min'} | {s['first_caught']} of {s['first_closures']} |")
            L.append('')
        for m, h in o['head_to_head'].items():
            L += [f"**{m} against each tool, NWS warning volume**", '', '| Tool | Extra closures, same flagged days | 95% range | Extra closures, same flagged hours | 95% range |', '|---|---:|---:|---:|---:|']
            for n, r in h['NWS warning volume'][a].items():
                d, e = r['same flagged days'], r['same flagged hours']; f = lambda x: f"{x['gain']:+.0f} | {x['interval95'][0]:.0f} to {x['interval95'][1]:.0f}"
                L.append(f"| {o['tools'][n]['label']} | {f(d)} | {f(e)} |")
            L.append('')
    (HERE/'RESULTS.md').write_text('\n'.join(L)+'\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
