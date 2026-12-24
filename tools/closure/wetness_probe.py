"""Paired one-hour wetness ablation using the existing MRMS daily archive.
No change to the original scorer or to any app data.
"""
import json
import numpy as np
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits
import tiny_1h as net
from tiny_1h import (F, APP_FEATURES, HERE, START, SEED, design, forward, objective,
                     build, train_rows, split)
from tiny_score import report


def wet_design(t, rows):
    h, c = design(t['X'][np.ix_(rows, [F[k] for k in APP_FEATURES])])
    rain = t['X'][rows, F['rain_72h']]
    missing = ~np.isfinite(rain) | (rain < 0)
    wet = np.log1p(np.where(missing, 0, rain)) / 3
    return np.column_stack((h, wet, missing)), c


def main():
    # Two extra gate inputs. Keep the original optimizer, likelihood and folds.
    t = build()
    start = np.insert(START, len(net.HYDRO), [0., 0.])
    rng = np.random.default_rng(SEED)
    p = np.zeros(len(t['y']))
    slopes = []
    for tr, te in split(t['year']):
        pick, weight = train_rows(tr, t['y'], rng)
        result = minimize(objective, start, args=(*wet_design(t, pick), t['y'][pick], weight),
                          method='L-BFGS-B', jac=True, options={'ftol': 1e-9, 'maxiter': 1200, 'maxcor': 30})
        if not result.success:
            raise RuntimeError(result.message)
        print(t["year"][te[0]], result.nit, flush=True)
        slopes.append(float(result.x[11]))
        for i in range(0, len(te), 65536):
            rows = te[i:i+65536]
            p[rows] = forward(result.x, *wet_design(t, rows))[0]
    out = dict(wetness_slopes=slopes, **report(t, p))
    (HERE / 'wetness_probe.json').write_text(json.dumps(out, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    with threadpool_limits(limits=1):
        main()
