import sys,time,urllib.request,numpy as np,os
from datetime import datetime,timezone
from multiprocessing import Process
from concurrent.futures import ThreadPoolExecutor
from grib import decode,SHAPE
z=np.load('plan.npz');S=np.sort(np.r_[z['hours'],z['lead']])
def q(h,ks): return np.sort(np.concatenate([h-900*k for k in ks]))
JOBS=[('rain1h','RadarOnly_QPE_01H_00.00',S),('crest','FLASH_CREST_MAXUNITSTREAMFLOW_00.00',z['flow']),('rain15','RadarOnly_QPE_15M_00.00',q(z['w15'],range(4))),
 ('hp','FLASH_HP_MAXUNITSTREAMFLOW_00.00',z['flow']),('ari','FLASH_QPE_ARIMAX_00.00',z['flow']),('soil','FLASH_CREST_MAXSOILSAT_00.00',z['hours'][z['hours']//3600%6==0])]
def get(p,h):
    s=datetime.fromtimestamp(int(h),timezone.utc);u=f'https://noaa-mrms-pds.s3.amazonaws.com/CONUS/{p}/{s:%Y%m%d}/MRMS_{p}_{s:%Y%m%d-%H%M%S}.grib2.gz'
    for k in range(4):
        try: return urllib.request.urlopen(u,timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code==404: return None
        except Exception: pass
        time.sleep(1+2*k)
    return None
def work(w,n):
    ex=ThreadPoolExecutor(6)
    for name,p,hs in JOBS:
        a=np.lib.format.open_memmap(f'crops/{name}.npy',mode='r+');d=np.lib.format.open_memmap(f'crops/{name}.ok.npy',mode='r+')
        idx=[i for i in range(w,len(hs),n) if not d[i]]
        for j in range(0,len(idx),24):
            b=idx[j:j+24]
            for i,blob in zip(b,ex.map(lambda i:get(p,hs[i]),b)):
                if blob is None: a[i]=np.nan;d[i]=2;continue
                try: a[i]=decode(blob)[0];d[i]=1
                except Exception as e: print(name,i,repr(e)[:80],flush=True);a[i]=np.nan;d[i]=3
        print(time.strftime('%H:%M'),w,name,'done',flush=True)
if __name__=='__main__':
    for name,p,hs in JOBS:
        if not os.path.exists(f'crops/{name}.npy'):
            np.lib.format.open_memmap(f'crops/{name}.npy',mode='w+',dtype=np.float16,shape=(len(hs),)+SHAPE)
            np.lib.format.open_memmap(f'crops/{name}.ok.npy',mode='w+',dtype=np.int8,shape=(len(hs),));np.save(f'crops/{name}.t.npy',hs)
    P=[Process(target=work,args=(w,4)) for w in range(4)];[x.start() for x in P];[x.join() for x in P]
