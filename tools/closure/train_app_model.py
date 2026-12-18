#!/usr/bin/env python3
"""Train the in-app one-hour closure model on every season and save its trees for the browser.

    python tools/closure/train_app_model.py      # writes public/closure-tree-model.js

Same inputs (dataset.APP_FEATURES) and same tree settings as "boosted trees, app inputs" in
evaluate.py, which is where its held-out scores come from. This script only refits it on all
seasons, 2021 through 2026, and writes the trees out as plain numbers. Needs numpy, scikit-learn.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from dataset import APP_BOX, APP_FEATURES, GAUGES, build
from evaluate import F, SEED, trees

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'public/closure-tree-model.js'
# mrms_points.py products and how each input is made from them (see public/closure-predictor.js).
PRODUCTS = {'rqpe1h': 'RadarOnly_QPE_01H_00.00', 'crest_usf': 'FLASH_CREST_MAXUNITSTREAMFLOW_00.00',
            'qpe_ffg1h': 'FLASH_QPE_FFG01H_00.00'}


def export(m):
    out = []
    for (tree,) in m._predictors:
        n = tree.nodes
        assert not n['is_categorical'].any()
        out.append([[int(r['feature_idx']), float(r['num_threshold']), int(r['missing_go_to_left']),
                     int(r['left']), int(r['right'])] if not r['is_leaf'] else [float(r['value'])] for r in n])
    return out


def main():
    t = build()
    y = t['y']
    rows = np.flatnonzero(t['year'] >= 2021)
    Z = t['X'][:, [F[c] for c in APP_FEATURES]]
    m = trees(Z, y, rows, np.random.default_rng(SEED))
    model = {
        'version': 'closure-trees-1h-' + datetime.now(timezone.utc).strftime('%Y%m%d'),
        'target': 'County reports this barricade point Closed within the next hour',
        'trained': {'seasons': '2021-2026', 'pointHours': int(len(rows)), 'closures': int(y[rows].sum())},
        'features': APP_FEATURES, 'box': APP_BOX, 'gauges': GAUGES, 'products': PRODUCTS,
        'baseline': float(np.ravel(m._baseline_prediction)[0]), 'trees': export(m),
    }
    # The browser walks these trees itself; check that walk against scikit-learn before saving.
    sample = np.random.default_rng(1).choice(rows, 2000, replace=False)
    ours = np.array([walk(model, Z[i]) for i in sample]); theirs = m.predict_proba(Z[sample])[:, 1]
    assert np.abs(ours - theirs).max() < 1e-9, np.abs(ours - theirs).max()
    model['check'] = {'x': [[None if np.isnan(v) else float(v) for v in Z[i]] for i in sample[:5]],
                      'p': [float(v) for v in theirs[:5]]}
    OUT.write_text('// Written by tools/closure/train_app_model.py. Do not edit by hand.\n'
                   'export const CLOSURE_TREE_MODEL = Object.freeze(' + json.dumps(model, separators=(',', ':')) + ');\n')
    print(f"{OUT.name}: {len(model['trees'])} trees, {OUT.stat().st_size // 1024} KB, trained on {model['trained']}")


def walk(model, x):
    z = model['baseline']
    for tree in model['trees']:
        i = 0
        while len(tree[i]) == 5:
            f, cut, nan_left, left, right = tree[i]
            v = float(x[f])
            i = (left if nan_left else right) if np.isnan(v) else (left if v <= cut else right)
        z += tree[i][0]
    return 1 / (1 + np.exp(-z))


if __name__ == '__main__':
    main()
