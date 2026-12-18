#!/usr/bin/env python3
"""Sample NOAA MRMS grids (radar rain and FLASH flash-flood products) at points, hour by hour.

    python tools/closure/mrms_points.py points.json hours.json out.npz [--products a,b] [--workers 4]

points.json: [{"id":..., "lat":..., "lon":...}], hours.json: [unix seconds at :00 UTC].
Reads the public archive in s3://noaa-mrms-pds (Oct 2020 onward, no key). Each grid is
0.01 degree (about 1 km). For every point it keeps the value in its own cell and the
largest value within one cell around it, because small washes and the road are often
a cell or two off the grid's drainage lines. Values already sampled are cached in
tools/closure/cache/ so reruns only fetch what's new. Needs: pygrib numpy.
"""
import gzip, json, os, sys, tempfile, urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pygrib

BUCKET = 'https://noaa-mrms-pds.s3.amazonaws.com/CONUS'
# name -> archive folder. All have a file at minute :00 of each hour.
PRODUCTS = {
    'qpe1h': 'MultiSensor_QPE_01H_Pass1_00.00',          # rain in the last hour, mm
    'crest_usf': 'FLASH_CREST_MAXUNITSTREAMFLOW_00.00',  # FLASH CREST max unit streamflow, m3/s/km2
    'qpe_ffg1h': 'FLASH_QPE_FFG01H_00.00',               # FLASH 1-h rain / flash flood guidance ratio
    'qpe72h': 'MultiSensor_QPE_72H_Pass1_00.00',         # rain in the last 72 hours, mm (sampled once a day)
    # Radar-only rain in the last hour, mm. Posted about 3 minutes after its time, where the
    # multi-sensor pass 1 above comes about 15 minutes after the hour, so the app uses this one.
    'rqpe1h': 'RadarOnly_QPE_01H_00.00',
}
CACHE = Path(__file__).resolve().parent / 'cache'
LAT0, LON0, STEP = 54.995, 230.005, 0.01


def cell(lat, lon):
    return int(round((LAT0 - lat) / STEP)), int(round(((lon % 360) - LON0) / STEP))


def sample(product, hour, points):
    """Returns {point id: (value at point, max in 3x3)} or None when the file is missing."""
    cache = CACHE / product / f'{hour}.json'
    if cache.exists():
        return json.loads(cache.read_text())
    stamp = datetime.fromtimestamp(hour, timezone.utc)
    folder = PRODUCTS[product]
    url = f'{BUCKET}/{folder}/{stamp:%Y%m%d}/MRMS_{folder}_{stamp:%Y%m%d-%H%M%S}.grib2.gz'
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            raw = gzip.decompress(r.read())
    except Exception:
        return None
    with tempfile.NamedTemporaryFile(suffix='.grib2') as tmp:
        tmp.write(raw)
        tmp.flush()
        values = np.asarray(pygrib.open(tmp.name).message(1).values, dtype=float)
    values[values < 0] = np.nan  # MRMS uses -1 / -3 / -999 for no data
    out = {}
    for p in points:
        i, j = cell(p['lat'], p['lon'])
        win = values[i - 1:i + 2, j - 1:j + 2]
        out[p['id']] = [None if np.isnan(values[i, j]) else round(float(values[i, j]), 3),
                        None if np.all(np.isnan(win)) else round(float(np.nanmax(win)), 3)]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out))
    return out


POINTS = []


def _init(points):
    POINTS[:] = points


def _job(job):
    return sample(job[0], job[1], POINTS)


def main(points_path, hours_path, out_path, products=None, workers=4):
    points = json.loads(Path(points_path).read_text())
    hours = sorted(set(json.loads(Path(hours_path).read_text())))
    products = products or list(PRODUCTS)
    jobs = [(prod, h) for h in hours for prod in products]
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(points,)) as pool:
        results = list(pool.map(_job, jobs, chunksize=8))
    ids = [p['id'] for p in points]
    arrays = {c: np.full((len(hours), len(ids)), np.nan, dtype=np.float32) for prod in products for c in (prod, prod + '_max3')}
    row = {h: i for i, h in enumerate(hours)}
    for (prod, h), res in zip(jobs, results):
        for k, pid in enumerate(ids):
            v = (res or {}).get(pid)
            if v:
                arrays[prod][row[h], k] = np.nan if v[0] is None else v[0]
                arrays[prod + '_max3'][row[h], k] = np.nan if v[1] is None else v[1]
    missing = sum(r is None for r in results)
    np.savez_compressed(out_path, ids=np.array(ids), hours=np.array(hours, dtype=np.int64), **arrays)
    print(f'{len(points)} points x {len(hours)} hours; {missing} of {len(jobs)} files missing', file=sys.stderr)


if __name__ == '__main__':
    opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and not sys.argv[i - 1].startswith('--')]
    prods = opt('--products', None)
    main(*args[:3], products=prods.split(',') if prods else None, workers=int(opt('--workers', os.cpu_count() or 4)))
