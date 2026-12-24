"""Record held-back date groups and hashes. Never score these samples."""
import hashlib,json
from datetime import datetime,timedelta
import numpy as np
from release_data import DATA,OUT,AZ,BEGIN_RESERVE,STOP

def inventory():
    file=DATA/'mrms-hourly-2026.npz'
    hours=np.load(file)['hours']
    dates=sorted({datetime.fromtimestamp(int(h),AZ).date() for h in hours if h>=BEGIN_RESERVE})
    blocks=[]
    for day in dates:
        if not blocks or day>blocks[-1][-1]+timedelta(days=3):
            blocks.append([])
        blocks[-1].append(day)
    files=[DATA/'history.json',DATA/'closures.json',*sorted(DATA.glob('mrms-*-2026.npz'))]
    assert np.all(np.load(OUT/'forecast.npz')['hours']<STOP)
    return dict(date_basis='Arizona local issue dates. Archive groups only, not verified distinct storms.',
                blocks=[[str(day) for day in b] for b in blocks],legacy_label_only=['2020-07-01','2020-08-31'],
                first_forward_date='2026-12-24',sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files})

if __name__=='__main__':
    (OUT/'reserve.json').write_text(json.dumps(inventory(),indent=2)+'\n')
