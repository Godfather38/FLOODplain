"""Download only the Arizona HRRR Zarr tile for each included day."""
from concurrent.futures import ThreadPoolExecutor
import subprocess, datetime as dt
from pathlib import Path
import numpy as np
from dataset import DATA,AZ

def dates():
    return sorted({dt.datetime.fromtimestamp(int(h),AZ).date()
              for file in DATA.glob('mrms-hourly-*.npz')
              for h in np.load(file)['hours'] if 2021<=dt.datetime.fromtimestamp(int(h),AZ).year
              and dt.datetime.fromtimestamp(int(h),AZ).date()<dt.date(2026,10,8)})

def fetch(day):
    stamp=day.strftime('%Y%m%d')
    dest=DATA/'hrrr'/stamp
    if dest.exists():return True
    key='surface/APCP_1hr_acc_fcst'
    url=f'https://hrrrzarr.s3.amazonaws.com/sfc/{stamp}/{stamp}_00z_fcst.zarr/{key}/{key}/0.2.3'
    q=subprocess.run(['curl','-fsS','--retry','1','--max-time','40',url],capture_output=True)
    if q.returncode or len(q.stdout)<16 or q.stdout[3] not in (2,4):
        print(stamp,'unavailable',q.stderr[:110],flush=True)
        return False
    dest.write_bytes(q.stdout)
    return True

if __name__=='__main__':
    (DATA/'hrrr').mkdir(exist_ok=True)
    ds=dates()
    print('Requested',len(ds),flush=True)
    rng=np.random.default_rng(9)
    rng.shuffle(ds)
    with ThreadPoolExecutor(16) as pool:
        print('Retrieved',sum(pool.map(fetch,ds)))
