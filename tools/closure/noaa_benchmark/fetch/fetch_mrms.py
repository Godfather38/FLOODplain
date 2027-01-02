"""1-hour predictor benchmark: sample MRMS / FLASH grids at the county points, the same two numbers as
tools/closure/mrms_points.py (own cell, and the highest in 3x3).
WORK=dir REPO=checkout python fetch_mrms.py PRODUCT[,PRODUCT] OUTDIR"""
import gzip, json, os, sys, urllib.request, time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from grib import mrms
D = Path(os.environ['WORK'])/'data'   # closure-data branch files (mrms-*.npz) go here
ref = np.load(D/'mrms-hourly-2025.npz'); ids = ref['ids']
pts = {c['id']: c for c in json.loads((Path(os.environ['REPO'])/'tools/closure/data/closures.json').read_text())}
I = np.array([round((54.995-pts[i]['lat'])/.01) for i in ids]); J = np.array([round((pts[i]['lon']%360-230.005)/.01) for i in ids])
r0, r1, c0, c1 = I.min()-1, I.max()+1, J.min()-1, J.max()+1
def one(a):
    prod, h = a; s = datetime.fromtimestamp(h, timezone.utc)
    u = f'https://noaa-mrms-pds.s3.amazonaws.com/CONUS/{prod}/{s:%Y%m%d}/MRMS_{prod}_{s:%Y%m%d-%H%M%S}.grib2.gz'
    for k in range(4):
        try:
            with urllib.request.urlopen(u, timeout=60) as r: raw = gzip.decompress(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception: pass
        time.sleep(1+k)
    else: return 'fail'
    v = mrms(raw, r0, r1, c0, c1); v[v < 0] = np.nan
    i, j = I-r0, J-c0
    win = np.stack([v[i+a, j+b] for a in (-1,0,1) for b in (-1,0,1)])
    with np.errstate(all='ignore'):
        import warnings; warnings.simplefilter('ignore')
        return v[i, j].astype('f4'), np.nanmax(win, 0).astype('f4')
if __name__ == '__main__':
    hours = np.unique(np.concatenate([np.load(f)['hours'] for f in sorted(D.glob('mrms-hourly-*.npz'))]))
    for prod in sys.argv[1].split(','):
        # Hours with no radar rain (0.25 mm) at any county point in the last 24 h are set to 0, not downloaded:
        # all these products are built from recent rain, and 0 can only help NOAA's false-alarm count.
        z = [np.load(f) for f in sorted(D.glob('mrms-radar-*.npz')) if 'ids' in np.load(f).files]
        RH = np.concatenate([a['hours'] for a in z]); wetH = np.sort(RH[np.nanmax(np.nan_to_num(np.concatenate([a['rqpe1h_max3'] for a in z])), 1) >= .25])
        allh = hours; k = np.searchsorted(wetH, allh, side='right')-1
        wet = (k >= 0) & (allh - wetH[np.clip(k, 0, None)] <= 86400); hours = allh[wet]
        t = time.time()
        with ProcessPoolExecutor(10) as ex: res = list(ex.map(one, [(prod, int(h)) for h in hours], chunksize=8))
        A = np.zeros((2, len(allh), len(ids)), 'f4'); W = np.flatnonzero(wet); A[:, W] = np.nan
        for k, r in enumerate(res):
            if r is not None and not isinstance(r, str): A[0,W[k]], A[1,W[k]] = r
        nw, hours = len(hours), allh
        np.savez_compressed(f'{sys.argv[2]}/{prod}.npz', ids=ids, hours=hours, cell=A[0], max3=A[1])
        print(prod, 'hours', len(hours), 'downloaded', nw, '404', sum(r is None for r in res), 'failed', sum(isinstance(r,str) for r in res), round(time.time()-t), 's', flush=True)
