import struct,zlib,gzip,io,numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
# crop: north..south rows, west..east cols on the 0.01 deg MRMS grid
LAT0,LON0=54.995,230.005-360
N,S,W,E=32.80,31.20,-112.20,-110.20
R0,R1=round((LAT0-N)/.01),round((LAT0-S)/.01)
C0,C1=round((W-LON0)/.01),round((E-LON0)/.01)
SHAPE=(R1-R0,C1-C0)
def decode(blob):
    b=gzip.decompress(blob); i=16; png=None
    while b[i:i+4]!=b'7777':
        n,s=struct.unpack('>IB',b[i:i+5])
        if s==3: nx,ny=struct.unpack('>II',b[i+30:i+38]); la,lo=struct.unpack('>iI',b[i+46:i+54]); scan=b[i+71]; step=struct.unpack('>I',b[i+63:i+67])[0]
        if s==5: tmpl=struct.unpack('>H',b[i+9:i+11])[0]; ref=struct.unpack('>f',b[i+11:i+15])[0]; ee,dd=[(-(x&0x7fff) if x&0x8000 else x) for x in struct.unpack('>HH',b[i+15:i+19])]; bits=b[i+19]
        if s==7: png=b[i+5:i+n]
        i+=n
    assert tmpl==41 and (nx,ny)==(7000,3500),(tmpl,nx,ny)
    if bits==0: raw=np.zeros((R1-R0,C1-C0))
    else:
        im=Image.open(io.BytesIO(png)); raw=np.asarray(im.crop((C0,R0,C1,R1)) if im.mode!='RGB' else np.asarray(im)[R0:R1,C0:C1]).astype(np.int64)
        if raw.ndim==3: raw=raw[...,0]*65536+raw[...,1]*256+raw[...,2]
    v=(ref+raw*2.0**ee)/10.0**dd
    v[v<0]=np.nan
    return v.astype(np.float32),(la,lo,step,scan)
