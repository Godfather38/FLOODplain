"""1-hour predictor (percent chance of county closure). NOT the 1-5 scorecard. Spatial rain, upstream-basin and nowcast features at :00 issue times."""
import numpy as np,pickle
from scipy.sparse import coo_matrix
from numpy.lib.stride_tricks import sliding_window_view as sw
K='crops/';ld=lambda n:(np.load(K+n+'.npy',mmap_mode='r'),np.load(K+n+'.t.npy'),np.load(K+n+'.ok.npy'))
plan=np.load('plan.npz');hours=plan['hours'];H=len(hours)
si=np.fromfile('sites.i4','i4').reshape(-1,2);P=526;S=len(si)
# MRMS nearest cell: same rounding as training samples
import re,json
from grib import LAT0,LON0,R0,C0,SHAPE
SITES=json.loads(re.search(r'SITES = (\[.*?\n\])',open('/home/claude/floodplain/public/storm-sites.js').read(),re.S).group(1))
cl={x['id']:x for x in json.load(open('/home/claude/research/tools/closure/data/closures.json'))}
rr=np.array([round((LAT0-cl[s[0]]['lat'])/.01)-R0 if s[0] in cl else round((LAT0-s[1])/.01)-R0 for s in SITES]);cc=np.array([round((cl[s[0]]['lon'] if s[0] in cl else s[2]-0)/.01-LON0/.01)-C0 for s in SITES])
NB=12;GY,GX=SHAPE
def basins(fn):
    rows=[[] for _ in range(NB)];area=np.zeros(S);mz=np.zeros(S);dm=np.zeros(S);zo=np.zeros(S);cells=[]
    for l in open(fn):
        a=l.split()
        if a[0]=='S': s=int(a[1]);area[s]=float(a[4])*26.1*30.9/1e6;zo[s]=float(a[5])
        elif a[0]=='M': mz[s],dm[s]=float(a[1]),float(a[2])
        else:
            y,x,k,n=map(int,a[1:])
            if y<GY and x<GX: rows[k].append((s,y*GX+x,n*26.1*30.9/1e6))
    A=[coo_matrix(([r[2] for r in R],([r[0] for r in R],[r[1] for r in R])),shape=(S,GY*GX)).tocsr() if R else None for R in rows] # km2 per cell
    tot=sum(a for a in A if a is not None).tocsr()
    return A,tot,area,mz,dm,zo
def near(a,f): # a [T,Y,X] -> f over 3x3 at sites
    return np.stack([f(a[:,r-1:r+2,c-1:c+2].reshape(len(a),-1).astype('f4'),axis=1) for r,c in zip(rr,cc)],1)
def nmax(a,axis):
    b=np.where(np.isnan(a),-1,a).max(axis);return np.where(b<0,np.nan,b)
def arrive(v,lagmax=14):
    """W[lag,bin]: share of rain that fell in the hour ending t-lag, in distance bin k (3.6 km each), that passes the crossing in (t,t+1]."""
    u=(np.arange(50)+.5)/50;W=np.zeros((lagmax,NB))
    for L in range(lagmax):
        for k in range(NB):
            ta=(-L-1+u)[:,None]+(k+u)[None]*3600/v/3600
            W[L,k]=((ta>0)&(ta<=1)).mean()
    return W
def main():
    r1,t1,ok=ld('rain1h');T=len(t1);pos={int(h):i for i,h in enumerate(t1)}
    pt=np.concatenate([near(np.nan_to_num(r1[a:a+512].astype('f4')),np.max) for a in range(0,T,512)])
    ix=np.array([pos[int(h)] for h in hours]);o={}
    lagidx=[np.array([pos.get(int(h)-3600*L,-1) for h in hours]) for L in range(25)]
    def lag(a,L): j=lagidx[L];z=a[np.clip(j,0,None)].copy();z[j<0]=0;return z
    for n,w in(('6',6),('24',24)): o['rain_'+n+'h']=sum(lag(pt,L) for L in range(w))
    st={};tots=[]
    for sx,fn in (('','basins.txt'),('_wide','basins16.txt')):
        A,tot,area,mz,dm,zo=basins(fn);tots.append((sx,tot,area))
        B={q:np.zeros((T,NB,S),'f4') for q in('lin','exc')}
        for a in range(0,T,512):
            x=np.nan_to_num(r1[a:a+512].astype('f4'));f=x.reshape(len(x),-1);e=f*f/(f+25)
            for k in range(NB):
                if A[k] is not None: B['lin'][a:a+512,k]=(A[k]@f.T).T;B['exc'][a:a+512,k]=(A[k]@e.T).T
        lin=B['lin'].sum(1)/area
        o['basin_1h'+sx]=lag(lin,0);o['basin_3h'+sx]=sum(lag(lin,L) for L in range(3));o['basin_24h'+sx]=sum(lag(lin,L) for L in range(24))
        for v in(1,2.5):
            W=arrive(v)
            for nm,sh in(('next',0),('now',1)):
                q=np.zeros((H,S),'f4')
                for L in range(14):
                    for k in range(NB):
                        if W[L,k]>0: q+=W[L,k]*lag(B['exc'][:,k],L+sh)
                o[f'flow_{nm}_v{v}'+sx]=q/3.6          # m3/s, runoff proxy
        o['flow_unit'+sx]=o['flow_next_v2.5'+sx]/area**.6
        st.update({'area'+sx:np.log(area),'reach'+sx:np.log1p(dm),'drop'+sx:mz-zo,'slope'+sx:(mz-zo)/np.maximum(dm,30)})
    # 15-minute intensity and extrapolated next-hour rain
    r15,t15,ok15=ld('rain15');p15={int(h):i for i,h in enumerate(t15) if ok15[i]==1};w15=plan['w15']
    for n in('rain15_last','rain15_peak','cast','cast_basin','cast_basin_wide'): o[n]=np.zeros((H,S),'f4')
    hp={int(h):i for i,h in enumerate(hours)};yy,xx=np.mgrid[:GY,:GX]
    for h in w15:
        g=[r15[p15[h-900*k]].astype('f4') if h-900*k in p15 else None for k in range(4)];i=hp[int(h)]
        if g[0] is None: continue
        q=[np.nan_to_num(x) for x in g if x is not None];n15=near(np.stack(q),np.max);o['rain15_last'][i]=n15[0];o['rain15_peak'][i]=n15.max(0)
        d=(0,0)
        if g[1] is not None and g[2] is not None and (q[0]>.25).sum()>20 and (q[2]>.25).sum()>20: # 30-minute cross-correlation motion
            a0=np.log1p(q[0]);b0=np.log1p(np.nan_to_num(g[2]));a0=a0-a0.mean();b0=b0-b0.mean()
            cc_=np.fft.irfft2(np.fft.rfft2(a0,(320,400))*np.conj(np.fft.rfft2(b0,(320,400))),(320,400));cc_=np.roll(cc_,(30,30),(0,1))[:61,:61]
            m=np.unravel_index(cc_.argmax(),cc_.shape);d=((m[0]-30)/2,(m[1]-30)/2) # cells per 15 min
        f=np.zeros(SHAPE,'f4')
        for k in range(1,5):
            dy,dx=round(d[0]*k),round(d[1]*k);z=np.zeros(SHAPE,'f4');z[max(0,dy):GY+min(0,dy),max(0,dx):GX+min(0,dx)]=q[0][max(0,-dy):GY-max(0,dy),max(0,-dx):GX-max(0,dx)];f+=.85**k*z
        o['cast'][i]=near(f[None],np.mean)[0];
        for sx,tt,ar in tots: o['cast_basin'+sx][i]=(tt@f.ravel())/ar
    import time
    for n in('crest','hp','ari'):
        while (np.load(K+n+'.ok.npy')==0).any(): time.sleep(5)
        print(n,flush=True);a,t,okk=ld(n);b=np.full((H,S),0,'f4');wide=b.copy();j=[hp[int(h)] for h in t]
        for s in range(0,len(t),512):
            x=a[s:s+512].astype('f4');b[j[s:s+512]]=near(x,nmax)
            if n=='crest': wide[j[s:s+512]]=np.stack([nmax(x[:,max(0,r-3):r+4,max(0,c-3):c+4].reshape(len(x),-1),1) for r,c in zip(rr,cc)],1)
        o[n+'_near']=b
        if n=='crest':o['crest_wide']=wide
    pickle.dump(dict(hours=hours,f={k:v.astype('f4') for k,v in o.items()},static=st),open('feats.pkl','wb'),protocol=5)
    for k,v in o.items(): print(k,np.nanmax(v),np.nanmean(v),np.isnan(v).mean())
if __name__=='__main__': main()
