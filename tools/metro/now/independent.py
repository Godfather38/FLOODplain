"""Join audited road observations by pin and time. No inference from missing reports."""
import csv, json
from pathlib import Path
import numpy as np
from prepare import INPUT

def observations(path):
    if not Path(path).is_file():
        raise ValueError('Independent road observations missing. No depth or hazard fit.')
    points=json.loads((INPUT/'points.json').read_text())
    index={p['id']:i for i,p in enumerate(p for p in points if not p['city'] and p.get('profile'))}
    out={}
    sources=set()
    with open(path,newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['source_kind'] not in ('road_sensor','field_survey') or not row['record_id'].strip():
                raise ValueError('Require traceable direct observations')
            identity=row['record_id'].strip()
            if identity in sources:raise ValueError('Duplicate observation ID')
            sources.add(identity)
            if row['verified_at_road']!='1' or row['danger_observed'] not in ('0','1'):
                raise ValueError('Ambiguous road label')
            depth=float(row['water_over_pavement_m'])
            if not np.isfinite(depth) or depth<0:raise ValueError('Invalid depth')
            t=int(row['observed_unix_s'])
            scan=((t-900+1800)//3600)*3600
            if abs(t-scan-900)>300:raise ValueError('More than five minutes from issue')
            key=scan*1000+index[row['point_id']]
            if key in out:raise ValueError('Resolve duplicate observation')
            out[key]=(int(row['danger_observed']),depth)
    if not out:raise ValueError('Empty observation file')
    return out

def select(records,scan,pin):
    keys=scan*1000+pin
    sorted_ids=np.array(sorted(records),dtype='i8')
    ix=np.searchsorted(keys,sorted_ids)
    found=ix<len(keys)
    found[found]&=keys[ix[found]]==sorted_ids[found]
    return ix[found],np.array([records[k] for k in sorted_ids[found]],dtype='f8').reshape(-1,2)
