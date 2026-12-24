"""Fetch only the public NOAA scans used by the city benchmark. Input is the frozen observation list.
Run python tools/metro/crops.py /path/to/crops. Requires numpy and Pillow.
"""
import concurrent.futures,datetime as dt,gzip,io,json,sys,urllib.request,time
from pathlib import Path
import numpy as np
from PIL import Image
import struct
out=Path(sys.argv[1])
out.mkdir(exist_ok=True,parents=True)
products=['RadarOnly_QPE_01H_00.00','FLASH_CREST_MAXUNITSTREAMFLOW_00.00','FLASH_QPE_FFG01H_00.00','MultiSensor_QPE_72H_Pass1_00.00']
def crop(blob):
 raw=gzip.decompress(blob);sections={};pos=16
 while pos<len(raw)-4:
  n=int.from_bytes(raw[pos:pos+4],'big')
  if n<5:raise ValueError('GRIB length')
  sections[raw[pos+4]]=raw[pos:pos+n];pos+=n
 s=sections[5];assert int.from_bytes(s[9:11],'big')==41
 ref=struct.unpack('>f',s[11:15])[0]
 sign=lambda i:(int.from_bytes(i,'big')&32767)*(-1 if i[0]&128 else 1)
 e,d=sign(s[15:17]),sign(s[17:19])
 im=Image.open(io.BytesIO(sections[7][5:]));assert im.size==(7000,3500)
 a=np.asarray(im.crop((1820,2220,1970,2330))).astype('float32')
 if a.ndim==3:a=a[:,:,0]*65536.+a[:,:,1]*256.+a[:,:,2]
 a=(ref+a*2.**e)/10.**d
 a[a<0]=np.nan
 return a
def prep(kh):
 k,h=kh
 p=out/f'{k}-{h}.bin'
 if p.exists() and p.stat().st_size==66000:return
 t=dt.datetime.fromtimestamp(h,dt.timezone.utc)
 prod=products[k]
 url=f'https://noaa-mrms-pds.s3.amazonaws.com/CONUS/{prod}/{t:%Y%m%d}/MRMS_{prod}_{t:%Y%m%d-%H%M%S}.grib2.gz'
 for attempt in range(3):
  try:
   with urllib.request.urlopen(url,timeout=40) as response:
    crop(response.read()).astype('<f4').tofile(p)
   return
  except OSError:
   if attempt==2:raise
   time.sleep(2)
times={r['at']-d for r in json.loads(Path(__file__).with_name('observations.json').read_text()) for d in [0,86400]}
q={(k,h-l*3600) for h in times for k in [0,1,2] for l in range(3-k)}
q|={(3,(h-25200)//86400*86400+25200) for h in times}
with concurrent.futures.ThreadPoolExecutor(6) as executor:list(executor.map(prep,sorted(q)))
