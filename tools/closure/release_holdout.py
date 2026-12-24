"""Physically isolate the 24 reserved 2026 dates. No model imports or scores."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib,json,shutil
from unittest.mock import patch
import numpy as np
import acquire_alert as alert
import acquire_flow as flow
from acquire_hrrr import fetch
from acquire_soil import fetch_soil
import release_data as rd
from release_data import OUT,DATA,BEGIN_RESERVE,AZ
from release_reserve import inventory


def package():
    seal=inventory()
    if json.loads((OUT/'reserve.json').read_text())!=seal:raise ValueError('Source inventory changed')
    folder=DATA/'reserve'
    for kind in ('tips','newflow'):
        (folder/kind).mkdir(exist_ok=True,parents=True)
    shutil.copyfile(DATA/'tips'/'stations.json',folder/'tips'/'stations.json')
    dates=[date.fromisoformat(d) for b in seal['blocks'] for d in b]
    with ThreadPoolExecutor(5) as pool:
        todo=[pool.submit(fun,d) for fun in [fetch,fetch_soil] for d in dates]
        for task in todo: task.result()
    with patch.object(alert,'DATA',folder),patch.object(flow,'DATA',folder),ThreadPoolExecutor(5) as pool:
        todo=[pool.submit(alert.fetch,(s,2026),'12/15/2026') for s in alert.SITES]
        todo.extend(pool.submit(flow.download,(s,2026),'2026-12-16') for s in flow.SITES)
        for task in todo:task.result()
    result={}
    for kind in ('hourly','radar','daily'):
        with np.load(DATA/f'mrms-{kind}-2026.npz') as src:
            select=src['hours']>=BEGIN_RESERVE
            for key in src.files:
                result[kind+'_'+key]=src[key] if key=='ids' else src[key][select]
    h=result['hourly_hours']
    assert len(h)==24*len(dates) and np.array_equal(h,result['radar_hours'])
    assert h.max()<int(rd.datetime(2026,12,15,tzinfo=AZ).timestamp())
    items={r['id']:r for r in json.loads((DATA/'closures.json').read_text())}
    loc=np.array([(items[k]['lat'],items[k]['lon']) for k in result['hourly_ids']])
    result.update(rd.weather(h,*loc.T))
    with patch.object(rd,'DATA',folder),patch.object(rd,'STOP',int(h.max()+3600)):
        stations,counts=rd.add_sensors(h)
    result.update(stations)
    p=OUT/'reserved_inputs.npz'
    np.savez_compressed(p,**result)
    meta=dict(hours=len(h),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
              station_counts={k:len(v) for k,v in counts.items()},days_with_forecast=int(
                  np.isfinite(result['qpf']).any(1).sum()//24))
    (OUT/'reserved_inputs.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(meta)

if __name__=='__main__':package()
