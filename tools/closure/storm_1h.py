"""Offline one-hour storm and county response mixture. Run storm_bench.py for metrics."""
import numpy as np
from scipy.optimize import minimize
from evaluate import F, SEED, train_rows
from storm_inputs import rain_table, history_before_fold
from tiny_1h import forward, objective, split

HYDRO = ['bias','rain','earlier','crest','crest rising','crest falling','guidance',
         'flow','flow rising','rain store','crest store','72h rain','radar forecast',
         'area rain','previous area rain','missing radar','missing 72h']
COUNTY = ['bias','caution','new caution','recent nearby','recent county',
          'near closed','near caution','prior closure days','prior caution days',
          'season','morning','evening','elevation','relief','valley']
START = np.r_[-7., .7,.7,1.,.2,.2,.1,.3,.3, .2,.1,.2,.2,.1,.1,0.,0.,
              -12.,1.,.5,.6,.6,.3,.2,.6,.1, np.zeros(6),
              -6.,.5,.5,.5,.5,.3,.2,.6,.1, np.zeros(6)]
assert len(START)==len(HYDRO)+2*len(COUNTY)


def design(t,z,idx,forecast):
    def x(name):
        return t['X'][idx,F[name]]
    def s(name):
        return z[name][idx]
    def log(a):
        return np.log1p(np.maximum(0,np.nan_to_num(a)))
    r, r3 = x('rain_1h_near'), x('rain_3h_near')
    rise, crest = x('flash_crest_rise'), x('flash_crest_near')
    wet = x('rain_72h')
    hour = (t['hour'][idx]//3600-7)%24
    h = np.column_stack((
        np.ones(len(idx)),log(r),log(r3-r),log(10*crest),log(10*rise),log(-10*rise),
        log(x('flash_ffg_near'))/3,np.nan_to_num(x('gauge_flow'))/4,
        np.nan_to_num(x('gauge_rise'))/4,log(s('rain_store'))/2,
        log(10*s('crest_store'))/2,log(wet)/3,log(forecast*3),
        log(s('area')),log(s('area_prior')),~np.isfinite(r+r3+crest+rise),~np.isfinite(wet)))
    c = np.column_stack((
        np.ones(len(idx)),s('caution'),s('fresh_caution'),log(3*s('recent_local')),
        log(s('recent_county')),log(s('closed_near')),log(s('caution_near')),
        log(s('prior_closed')),log(s('prior_caution')),x('monsoon'),
        (hour>=6)&(hour<11),(hour>=17)&(hour<23),
        (s('height')-800)/500,log(s('relief'))/3,np.arcsinh(s('valley')/3)))
    return h,c


def fit(t,z,stats,rows,rng):
    pick,weight=train_rows(rows,t['y'],rng)
    years=t['year'][pick]
    seasons=set(years.tolist())
    # Cross-fit the rain node. A row's own next-hour rain never sets its input.
    forecast=np.empty(len(pick))
    for yr in seasons:
        mask=years==yr
        forecast[mask]=rain_table(stats,seasons-{yr})[z['rain_bin'][pick[mask]]]
    h,c=design(t,z,pick,forecast)
    result=minimize(objective,START,args=(h,c,t['y'][pick],weight),
                    method='L-BFGS-B',jac=True,options={'maxiter':900,'maxcor':30,'ftol':1e-8})
    if not result.success:
        raise RuntimeError(result.message)
    return result.x,rain_table(stats,seasons)


def predict(t,z,rows,w,table):
    out=np.empty(len(rows))
    for j in range(0,len(rows),65536):
        idx=rows[j:j+65536]
        rain=table[z['rain_bin'][idx]]
        out[j:j+len(idx)] = forward(w,*design(t,z,idx,rain))[0]
    return out


def run(t,z,stats):
    rng=np.random.default_rng(SEED)
    p=np.full(len(t['y']),np.nan)
    for tr,te in split(t['year']):
        # A later training season cannot encode the held-out season in
        # its site counts. Validation rows retain their actual prior state.
        train_z = history_before_fold(t,z,int(t['year'][te[0]]))
        w,table=fit(t,train_z,stats,tr,rng)
        del train_z
        p[te]=predict(t,z,te,w,table)
        print('Scored',t['year'][te[0]],'to',t['year'][te[-1]],flush=True)
    if not np.all((p>=0)&(p<=1)):
        raise ValueError('Invalid probabilities')
    return p,w,table


def calibration(y,p):
    """Smoothed reliability curve from development-only out-of-fold predictions.

    Piecewise linear in log space. Use broad upper bins because extreme events
    are sparse. Enforce monotonicity and damp extrapolation beyond the last bin.
    """
    from sklearn.isotonic import IsotonicRegression
    bins = np.searchsorted([1e-6,1e-5,1e-4,.001,.003,.01,.03],p)
    n = np.bincount(bins)
    keep = n>0
    x = np.bincount(bins,weights=p)[keep]/n[keep]
    hits = np.bincount(bins,weights=y)[keep]
    rates = (hits+.5)/(n[keep]+1)
    fit = IsotonicRegression().fit_transform(x,rates,sample_weight=n[keep])
    return dict(raw=x.tolist(),empirical=fit.tolist(),counts=n[keep].tolist(),
                positives=hits.tolist())


def calibrate(p,curve):
    # A tiny identity component orders ties on the flat tails without
    # changing the fitted probabilities appreciably.
    x = np.log(np.maximum(curve['raw'],1e-15))
    q = np.interp(np.log(np.maximum(p,1e-15)),x,np.log(curve['empirical']))
    return .999999*np.exp(q)+.000001*p
