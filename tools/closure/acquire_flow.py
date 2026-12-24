"""Additional Pima County stream gauges from USGS Water Data (parameter 00060)."""
import csv, datetime as dt, io, subprocess, gzip
from concurrent.futures import ThreadPoolExecutor
from dataset import DATA

SITES='09481770 09482000 09482440 09484000 09484500 09484600 09485000 09485450 09485700 09486300 09486490 09486510 09486515 09486580 09486590 09486800'.split()
def download(pair,until='2026-10-09'):
    site,year=pair
    path=DATA/'newflow'/f'{site}-{year}.csv.gz'
    if path.exists():return
    end=min(f'{year+1}-01-01',until)
    url=('https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items?'
         f'monitoring_location_id=USGS-{site}&parameter_code=00060&datetime={year}-01-01/{end}&limit=50000&f=csv')
    req=subprocess.run(['curl','--compressed','--max-time','85','-fsS',url],capture_output=True)
    if req.returncode:
        print('Unavailable',pair, req.stderr[:80],flush=True)
        return
    rows=list(csv.DictReader(io.StringIO(req.stdout.decode())))
    if len(rows)>=50000: raise ValueError(f'Truncated {pair}')
    data={}
    for a in rows:
        if a['unit_of_measure']!='ft^3/s' or not a['value']:continue
        v=float(a['value'])
        if v>=0:
            data[int(dt.datetime.fromisoformat(a['time']).timestamp())]=(a['y'],a['x'],v)
    with gzip.open(path,'wt') as f:
        w=csv.writer(f)
        for at in sorted(data):w.writerow([at,*data[at]])
    print(pair,len(data),flush=True)

if __name__=='__main__':
    (DATA/'newflow').mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(download,[(s,y) for y in range(2021,2027) for s in SITES]))
