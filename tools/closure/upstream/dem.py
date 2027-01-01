import gzip,numpy as np,json,subprocess
N,S,W,E=32.80,31.20,-112.20,-110.20
big=np.empty((7201,3*3600+1),np.float32);big[:]=np.nan
for la in(31,32):
    for lo in(113,112,111):
        d=np.frombuffer(gzip.open(f'dem/N{la}W{lo}.hgt.gz').read(),'>i2').reshape(3601,3601).astype('f4');r=(32-la)*3600;c=(113-lo)*3600;big[r:r+3601,c:c+3601]=d
r=round((33-N)*3600);c=round((W+113)*3600);big=big[r:r+5760,c:c+7200].copy();print(np.isnan(big).sum(),big.min(),big.max())
big[big<-100]=0;big.tofile('dem.f4')
ids=np.load('/home/claude/research/tools/closure/data/mrms-radar-2026.npz')['ids'];cl={x['id']:x for x in json.load(open('/home/claude/research/tools/closure/data/closures.json'))}
import re
src=open('/home/claude/floodplain/public/storm-sites.js').read();SITES=json.loads(re.search(r'SITES = (\[.*?\n\])',src,re.S).group(1))
assert [s[0] for s in SITES[:526]]==list(ids)
la=np.array([s[1] for s in SITES]);lo=np.array([s[2] for s in SITES])
ij=np.stack([np.round((N-la)*3600),np.round((lo-W)*3600)],1).astype('i4');ij.tofile('sites.i4')
subprocess.check_call(['./basin','dem.f4','5760','7200','sites.i4',str(len(ij)),'5','basins.txt'])
