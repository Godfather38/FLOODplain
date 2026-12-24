"""HRRR 00Z soil moisture availability on the Arizona HRRR tile."""
from acquire_hrrr import DATA,dates,subprocess,np,ThreadPoolExecutor

def fetch_soil(day):
    stamp=day.strftime('%Y%m%d')
    dest=DATA/'mstav'/stamp
    if dest.exists():return True
    key='0m_underground/MSTAV'
    url=f'https://hrrrzarr.s3.amazonaws.com/sfc/{stamp}/{stamp}_00z_anl.zarr/{key}/{key}/2.3'
    q=subprocess.run(['curl','-fsS','--max-time','45','--retry','1',url],capture_output=True)
    if q.returncode or len(q.stdout)<16 or q.stdout[3] not in (2,4):
        print(stamp,'unavailable',q.stderr[:110],flush=True)
        return False
    dest.write_bytes(q.stdout)
    return True
if __name__=='__main__':
    (DATA/'mstav').mkdir(exist_ok=True)
    ds=dates()
    np.random.default_rng(23).shuffle(ds)
    with ThreadPoolExecutor(14) as pool:
        print('Retrieved',sum(pool.map(fetch_soil,ds)))
