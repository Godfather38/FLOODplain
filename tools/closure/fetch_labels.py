#!/usr/bin/env python3
"""Download what the closure model is scored against: every Pima County barricade
status change (the closures layer's history table) and 15-min USGS flow for the
gauges the app uses, from the first closure record to now.

Runs in GitHub Actions (closure-data.yml) because the county and USGS hosts are
not reachable from every sandbox. Writes tools/closure/data/:
  closures.json      current barricade points (id, location, lat, lon)
  history.json       every status change: parent id, status, event, time (UTC ms)
  usgs-<site>.csv.gz unix_ms,cfs
Public data only. No API keys.
"""
import csv, gzip, json, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

SERVICE = 'https://services2.arcgis.com/UTBp78iglGpbqp1B/arcgis/rest/services/Road_Closures_viewPAG/FeatureServer'
SITES = ['09486500', '09486520', '09486055', '09486350', '09487000', '09482500']
OUT = Path(__file__).resolve().parent / 'data'


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'floodplain-closure-data'}), timeout=180) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            print('retry', url[:120], e, file=sys.stderr)
            time.sleep(5 * (i + 1))


def arcgis_all(layer, fields, geometry=False):
    rows, offset = [], 0
    while True:
        q = {'where': '1=1', 'outFields': fields, 'orderByFields': 'objectid', 'resultOffset': offset,
             'resultRecordCount': 1000, 'returnGeometry': str(geometry).lower(), 'outSR': 4326, 'f': 'json'}
        page = json.loads(get(f'{SERVICE}/{layer}/query?' + urllib.parse.urlencode(q)))
        if 'error' in page:
            raise RuntimeError(page['error'])
        feats = page.get('features', [])
        rows += feats
        offset += len(feats)
        if not feats or not page.get('exceededTransferLimit'):
            return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    points = arcgis_all(0, 'objectid,globalid,Location,locationFromList,locationNew,Event,Status,CreationDate,EditDate', True)
    closures = [{'id': f['attributes']['globalid'], 'location': f['attributes'].get('Location') or f['attributes'].get('locationFromList') or f['attributes'].get('locationNew'),
                 'event': f['attributes'].get('Event'), 'status': f['attributes'].get('Status'),
                 'lat': (f.get('geometry') or {}).get('y'), 'lon': (f.get('geometry') or {}).get('x'),
                 'created': f['attributes'].get('CreationDate'), 'edited': f['attributes'].get('EditDate')} for f in points]
    hist = arcgis_all(1, 'objectid,parentglobalid,_location,_event,_eventOther,_status,_direction,_date_time,CreationDate,EditDate')
    history = [{'parent': h['attributes']['parentglobalid'], 'location': h['attributes'].get('_location'),
                'event': h['attributes'].get('_event'), 'eventOther': h['attributes'].get('_eventOther'),
                'status': h['attributes'].get('_status'), 'direction': h['attributes'].get('_direction'),
                'time': h['attributes'].get('_date_time'), 'created': h['attributes'].get('CreationDate')} for h in hist]
    (OUT / 'closures.json').write_text(json.dumps(closures, indent=0))
    (OUT / 'history.json').write_text(json.dumps(history, indent=0))
    times = [h['time'] or h['created'] for h in history if (h['time'] or h['created'])]
    first = datetime.fromtimestamp(min(times) / 1000, timezone.utc)
    print(f'{len(closures)} points, {len(history)} history rows from {first:%Y-%m-%d}')
    for site in SITES:
        rows = {}
        for year in range(first.year, datetime.now(timezone.utc).year + 1):
            url = (f'https://waterservices.usgs.gov/nwis/iv/?format=json&sites={site}&parameterCd=00060'
                   f'&startDT={year}-01-01&endDT={year}-12-31')
            try:
                series = json.loads(get(url))['value']['timeSeries']
            except Exception as e:
                print('USGS failed', site, year, e, file=sys.stderr)
                continue
            for s in series:
                for v in s['values'][0]['value']:
                    q = float(v['value'])
                    if q >= 0:
                        rows[int(datetime.fromisoformat(v['dateTime']).timestamp() * 1000)] = q
        with gzip.open(OUT / f'usgs-{site}.csv.gz', 'wt', newline='') as f:
            w = csv.writer(f)
            w.writerow(['t', 'cfs'])
            w.writerows(sorted(rows.items()))
        print(site, len(rows), 'readings')


if __name__ == '__main__':
    main()
