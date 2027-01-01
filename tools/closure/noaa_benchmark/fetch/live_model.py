"""Replay the live 1-hour predictor (47 weights, public/storm-model.js) on every sampled hour.
2025-26: the frozen weights. 2021-24: refit without the season being scored, only to set alarm levels."""
import sys, json, numpy as np
sys.path.insert(0, sys.argv[1])   # tools/closure of commit f16bcd3, with its data and requirements
from dataset import build
from storm_inputs import features
from storm_1h import run, predict, calibration, calibrate
t = build(); z, stats = features(t)
raw, w, table = run(t, z, stats)
m = json.load(open(sys.argv[1]+'/storm_model.json')); te = t['year'] >= 2025
frozen = predict(t, z, np.flatnonzero(te), np.array(m['weights']), np.array(m['rainTableMm']))
print('refit vs frozen on 2025-26, max abs', abs(raw[te]-frozen).max(), 'corr', np.corrcoef(raw[te], frozen)[0,1])
raw[te] = frozen; p = calibrate(raw, m['calibration'])
y = t['y']; print('check: hits at 0.0008185 on 2025-26:', int((p[te & y] >= 0.0008185309980277522).sum()), 'of', int(y[te].sum()))
hours = np.unique(t['hour']); P = np.full((len(hours), len(t['ids'])), np.nan, 'f4')
P[np.searchsorted(hours, t['hour']), t['point']] = p
np.savez_compressed(sys.argv[2], ids=t['ids'], hours=hours, p=P)
