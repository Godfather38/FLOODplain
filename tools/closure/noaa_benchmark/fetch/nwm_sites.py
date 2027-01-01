"""1-hour predictor benchmark: the four National Water Model reaches nearest each county point. Needs zstandard."""
import json, urllib.request, numpy as np, zstandard
from fetch_mrms import D, ids, pts
B='https://noaa-nwm-retrospective-3-0-pds.s3.amazonaws.com/CONUS/zarr/chrtout.zarr/'
def arr(n):
    m=json.loads(urllib.request.urlopen(B+n+'/.zarray').read()); b=urllib.request.urlopen(B+n+'/0').read()
    return np.frombuffer(zstandard.ZstdDecompressor().decompress(b,max_output_size=m['shape'][0]*16),m['dtype'])
fid,lat,lon,order=[arr(n) for n in ('feature_id','latitude','longitude','order')]
box=(lat>31.3)&(lat<32.8)&(lon>-112.5)&(lon<-110)
f,la,lo,o=fid[box],lat[box],lon[box],order[box]
P=[pts[i] for i in ids]; near=[]
for p in P:
    d=np.hypot((la-p['lat'])*111,(lo-p['lon'])*94); k=np.argsort(d)[:4]
    near.append([(int(f[j]),round(float(d[j]),2),int(o[j])) for j in k])
d1=np.array([n[0][1] for n in near]); print('reaches in box',box.sum(),'nearest km pct',np.percentile(d1,[10,50,90,100]))
json.dump({'ids':list(map(str,ids)),'near':near},open(D/'nwm_near.json','w'))
