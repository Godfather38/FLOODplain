"""Offline, one hour only. No calls to the live app. See TINY-1H.md."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from threadpoolctl import threadpool_limits

from dataset import APP_FEATURES, build
from evaluate import F, SEED, TEST_YEARS, fit_predict, train_rows

HERE = Path(__file__).resolve().parent
# P(high signal | hydrology), then two P(report | signal state, county context).
# Both branches are latent, not depth estimates. The 1h and 3h rain totals are
# correlated, so separate recent rain from the preceding two hours.
HYDRO = ['bias', 'rain now', 'earlier rain', 'CREST', 'rise', 'fall',
         'rain vs guidance', 'flow', 'flow rise', 'missing radar', 'missing gauges']
CONTEXT = ['bias', 'caution', 'other closures', 'other cautions', 'monsoon']
START = np.array([-7., .7, .7, 1., .2, .2, .1, .3, .3, 0., 0.,
                  -12., 2., 1., .5, 0., -6., 1., .5, .4, 0.])


def design(x):
    """Rows in dataset.APP_FEATURES order. Gauge fields are already log1p."""
    assert APP_FEATURES == ['rain_1h_near', 'rain_3h_near', 'flash_crest_near',
                            'flash_crest_rise', 'flash_ffg_near', 'gauge_flow',
                            'gauge_rise', 'caution_now', 'box_closed_now',
                            'box_caution_now', 'monsoon']
    r, total, crest, delta, ffg, flow, rise, caution, closed, others, summer = x.T
    one = np.ones(len(x))
    def pos(z):
        return np.log1p(np.maximum(0., z))
    h = np.column_stack((one, pos(r), pos(total-r), pos(10*crest),
                         pos(10*delta), pos(-10*delta), pos(ffg)/3, flow/4, rise/4,
                         np.isnan(x[:, :5]).any(1), np.isnan(x[:, 5:7]).any(1)))
    c = np.column_stack((one, caution, pos(closed), pos(others), summer))
    return np.nan_to_num(h, copy=False), c


def forward(w, h, c):
    a, b, d = np.split(w, [len(HYDRO), len(HYDRO)+len(CONTEXT)])
    gate, low, high = expit(h @ a), expit(c @ b), expit(c @ d)
    return (1-gate)*low + gate*high, gate, low, high


def objective(w, h, c, y, weight):
    p, g, low, high = forward(w, h, c)
    p = np.clip(p, 1e-14, 1-1e-14)
    # Unit L2 penalty on slopes only. Exact marginalization, no Monte Carlo noise.
    ridge = w.copy()
    ridge[[0, len(HYDRO), len(HYDRO)+len(CONTEXT)]] = 0
    nll = -weight @ np.where(y, np.log(p), np.log1p(-p)) + .5*(ridge @ ridge)
    err = weight * (p-y) / (p*(1-p))
    grad = np.concatenate([h.T @ (err * (high-low)*g*(1-g)),
                           c.T @ (err * (1-g)*low*(1-low)),
                           c.T @ (err * g*high*(1-high))])
    return nll, grad + ridge


def fit(t, rows, rng):
    pick, weight = train_rows(rows, t['y'], rng)
    h, c = design(t['X'][np.ix_(pick, [F[k] for k in APP_FEATURES])])
    result = minimize(objective, START, args=(h, c, t['y'][pick], weight),
                      method='L-BFGS-B', jac=True, options={'ftol': 1e-9, 'maxiter': 300})
    if not result.success:
        raise RuntimeError(result.message)
    return result.x


def predict(t, rows, w):
    out = np.empty(len(rows))
    for i in range(0, len(rows), 65536):
        idx = rows[i:i+65536]
        x = t['X'][np.ix_(idx, [F[k] for k in APP_FEATURES])]
        out[i:i+len(idx)] = forward(w, *design(x))[0]
    return out


def split(year):
    test = np.isin(year, TEST_YEARS)
    if set(year) != {2021, 2022, 2023, 2024, *TEST_YEARS}:
        raise ValueError('Expected 2021–26 data. Check the MRMS archives.')
    for yr in sorted(set(year[~test])):
        yield np.flatnonzero(~test & (year != yr)), np.flatnonzero(year == yr)
    yield np.flatnonzero(~test), np.flatnonzero(test)


def compare(t, method):
    rng = np.random.default_rng(SEED)
    pred = np.full(len(t['y']), np.nan)
    times = []
    for tr, te in split(t['year']):
        start = perf_counter()
        if method == 'tiny':
            w = fit(t, tr, rng)
            fitted = perf_counter()
            pred[te] = predict(t, te, w)
            times.append(dict(fit_s=fitted-start, predict_s=perf_counter()-fitted))
        else:
            pred[te] = fit_predict('boosted trees, app inputs', t, tr, te, rng)
            times.append(dict(fit_and_predict_s=perf_counter()-start))
        print(method, t['year'][te[0]], times[-1], flush=True)
    assert np.all((0 <= pred) & (pred <= 1))
    return pred, times, w if method == 'tiny' else None


def main():
    from tiny_score import report
    import scipy, sklearn
    start = perf_counter()
    t = build()
    results = dict(data_s=perf_counter()-start, numpy=np.__version__,
                   sklearn=sklearn.__version__, scipy=scipy.__version__,
                   rows=len(t['y']), closures=int(t['y'].sum()), seed=SEED)
    for method in ['tiny', 'trees']:
        with threadpool_limits(limits=1, user_api='blas'), threadpool_limits(
                limits=4, user_api='openmp'):
            pred, times, w = compare(t, method)
            results[method] = dict(timings=times, **report(t, pred))
        if w is not None:
            results['tiny']['weights'] = w.tolist()
    (HERE / 'tiny_results.json').write_text(json.dumps(results, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
