"""Cross-check the as-of join via intervals, without reading predictions."""
import json
import numpy as np
from prepare import reports, INPUT, digest, H
from verify import verified


def audit(source):
    summary=json.loads((INPUT/'manifest.json').read_text())
    if digest(source/'history.json')!=summary['sha256']['history.json']:
        raise ValueError('Unexpected history source')
    pins=[p['id'] for p in json.loads((INPUT/'points.json').read_text()) if not p['city'] and p.get('profile')]
    events=reports(source)
    result={}
    for split,expected in summary['splits'].items():
        file=INPUT/(split+'.npz')
        if not verified(file,expected['sha256']):raise ValueError('Unexpected split')
        with np.load(file) as data:
            scan,pin,y=data['scan'],data['pin'],data['y']
        issue=scan+900
        # Stable pin ordering preserves increasing issue time within each crossing.
        order=np.argsort(pin,kind='stable')
        offsets=np.searchsorted(pin[order],np.arange(len(pins)+1))
        rebuilt=np.zeros(len(y),dtype='i1')
        represented=0
        for j,key in enumerate(pins):
            rows=order[offsets[j]:offsets[j+1]]
            hours=issue[rows]
            if (np.diff(hours)<=0).any():raise ValueError('Duplicate pin-hour')
            starts={}
            for start,state in events.get(key,[]):
                starts[start]=max(state,starts.get(start,-1))
            times=sorted(starts)
            for i,at in enumerate(times):
                state=starts[at]
                if state==0:continue
                a=hours.searchsorted(at)
                end=hours.searchsorted(times[i+1]) if i+1<len(times) else len(rows)
                b=min(end,hours.searchsorted(at+3*H,side='right'))
                if end>b or (b>a and state<0):raise ValueError('Ambiguous or stale row')
                if b>a:
                    rebuilt[rows[a:b]]=state
                    represented+=1
        if not np.array_equal(rebuilt,y):raise ValueError('Label mismatch')
        result[split]=dict(positive_hours=int((y>0).sum()),caution_hours=int((y==1).sum()),
            closure_hours=int((y==2).sum()),pins_with_notice=len(np.unique(pin[y>0])),
            represented_notice_updates=represented,unmatched_rows=0)
    return result


if __name__=='__main__':
    from pathlib import Path
    import sys
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
