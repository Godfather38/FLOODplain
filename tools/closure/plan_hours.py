#!/usr/bin/env python3
"""Pick the points and hours the closure model is built on.

    python tools/closure/plan_hours.py OUTDIR [--year 2024]

Points: every county barricade point (tools/closure/data/closures.json).
Hours: every hour of each Arizona day that has a flooding status change, the day
before it, and every July to September day (so rainy hours with no closure count as
"no" too). Only from Oct 15, 2020, when NOAA's MRMS FLASH archive starts.
Writes OUTDIR/points.json, OUTDIR/hours.json (hourly, UTC seconds) and
OUTDIR/days.json (one hour per day at Arizona midnight, for the 72-hour rain total).
"""
import json, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

AZ = timezone(timedelta(hours=-7))
DATA = Path(__file__).resolve().parent / 'data'
FLOOD = ('Flooding', 'Ponding Area (Hazard)', 'Ponding Area Hazard')
START, END = date(2020, 10, 15), date(2026, 12, 16)


def plan_days(history):
    days = set()
    for h in history:
        if h['event'] in FLOOD and h['time']:
            d = datetime.fromtimestamp(h['time'] / 1000, AZ).date()
            days |= {d, d - timedelta(1)}
    for y in range(START.year, END.year + 1):
        d = date(y, 7, 1)
        while d <= date(y, 9, 30):
            days.add(d)
            d += timedelta(1)
    return sorted(d for d in days if START <= d <= END)


def main(out, year=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    history = json.loads((DATA / 'history.json').read_text())
    closures = json.loads((DATA / 'closures.json').read_text())
    points = [{'id': c['id'], 'lat': c['lat'], 'lon': c['lon']} for c in closures if c['lat'] and c['lon']]
    days = [d for d in plan_days(history) if year is None or d.year == year]
    midnight = [int(datetime(d.year, d.month, d.day, tzinfo=AZ).timestamp()) for d in days]
    hours = [m + 3600 * k for m in midnight for k in range(24)]
    (out / 'points.json').write_text(json.dumps(points))
    (out / 'hours.json').write_text(json.dumps(hours))
    (out / 'days.json').write_text(json.dumps(midnight))
    print(f'{len(points)} points, {len(days)} days, {len(hours)} hours')


if __name__ == '__main__':
    year = int(sys.argv[sys.argv.index('--year') + 1]) if '--year' in sys.argv else None
    main(sys.argv[1], year)
