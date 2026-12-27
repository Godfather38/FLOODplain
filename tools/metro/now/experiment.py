"""Offline research only. Fit and calibration are restricted to the shared RTX 2060 SUPER."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
from prepare import INPUT, digest
from verify import verified
from stage import MANIFEST as EXPECTED_MANIFEST

if digest(INPUT/"manifest.json")!=EXPECTED_MANIFEST:raise ValueError("Unexpected manifest")

MANIFEST=json.loads((INPUT/'manifest.json').read_text())
BUDGETS=(.001,.01)
def read(split,records=None):
    path=INPUT/(split+'.npz')
    if not verified(path,MANIFEST['splits'][split]['sha256']):
        raise ValueError('Input digest mismatch')
    with np.load(path,allow_pickle=False) as d:
        raw=d['x'].astype('f8')
        r,prev,three,k,rise,ffg=raw.T
        topo=d['topo'][d['pin']].astype('f8')
        one=np.ones_like(r)
        h=np.column_stack([one,np.log1p(r),np.log1p(np.maximum(0,three-r)),np.log1p(10*k),
                           np.log1p(10*np.maximum(0,rise)),np.log1p(ffg)/3])
        x=np.column_stack([h,one,topo])
        if not np.isfinite(x).all(): raise ValueError('Nonfinite training data')
        if digest(INPUT/'frozen.json')!=MANIFEST['sha256']['frozen.json']: raise ValueError('Baseline mismatch')
        w=json.loads((INPUT/'frozen.json').read_text())['height']['weights']
        old=np.column_stack([one,np.log1p(r),np.log1p(prev),np.log1p(10*k),topo])@w
        if records is not None:
            from independent import select
            ix,labels=select(records,d['scan'],d['pin'])
            g=d['storm'][ix]
            if len(np.unique(labels[:,0]))!=2 or len(set(g.tolist())-{0})<2:
                raise ValueError('Require both outcomes and multiple independent storm groups per split')
            print('observed',split,'rows',len(ix),'wet groups',len(set(g.tolist())-{0}),
                  'danger rows',int(labels[:,0].sum()),'depth range m',labels[:,1].min(),labels[:,1].max())
            return x[ix],labels[:,0],dict(FLASH=k[ix],road=old[ix]),g
        return x,(d['y']>0).astype('f8'),dict(FLASH=k,road=old),d['storm']

def sigmoid(xp,z):
    return 1/(1+xp.exp(-xp.clip(z,-35,35)))

def forward(xp,x,w):
    g=sigmoid(xp,x[:,:6]@w[:6])
    lo=sigmoid(xp,x[:,6:]@w[6:10])
    hi=sigmoid(xp,x[:,6:]@w[10:])
    return (1-g)*lo+g*hi,g,lo,hi

def gradient(xp,x,y,w):
    p,g,a,b=forward(xp,x,w)
    scale=(p-y)/xp.maximum(p*(1-p),1e-12)/len(y)
    return xp.concatenate([x[:,:6].T@(scale*(b-a)*g*(1-g)),
        x[:,6:].T@(scale*(1-g)*a*(1-a)),x[:,6:].T@(scale*g*b*(1-b))])

def logit(xp,p):
    p=xp.clip(p,1e-10,1-1e-10)
    return xp.log(p)-xp.log1p(-p)

def budget(y,score,n):
    cut=np.partition(score,-n)[-n]
    above=score>cut
    tie=score==cut
    slots=n-int(above.sum())
    hits=float(y[above].sum()+slots*y[tie].mean())
    return dict(flags=n,expected_hits=hits,recall=hits/float(y.sum()),precision=hits/n,
                tied_slots=slots,tied_rows=int(tie.sum()))

def scorecard(y,ranks):
    if not y.sum() or not all(np.isfinite(s).all() for s in ranks.values()): raise ValueError('Invalid evaluation')
    return {key:[budget(y,score,max(1,round(len(y)*f))) for f in BUDGETS] for key,score in ranks.items()}

def split_results(y,ranks,groups,summary):
    # Preserve original global budgets. Attribute expected hits at ties to each storm.
    ids,ix=np.unique(groups,return_inverse=True)
    by_group={str(int(k)):{} for k in ids}
    for key,scores in ranks.items():
        for group in by_group.values():group[key]=[]
        for row in summary[key]:
            n=row['flags']
            cut=np.partition(scores,-n)[-n]
            share=np.where(scores>cut,1.,np.where(scores==cut,row['tied_slots']/row['tied_rows'],0.))
            flags=np.bincount(ix,weights=share)
            hits=np.bincount(ix,weights=share*y)
            for k,f,h in zip(ids,flags,hits):
                by_group[str(int(k))][key].append(dict(flags=float(f),hits=float(h)))
    return by_group

def calibration(y,p):
    edges=np.array([0,.0001,.0005,.001,.005,.01,.05,.1,.5,1.00001])
    bins=[]
    for a,b in zip(edges[:-1],edges[1:]):
        ix=(p>=a)&(p<b)
        if ix.any():bins.append(dict(lower=float(a),n=int(ix.sum()),expected=float(p[ix].mean()),observed=float(y[ix].mean())))
    return dict(brier=float(((p-y)**2).mean()),logloss=float(np.logaddexp(0,logit(np,p)*(1-2*y)).mean()),
                mean=float(p.mean()),rate=float(y.mean()),bins=bins)

def preflight():
    if not shutil.which('nvidia-smi'): raise RuntimeError('nvidia-smi unavailable. No training started.')
    fields='name,memory.free,temperature.gpu,utilization.gpu,driver_version'
    stats=subprocess.check_output(['nvidia-smi','--query-gpu='+fields,'--format=csv,noheader,nounits'],text=True).strip()
    print('nvidia-smi',stats,flush=True)
    if len(stats.splitlines())!=1 or 'RTX 2060 SUPER' not in stats.upper(): raise RuntimeError('Wrong GPU')
    name,free,temp,util,driver=stats.split(',')
    if int(free)<2048 or int(temp)>78 or int(util)>65: raise RuntimeError('Shared GPU busy. Defer.')
    if shutil.disk_usage('.').free<1024**3: raise RuntimeError('Insufficient disk')
    avail=int(next(s.split()[1] for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')))
    if avail<3*1024**2: raise RuntimeError('Insufficient RAM')
    return stats

def fit(cp,x,y):
    # Case-control minibatches keep memory small. Validation corrects the prior.
    rng=np.random.default_rng(2060)
    pos=np.flatnonzero(y)
    neg=np.flatnonzero(y==0)
    w=cp.asarray([-3,.5,.5,1,.2,.2,-4,0,0,0,-1,0,0,0],dtype=cp.float64)
    m=cp.zeros_like(w)
    v=cp.zeros_like(w)
    started=time.monotonic()
    for i in range(1,401):
        idx=np.concatenate([rng.choice(pos,256),rng.choice(neg,3840)])
        bx=cp.asarray(x[idx])
        by=cp.asarray(y[idx])
        grad=gradient(cp,bx,by,w)+.00001*w
        m=.9*m+.1*grad
        v=.999*v+.001*grad**2
        w-=.035*(m/(1-.9**i))/(cp.sqrt(v/(1-.999**i))+1e-8)
        if i==1 or i%100==0:
            cp.cuda.Stream.null.synchronize()
            preflight()
            pred=forward(cp,bx,w)[0]
            loss=cp.logaddexp(0,logit(cp,pred)*(1-2*by)).mean()
            print('step',i,'loss',float(loss),'pid',os.getpid(),'pool_bytes',cp.get_default_memory_pool().total_bytes(),
                  'elapsed_s',round(time.monotonic()-started,3),flush=True)
            if i==1:subprocess.run(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv'],check=True)
        time.sleep(.008)
    if not bool(cp.isfinite(w).all()): raise RuntimeError('Fit failed')
    return w

def predict(cp,x,w):
    parts=[]
    for i in range(0,len(x),32768):
        parts.append(forward(cp,cp.asarray(x[i:i+32768]),w)[0])
    return cp.concatenate(parts)

def recalibrate(cp,p,y):
    z=logit(cp,p)
    design=cp.stack([cp.ones_like(z),z],axis=1)
    beta=cp.asarray([-4.,1.])
    for _ in range(16):
        pred=sigmoid(cp,design@beta)
        information=design.T@(design*(pred*(1-pred))[:,None])+cp.eye(2)*1e-6
        beta-=cp.clip(cp.linalg.solve(information,design.T@(pred-y)),-1,1)
    if not bool(cp.isfinite(beta).all()) or float(beta[1])<=0:raise ValueError('Invalid calibration')
    return beta

def train(source=None):
    device=preflight()
    from independent import observations
    records=observations(source) if source else None
    import cupy as cp
    props=cp.cuda.runtime.getDeviceProperties(0)
    name=props['name']
    if isinstance(name,bytes): name=name.decode()
    if 'RTX 2060 SUPER' not in name.upper():raise RuntimeError('CUDA mismatch')
    cp.get_default_memory_pool().set_limit(size=384*1024**2)
    print('CUDA',cp.cuda.runtime.runtimeGetVersion(),'device',props['name'],'CuPy',cp.__version__,flush=True)
    out=Path('results-hazard' if source else 'results')
    out.mkdir(mode=0o700,exist_ok=False)
    x,y,_,_=read('train',records)
    prior=float(y.mean())
    w=fit(cp,x,y)
    del x,y
    x,y,_,_=read('validation',records)
    p=predict(cp,x,w)
    beta=recalibrate(cp,p,cp.asarray(y))
    cp.cuda.Stream.null.synchronize()
    params=dict(target='observed road hazard' if source else 'fresh county flood caution or closure',device=device,weights=w.get().tolist(),
                calibration=beta.get().tolist(),labels_sha256=digest(Path(source)) if source else None,manifest=digest(INPUT/'manifest.json'),eligible_for_scorecard=False)
    # Freeze before opening the 2026 evaluation partition.
    (out/'candidate.json').write_text(json.dumps(params,indent=2,allow_nan=False))
    preflight()
    x,y,baseline,g=read('test',records)
    p=predict(cp,x,w)
    np.testing.assert_allclose(p[:256].get(),forward(np,x[:256],w.get())[0],rtol=1e-8,atol=1e-12)
    prob=sigmoid(cp,beta[0]+beta[1]*logit(cp,p)).get()
    baseline['candidate']=prob
    overall=scorecard(y,baseline)
    report=dict(equal_budgets=overall,by_group=split_results(y,baseline,g,overall),calibration=calibration(y,prob),
                train_prior_brier=float(((prior-y)**2).mean()),groups=MANIFEST['splits'],
                group_counts={str(int(k)):[int((g==k).sum()),int(y[g==k].sum())] for k in np.unique(g)})
    (out/'heldout.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print('Final GPU allocation pool bytes',cp.get_default_memory_pool().total_bytes(),flush=True)
    print(json.dumps(overall,allow_nan=False),flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['--baselines']:
        _,y,b,_=read('validation')
        print(json.dumps(scorecard(y,b),indent=2))
    elif sys.argv[1:]==['--train']:train()
    elif len(sys.argv)==3 and sys.argv[1]=='--observed':train(sys.argv[2])
    elif len(sys.argv)==1:preflight()
    else:raise SystemExit('Invalid mode')
