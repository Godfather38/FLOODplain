"""Short-term MRMS rain extrapolation. No road status or closure inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import urlopen

import eccodes as ec
import numpy as np

BASE = 'https://mrms.ncep.noaa.gov/data/2D/PrecipRate/'
STAMP = '%Y%m%d-%H%M%S'
STEP = timedelta(minutes=8)
ROOT = Path(__file__).resolve().parents[1]
UTC = timezone.utc


def download(url):
    with urlopen(url, timeout=25) as response:
        return response.read()


def latest_sequence(now):
    """Prefer the established 8-minute spacing; tolerate documented live listing gaps."""
    names = re.findall(rb'MRMS_PrecipRate_00\.00_(\d{8}-\d{6})\.grib2\.gz', download(BASE))
    times = {datetime.strptime(n.decode(), STAMP).replace(tzinfo=UTC) for n in names}
    for minutes in (8, 6, 4, 2):
        step = timedelta(minutes=minutes)
        candidates = [t for t in times if timedelta() <= now-t <= timedelta(minutes=12)
                      and t-step in times and t-2*step in times]
        if candidates:
            t = max(candidates)
            return [t-2*step, t-step, t]
    raise ValueError("No fresh equally spaced MRMS scan sequence is available")


def candidates(now):
    """Every fresh scan with scans 8 and 16 minutes before it in NOAA's listing, newest first."""
    names = re.findall(rb'MRMS_PrecipRate_00\.00_(\d{8}-\d{6})\.grib2\.gz', download(BASE))
    times = {datetime.strptime(n.decode(), STAMP).replace(tzinfo=UTC) for n in names}
    found = sorted((t for t in times if timedelta() <= now-t <= timedelta(minutes=12)
                    and t-STEP in times and t-2*STEP in times), reverse=True)
    if not found:
        raise ValueError('No fresh MRMS scan sequence is available')
    return found


def latest(now):
    return candidates(now)[0]


S3 = 'https://noaa-mrms-pds.s3.amazonaws.com/CONUS/PrecipRate_00.00/'


def live(t):
    """One live scan. NOAA's listing can name a file it no longer serves (HTTP 404), so a
    file NCEP won't hand over is read from NOAA's public S3 copy of the same file."""
    name = 'MRMS_PrecipRate_00.00_'+t.strftime(STAMP)+'.grib2.gz'
    try:
        return download(BASE+name)
    except OSError:
        return download(S3+t.strftime('%Y%m%d/')+name)


def decode(blob, t):
    g = ec.codes_new_from_message(gzip.decompress(blob))
    try:
        def read(k):
            return ec.codes_get(g, k)
        # NOAA MRMS PrecipRate in mm/h. Reject changes in product or orientation.
        if ([read(k) for k in ('discipline', 'parameterCategory', 'parameterNumber',
                               'Ni', 'Nj', 'scanningMode')] != [209, 6, 1, 7000, 3500, 0]
                or not np.allclose([read(k) for k in ('latitudeOfFirstGridPointInDegrees',
                    'longitudeOfFirstGridPointInDegrees', 'iDirectionIncrementInDegrees',
                    'jDirectionIncrementInDegrees')], [54.995, 230.005, .01, .01])
                or read('validityDate') != int(t.strftime('%Y%m%d'))
                or read('validityTime') != int(t.strftime('%H%M'))):
            raise ValueError('Unexpected MRMS grid, product or time')
        a = ec.codes_get_values(g).reshape(3500, 7000)[2100:2450, 1700:2050].copy()
        a[(a < 0) | (a >= 999)] = np.nan
        return a
    finally:
        ec.codes_release(g)


def shift(old, new):
    # Fit one translation to the regional rain pattern. Positive y means south.
    y, x = 175, 175
    def window(a, dy, dx):
        return a[y-65-dy:y+65-dy, x-65-dx:x+65-dx]
    a = window(new, 0, 0)
    if np.isfinite(a).mean() < .98 or (a > 1).sum() < 20:
        return None
    a = np.sqrt(np.nan_to_num(a))
    old = np.sqrt(np.nan_to_num(old))
    energy = (a*a).sum()
    best = (0, 0, 0)
    for dy in range(-12, 13):
        for dx in range(-12, 13):
            b = window(old, dy, dx)
            score = 2*(a*b).sum()/(energy+(b*b).sum())
            if score > best[0]:
                best = score, dy, dx
    score, dy, dx = best
    if score < .55 or np.hypot(dy, dx) >= 12:
        return None
    return np.array([dy, dx], dtype=float)


def forecast(frames, points, t):
    a, b, c = frames
    one, two = shift(a, b), shift(b, c)
    valid = one is not None and two is not None and np.linalg.norm(one-two) <= 3
    result = {'version': 2, 'scan': t.isoformat(), 'points': {}}
    if not valid:
        result['status'] = 'no-track'
        return result
    velocity = (one+two)/16  # pixels per minute
    result['status'] = 'tracked'
    for p in points:
        pos = np.array([(33.995-p['lat'])*100, (p['lon']+112.995)*100])
        bins = []
        # Sample each five-minute interval at its midpoint. Average a 3x3 km neighborhood.
        for minute in range(0, 75, 5):
            y, x = np.rint(pos-velocity*(minute+2.5)).astype(int)
            if not (1 <= y < c.shape[0]-1 and 1 <= x < c.shape[1]-1):
                break
            rate = c[y-1:y+2, x-1:x+2].mean()
            if not np.isfinite(rate):
                break
            bins.append(round(float(rate)/12/25.4, 6))
        if len(bins) == 15:
            result['points'][p['id']] = bins
    return result


def run(t, loader):
    times = [t-2*STEP, t-STEP, t]
    with ThreadPoolExecutor(3) as pool:
        blobs = list(pool.map(loader, times))
    points = json.loads(subprocess.check_output(['node', '--input-type=module', '-e',
        "import {FAILURE_POINTS} from './public/config.js'; console.log(JSON.stringify(FAILURE_POINTS))"],
        cwd=ROOT))
    return forecast([decode(blob, date) for blob, date in zip(blobs, times)], points, t)


def archive(t):
    return download(t.strftime('https://mtarchive.geol.iastate.edu/%Y/%m/%d/mrms/ncep/'
                               'PrecipRate/PrecipRate_00.00_%Y%m%d-%H%M%S.grib2.gz'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--replay', help='UTC scan time YYYYMMDD-HHMMSS')
    args = parser.parse_args()
    if args.replay:
        radar = run(datetime.strptime(args.replay, STAMP).replace(tzinfo=UTC), archive)
    else:
        # Newest complete sequence first; if a file is missing on both hosts, fall back to the
        # next newest sequence instead of failing the run.
        for t in candidates(datetime.now(UTC)):
            try:
                radar = run(t, live)
                break
            except OSError as error:
                print(f'Radar scan {t:%Y-%m-%d %H:%M:%S}Z unavailable ({error}); trying an older one',
                      file=sys.stderr)
        else:
            raise RuntimeError('No fresh MRMS scan sequence could be downloaded')
        if datetime.now(UTC)-datetime.fromisoformat(radar['scan']) > timedelta(minutes=15):
            raise RuntimeError('Radar expired during processing')
    print(json.dumps(radar, allow_nan=False))
