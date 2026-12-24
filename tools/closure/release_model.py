"""Weather gate with two conditional county response probabilities."""
import numpy as np
from scipy.optimize import minimize
from evaluate import train_rows
from storm_inputs import rain_table
from tiny_1h import forward,objective
import storm_1h as v1

HYDRO=v1.HYDRO+['HRRR point','HRRR area','moisture availability','1h tips','6h tips',
                'extra flow','extra rise','missing HRRR','missing rain gauges','missing extra flow']
COUNTY=v1.COUNTY+['nearby new closures','nearby new cautions','repeat closure','night']
START=np.r_[v1.START[:17],np.zeros(10),v1.START[17:32],np.zeros(4),v1.START[32:],np.zeros(4)]
assert len(START)==len(HYDRO)+2*len(COUNTY)


def design(t,z,idx,rain):
    h,c=v1.design(t,z,idx,rain)
    def val(key):
        return z[key][idx]
    def log(key):
        return np.log1p(np.maximum(0,np.nan_to_num(val(key))))
    hour=(t['hour'][idx]//3600-7)%24
    return (np.column_stack((h,log('qpf'),log('area_qpf'),np.nan_to_num(val('mstav'))/100,
                              log('rain_gauge'),log('rain_gauge6'),log('stream')/4,log('stream_rise')/4,
                              ~np.isfinite(val('qpf')+val('mstav')),~np.isfinite(val('rain_gauge')),
                              ~np.isfinite(val('stream')))),
            np.column_stack((c,np.log1p(6*val('burst_closed')),np.log1p(6*val('burst_caution')),
                             val('prior_closed')>0,hour<6)))


def fit(t,z,stats,rows,rng):
    pick,weight=train_rows(rows,t['y'],rng)
    years=t['year'][pick]
    seasons=set(years.tolist())
    assert max(seasons)<=2024
    rain=np.empty(len(pick))
    for yr in seasons:
        mask=years==yr
        rain[mask]=rain_table(stats,seasons-{yr})[z['rain_bin'][pick[mask]]]
    h,c=design(t,z,pick,rain)
    result=minimize(objective,START,args=(h,c,t['y'][pick],weight),method='L-BFGS-B',
                    jac=True,options={'maxiter':900,'maxcor':30,'ftol':1e-8})
    if not result.success: raise RuntimeError(result.message)
    return result.x,rain_table(stats,seasons)


def predict(t,z,rows,w,table):
    out=np.empty(len(rows))
    for j in range(0,len(rows),65536):
        idx=rows[j:j+65536]
        rain=table[z['rain_bin'][idx]]
        out[j:j+len(idx)]=forward(w,*design(t,z,idx,rain))[0]
    if not np.all((out>=0)&(out<=1)):raise ValueError('Bad probabilities')
    return out
