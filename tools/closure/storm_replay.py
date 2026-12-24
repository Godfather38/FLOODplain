"""Replay a historical hour using the exported model, without fitting anything."""
import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from dataset import build, AZ
from evaluate import F
from storm_inputs import features
from storm_1h import predict, calibrate

HERE = Path(__file__).resolve().parent


def replay(t,z,model,stamp):
    idx = np.flatnonzero(t['hour']==stamp)
    if not len(idx):
        raise ValueError('Hour not sampled. See plan_hours.py for archive coverage.')
    table = np.array(model['rainTableMm'])
    raw = predict(t,z,idx,np.array(model['weights']),table)
    p = calibrate(raw,model['calibration'])
    result = []
    for i in np.argsort(-p):
        j=idx[i]
        inputs=dict(hour=int(stamp))
        for name in ['rain_1h_near','rain_prev_1h_near','rain_3h_near','rain_72h',
                     'flash_crest_near','flash_crest_rise','flash_ffg_near',
                     'gauge_flow','gauge_rise','monsoon']:
            inputs[name]=float(t['X'][j,F[name]])
        inputs.update({k:float(v[j]) for k,v in z.items() if k!='rain_bin'})
        result.append(dict(point=str(t['ids'][t['point'][j]]),closureNext60=float(p[i]),
                           rainNext60Mm=float(table[z['rain_bin'][j]]),
                           reportWithinHour=bool(t['y'][j]),
                           inputs={k:v if np.isfinite(v) else None for k,v in inputs.items()}))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('hour',help='Arizona local YYYY-MM-DDTHH:00')
    args=parser.parse_args()
    dt=datetime.strptime(args.hour,'%Y-%m-%dT%H:00').replace(tzinfo=AZ)
    model=json.loads((HERE/'storm_model.json').read_text())
    with threadpool_limits(limits=1):
        t=build()
        z,_=features(t)
        print(json.dumps(replay(t,z,model,int(dt.timestamp())),allow_nan=False,indent=1))
