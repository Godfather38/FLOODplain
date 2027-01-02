"""1-hour predictor benchmark: HRRR rain for the coming hour at the county points. Cycle T-1, forecast hour 2 (rain from T to T+1),
which NOAA had posted by T+5. Byte-range read of one APCP message. Writes WORK/out/hrrr.npz."""
import json, struct, sys, time, urllib.request, urllib.error
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from grib import sections, scale, _s
from fetch_mrms import D, ids, pts
def get(u, rng=None):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'Range': rng} if rng else {}), timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403): return None
        except Exception: pass
        time.sleep(1+k)
    return None
def bits(buf, n, width, start=0):
    """n big-endian unsigned ints of `width` bits from byte `start`; returns array and bytes used."""
    nb = (n*width+7)//8
    if width == 0: return np.zeros(n, np.int64), 0
    b = np.unpackbits(np.frombuffer(buf, np.uint8, nb, start))[:n*width].reshape(n, width)
    return b @ (1 << np.arange(width-1, -1, -1, dtype=np.int64)), nb
def unpack53(b):
    """Template 5.3: complex packing with spatial differencing, no missing values, no bitmap."""
    s = sections(b); q = s[5]; t = int.from_bytes(q[9:11],'big'); N = int.from_bytes(q[5:9],'big')
    R, E, Dd, nb = scale(q)
    if t == 0:
        x, _ = bits(s[7][5:], N, nb); return (R + x*2.0**E)/10**Dd
    assert t == 3 and q[22] == 0 and s[6][5] == 255, (t, q[22], s[6][5])
    u = lambda a, z: int.from_bytes(q[a:z], 'big')
    NG, wref, wbits, lref, linc, llast, lbits, order, extra = u(31,35), q[35], q[36], u(37,41), q[41], u(42,46), q[46], q[47], q[48]
    d = s[7][5:]; p = 0
    def sg():
        nonlocal p
        v = _s(int.from_bytes(d[p:p+extra],'big'), 8*extra); p += extra; return v
    first = [sg() for _ in range(order)]; mn = sg()
    gref, n = bits(d, NG, nb, p); p += n
    gw, n = bits(d, NG, wbits, p); p += n; gw = gw + wref
    gl, n = bits(d, NG, lbits, p); p += n; gl = lref + linc*gl; gl[-1] = llast
    assert gl.sum() == N
    allb = np.unpackbits(np.frombuffer(d, np.uint8, offset=p)); widths = np.repeat(gw, gl)
    st = np.concatenate([[0], np.cumsum(widths)[:-1]]); x = np.zeros(N, np.int64)
    for k in range(int(widths.max()) if N else 0):
        m = widths > k; x[m] = (x[m] << 1) | allb[st[m]+k]
    x += np.repeat(gref, gl); x[order:] += mn
    if order == 1: x[0] = first[0]; x = np.cumsum(x)
    else:
        x[0], x[1] = first; dif = np.concatenate([[first[1]-first[0]], x[2:]]); x[1:] = first[0] + np.cumsum(np.cumsum(dif))
    return (R + x*2.0**E)/10**Dd
def project(lat, lon):
    r = np.pi/180; n = np.sin(38.5*r); a = 6371229*np.cos(38.5*r)/n
    rho = a*(np.tan(np.pi/4+38.5*r/2)/np.tan(np.pi/4+lat*r/2))**n
    e = rho*np.sin(n*(lon+97.5)*r); no = a-rho*np.cos(n*(lon+97.5)*r)
    return np.rint((e+2697520.14252193)/3000).astype(int), np.rint((no+1587306.15255666)/3000).astype(int)
X, Y = project(np.array([pts[i]['lat'] for i in ids]), np.array([pts[i]['lon'] for i in ids]))
def one(h):
    c = datetime.fromtimestamp(h-3600, timezone.utc)
    u = f'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{c:%Y%m%d}/conus/hrrr.t{c:%H}z.wrfsfcf02.grib2'
    idx = get(u+'.idx')
    if not idx: return None
    L = idx.decode().splitlines()
    k = next((i for i, l in enumerate(L) if ':APCP:surface:1-2 hour acc fcst' in l), None)
    if k is None: return None
    a = int(L[k].split(':')[1]); z = int(L[k+1].split(':')[1])-1 if k+1 < len(L) else ''
    b = get(u, f'bytes={a}-{z}')
    if not b: return None
    v = unpack53(b); s3 = sections(b)[3]; nx, ny = struct.unpack('>II', s3[30:38]); assert (nx, ny) == (1799, 1059) and s3[64] == 64
    v = v.reshape(ny, nx)
    w = np.stack([v[Y+a, X+b] for a in range(-2,3) for b in range(-2,3)])   # 15 km box
    return v[Y, X].astype('f4'), w.max(0).astype('f4')
if __name__ == '__main__':
    hours = np.unique(np.concatenate([np.load(f)['hours'] for f in sorted(D.glob('mrms-hourly-*.npz'))]))
    with ProcessPoolExecutor(12) as ex: res = list(ex.map(one, [int(h) for h in hours], chunksize=8))
    A = np.full((2, len(hours), len(ids)), np.nan, 'f4')
    for k, r in enumerate(res):
        if r is not None: A[0,k], A[1,k] = r
    np.savez_compressed(D.parent/'out/hrrr.npz', ids=ids, hours=hours, cell=A[0], near15km=A[1])
    print('hrrr', len(hours), 'missing', sum(r is None for r in res))
