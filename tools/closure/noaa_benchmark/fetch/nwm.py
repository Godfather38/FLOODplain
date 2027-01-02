"""1-hour predictor benchmark: National Water Model short-range flow at the reaches nearest each county point.
Newest cycle posted by T+6 min is T-2 (NOAA posts it about 1 h 45 min after its start); forecast hour 3 is valid at T+1.
Reads only the streamflow (and feature_id) chunk of each file. Writes WORK/out/nwm.npz. Needs h5py, and nwm_sites.py run first."""
import hashlib, io, json, sys, time, urllib.request, urllib.error
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import numpy as np, h5py
from fetch_mrms import D
near = json.load(open(D/'nwm_near.json')); want = np.unique([n[0] for p in near['near'] for n in p])
def get(u, a, z):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'Range': f'bytes={a}-{z}'}), timeout=60) as r:
                return r.read(), int(r.headers['Content-Range'].split('/')[1])
        except urllib.error.HTTPError as e:
            if e.code == 404: return None, 0
        except Exception: pass
        time.sleep(1+k)
    raise IOError(u)
class Remote(io.RawIOBase):
    def __init__(s, u, n=3_000_000):
        s.u = u; s.buf, s.size = get(u, 0, n-1); s.p = 0; s.extra = {}
    def readable(s): return True
    def seekable(s): return True
    def seek(s, o, w=0): s.p = o if w == 0 else s.p+o if w == 1 else s.size+o; return s.p
    def tell(s): return s.p
    def readinto(s, b):
        n = min(len(b), s.size-s.p); a = s.p
        d = s.buf[a:a+n] if a+n <= len(s.buf) else get(s.u, a, a+max(n, 65536)-1)[0][:n]
        b[:n] = d; s.p += n; return n
IDX = {}
def one(h):
    c = datetime.fromtimestamp(h-7200, timezone.utc)
    u = f'https://storage.googleapis.com/national-water-model/nwm.{c:%Y%m%d}/short_range/nwm.t{c:%H}z.short_range.channel_rt.f003.conus.nc'
    try:
        r = Remote(u)
        if r.buf is None: return None
        with h5py.File(r, 'r') as f:
            n = f['feature_id'].shape[0]
            if n not in IDX:
                fid = f['feature_id'][:]; o = np.argsort(fid); k = o[np.clip(np.searchsorted(fid[o], want), 0, n-1)]; IDX[n] = (k, fid[k] == want)
            k, ok = IDX[n]; q = f['streamflow'][:][k].astype(float)
            return np.where(ok & (q >= 0), q*.01, np.nan).astype('f4')
    except Exception as e: return str(e)[:80]
if __name__ == '__main__':
    hours = np.unique(np.concatenate([np.load(f)['hours'] for f in sorted(D.glob('mrms-hourly-*.npz'))]))
    t = time.time()
    with ProcessPoolExecutor(12) as ex: res = list(ex.map(one, [int(h) for h in hours], chunksize=8 if len(hours) > 99 else 1))
    bad = [(datetime.fromtimestamp(int(h), timezone.utc).strftime('%Y-%m-%d %H'), r) for h, r in zip(hours, res) if r is None or isinstance(r, str)]
    print('nwm', len(hours), 'missing', len(bad), bad[:6], round(time.time()-t, 1), 's')
    Q = np.full((len(hours), len(want)), np.nan, 'f4')
    for k, r in enumerate(res):
        if r is not None and not isinstance(r, str): Q[k] = r
    np.savez_compressed(D.parent/'out/nwm.npz', feature=want, hours=hours, q=Q)
