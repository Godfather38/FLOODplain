"""Benchmark at preset thresholds and equal budgets. No writes under public/."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
from threadpoolctl import threadpool_limits
from dataset import build
from evaluate import TEST_YEARS, F
from storm_inputs import features
from storm_1h import run, HYDRO, COUNTY, calibration, calibrate
from tiny_1h import compare
from tiny_score import report

HERE = Path(__file__).resolve().parent


def fixed_budget(key,y,p,budget):
    """Select exactly budget distinct point-days, in expectation over tied scores.
    Require the positive hour itself to exceed the cut or win its tie; another
    high score on the same day does not retroactively predict the positive hour.
    """
    _, ix = np.unique(key,return_inverse=True)
    top = np.full(ix.max()+1,-np.inf)
    np.maximum.at(top,ix,p)
    cut = np.partition(top,-budget)[-budget]
    frac = (budget - np.sum(top>cut))/np.sum(top==cut)
    mass = (top>cut).astype(float) + frac*(top==cut)
    assert abs(mass.sum()-budget)<1e-6
    hit = (p[y]>cut).astype(float) + frac*(p[y]==cut)
    return dict(days=budget,expected_hits=float(hit.sum()),threshold=float(cut),
                false_days=float(budget-mass[np.unique(ix[y])].sum()),
                ties=int(np.sum(top==cut)),tie_fraction=float(frac))


def paired_blocks(day,y,a,b):
    """Sensitivity to individual seven-day blocks, thresholds held fixed."""
    _,idx = np.unique(day[y]//7,return_inverse=True)
    net = np.bincount(idx,weights=a[y].astype(int)-b[y].astype(int))
    sample = np.random.default_rng(17).choice(net,size=(10000,len(net)))
    return dict(blocks=len(net),extra=int((a & ~b & y).sum()),
                lost=int((b & ~a & y).sum()),net=int(net.sum()),
                interval95=np.percentile(sample.sum(1),[2.5,97.5]).tolist())


def shared(t,storm,trees,tree_cut):
    test=np.isin(t['year'],TEST_YEARS)
    y=t['y'][test]
    key=(t['day']*len(t['ids'])+t['point'])[test]
    alarms=[p[test]>=tree_cut for p in (storm,trees)]
    out=dict(tree_cut=tree_cut,paired=paired_blocks(t['day'][test],y,*alarms))
    for name,a in zip(('storm','trees'),alarms):
        out[name]=dict(hits=int((y&a).sum()),
            false_days=len(np.setdiff1d(key[a],key[y])),days=len(np.unique(key[a])))
    return out


def summarize(t,predictions):
    hold = np.isin(t['year'],TEST_YEARS)
    key = (t['day']*len(t['ids'])+t['point'])[hold]
    y = t['y'][hold]
    out = {}
    alarms = {}
    for name,p in predictions.items():
        cut = float(np.median(p[~hold & t['y']]))
        scores = p[hold]
        alarms[name] = scores>=cut
        if name!='FLASH':
            row = report(t,p)
            del row['budget']
        else:
            closed = np.unique(key[y])
            days = np.unique(key[alarms[name]])
            row = dict(cut=cut,county=dict(hits=int((alarms[name]&y).sum()),closures=int(y.sum()),
                false_days=len(np.setdiff1d(days,closed)),alarm_days=len(days),
                ap=float(average_precision_score(y,scores)),auc=float(roc_auc_score(y,scores))))
        row['budgets'] = [fixed_budget(key,y,scores,k) for k in (1000,5000,10000)]
        out[name]=row
    out['paired_vs_trees'] = paired_blocks(t['day'][hold],y,alarms['storm'],alarms['trees'])
    a,b = [predictions[k][hold] >= out[k]['budgets'][-1]['threshold']
           for k in ('storm','trees')]
    out['paired_10000_including_ties'] = paired_blocks(t['day'][hold],y,a,b)
    out['shared_tree_cut']=shared(t,predictions['storm'],predictions['trees'],out['trees']['cut'])
    return out


def export(w,table,cut,curve):
    return dict(target='County Closed within 60 min',trained='2021-2024',testCut=cut,
                hydro=HYDRO,context=COUNTY,calibration=curve,weights=w.tolist(),rainTableMm=table.tolist())


def main():
    start=perf_counter()
    t=build()
    z,stats=features(t)
    ready=perf_counter()
    p,w,table=run(t,z,stats)
    dev=~np.isin(t['year'],TEST_YEARS)
    curve=calibration(t['y'][dev],p[dev])
    original=dict(expected=float(p[~dev].sum()),brier=float(np.mean((p[~dev]-t['y'][~dev])**2)))
    p=calibrate(p,curve)
    done=perf_counter()
    base,_,_=compare(t,'trees')
    scores=summarize(t,dict(storm=p,trees=base,FLASH=np.nan_to_num(t['X'][:,F['flash_crest_near']])))
    scores['uncalibrated']=original
    scores['seconds']=dict(prepare=ready-start,storm_folds=done-ready)
    for file,obj in [('storm_results.json',scores),
                     ('storm_model.json',export(w,table,scores['storm']['cut'],curve))]:
        (HERE/file).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'),threadpool_limits(limits=4,user_api='openmp'):
        main()
