"""Pima County RFCD public precipitation counter exports. Save raw CSV locally."""
from concurrent.futures import ThreadPoolExecutor
import gzip,subprocess
from dataset import DATA
SITES="1000 1010 6460 6470 6380 6410 6420 6430 6440 6330 6370 6250 6280 6290 6170 6100 6110 6010 6020 6040 4310 4250 4180 2360 2300 2220 2160 2090 1240 1270".split()
ROOT='https://alertmap.rfcd.pima.gov/Gmap/gmap_files/php/'

def fetch(pair,until='10/07/2026'):
    site,year=pair
    path=DATA/'tips'/f'{site}-{year}.csv.gz'
    if path.exists():return
    end=f'12/31/{year}' if year<2026 else until
    url=ROOT+f'histDataReq.php?sid={site}&startdate=01/01/{year}&enddate={end}&fformat=csv'
    r=subprocess.run(['curl','-fsSL','--max-time','50',url],capture_output=True)
    if r.returncode or b'Value (in)' not in r.stdout:
        print('Missing',site,year,r.stderr[:80],r.stdout[:60],flush=True)
        return
    path.write_bytes(gzip.compress(r.stdout))
    print('OK',site,year,len(r.stdout),flush=True)

if __name__=='__main__':
    (DATA/'tips').mkdir(exist_ok=True)
    stations=DATA/'tips'/'stations.json'
    if not stations.exists():
        subprocess.run(['curl','-fsSL','--max-time','60',ROOT+'histDataPts.php?type=precip','-o',str(stations)],check=True)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(fetch,[(s,y) for s in SITES for y in range(2021,2027)]))
