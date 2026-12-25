"""Replay the frozen 1-hour predictor on county pins shown in Metro.
Pass the tools/closure directory from the original research revision with its data.
Run from the current repository root. Output is JSON. No fitting or cutoff tuning.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from dataset import build
from storm_inputs import features
from storm_1h import predict, calibrate
from evaluate import F

js="""import {STORM} from './public/storm-model.js';
import {points} from './public/metro-model.js';
console.log(JSON.stringify([STORM,points.filter(p=>!p.city).map(p=>p.id)]));"""
model, pins=json.loads(subprocess.check_output(['node','--input-type=module','-e',js]))
t=build()
z,_=features(t)
idx=np.flatnonzero(np.isin(t['year'],[2025,2026]))
pred=calibrate(predict(t,z,idx,np.array(model['weights']),np.array(model['rainTableMm'])),model['calibration'])
crest=t['X'][idx,F['flash_crest_near']]
year=t['year'][idx]
point=t['point'][idx]
target=t['y'][idx]
mapped=np.isin(t['ids'],pins)[point]
assert np.isfinite(pred).all()

def check(mask):
    # Match flags one crossing-hour at a time. Split FLASH ties uniformly.
    y=target[mask]
    hit=pred[mask]>=model['testCut']
    n=int(hit.sum())
    ref=crest[mask]
    cut=np.partition(ref,-n)[-n]
    above=ref>cut
    tied=ref==cut
    slots=n-int(above.sum())
    hits=int((above&y).sum())
    ties=int((tied&y).sum())
    return dict(pins=len(np.unique(point[mask])),hours=len(y),reports=int(y.sum()),
        flags=n,model_hits=int((y&hit).sum()),model_false_flags=int((~y&hit).sum()),
        flash_expected_hits=hits+slots*ties/int(tied.sum()),flash_above_hits=hits,
        flash_tied_hits=ties,flash_tied_hours=int(tied.sum()),flash_slots=slots,flash_cut=float(cut))
paired=mapped&np.isfinite(crest)
print(json.dumps(dict(test_cut=model['testCut'],excluded_missing_crest=int((mapped&~paired).sum()),
    excluded_reports=int(target[mapped&~paired].sum()),combined=check(paired),
    by_year={str(y):check(paired&(year==y)) for y in [2025,2026]}),indent=2))
