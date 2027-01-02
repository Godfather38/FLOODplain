"""1-hour predictor training table (percent chance of closure, never the 1-5 scorecard). Rows, labels and call time follow the NOAA benchmark: call at T+6 min."""
import sys;sys.path[:0]=['/home/claude/work/shim','/home/claude/research/tools/closure']
import numpy as np,pickle,json,csv
from datetime import datetime,timezone
from evaluate import F
from dataset import DATA,FLOOD,HOUR,status_class
from storm_inputs import county
B='/mnt/project-files/floodplain/noaa-benchmark/';LAG=360
T=dict(np.load(B+'data/truth.npz'));PT=dict(np.load(B+'data/points.npz'));hours=T['hours'];H,P=T['eligible'].shape
b=pickle.load(open('/home/claude/work/base.pkl','rb'));t,z=b['t'],b['z'];del b
assert list(t['ids'])==list(T['ids'].astype(str))
h0=np.searchsorted(hours,t['hour']);p0=t['point']
def grid(v,fill=np.nan): g=np.full((H,P),fill,'f4');g[h0,p0]=v;return g
fe=pickle.load(open('/home/claude/work/feats.pkl','rb'));assert (fe['hours']==hours).all()
hx,pt=np.nonzero(T['eligible']);y=T['closes'][hx,pt];call=hours+LAG
az=hours-7*HOUR;dayH=az//86400;yrH=az.astype('datetime64[s]').astype('datetime64[Y]').astype(int)+1970;yr=yrH[hx]
lat,lon=t['lat'],t['lon'];dist=np.hypot((lat[:,None]-lat)*111,(lon[:,None]-lon)*94)
hist=json.loads((DATA/'history.json').read_text());col={k:i for i,k in enumerate(t['ids'])}
ev=[(max(h['time'],h['created'])/1000,h['time']/1000,col[h['parent']],status_class(h['status'])) for h in hist if h['event'] in FLOOD and h['parent'] in col and h['time'] and h['created']]
# auxiliary label from the same county record: any flood report (caution or closed) in the hour after the call
yu=np.zeros((H,P),bool)
for k,tm,s,c in ev:
    if c:
        i=np.searchsorted(call,tm,side='left')-1
        if i>=0 and tm-call[i]<=3600: yu[i,s]=True
yu=yu[hx,pt]|y
def prior(skip):
    """earlier report days per site, newest 7 days hidden; for training years after `skip`, that year's reports are hidden too"""
    D0,D1=int(dayH.min())-120,int(dayH.max())+1;out={};eyr=(np.arange(D0,D1)).astype('datetime64[D]').astype('datetime64[Y]').astype(int)+1970
    for c,n in((2,'closed'),(1,'caution')):
        g=np.zeros((D1-D0,P),'f4')
        for k,tm,s,cc in ev:
            a=int((k-7*HOUR)//86400)
            if cc==c and D0<=a<D1: g[a-D0,s]=1
        j=np.clip(dayH-7-D0,0,None);full=np.cumsum(g,0)[j]
        if skip: full=full-np.cumsum(g*(eyr==skip)[:,None],0)[j]*((yrH>skip)&(yrH<2025))[:,None]
        out[n]=full
    return out
rn=grid(t['X'][:,F['rain_1h_near']]);r=(np.nan_to_num(rn)>=10).astype('f4');ud,di=np.unique(dayH,return_inverse=True);g=np.zeros((len(ud),P),'f4');np.maximum.at(g,di,r)
expo=np.r_[np.zeros((1,P),'f4'),np.cumsum(g,0)][np.searchsorted(ud,dayH-7,side='left')]
near5=np.exp(-dist/4);near5/=near5.sum(0)
G={k:grid(t['X'][:,F[k]]) for k in ['rain_1h','rain_prev_1h_near','rain_3h_near','rain_72h','flash_crest_near','flash_crest_rise','flash_ffg_near','gauge_flow','gauge_rise']};G['rain_1h_near']=rn
G.update({k:grid(z[k]) for k in ['height','relief','valley','area','area_prior','rain_store','crest_store']})
G.update({k:v for k,v in county(list(t['ids']),call,dist,hist).items() if not k.startswith('prior')})  # county records posted by the call
del t,z
# reports in the last hour, 3 hours and since midnight before, closed only, and the newest report nearby
post=np.array(sorted((k,s,c) for k,tm,s,c in ev if c));K5=np.exp(-dist/5)
for n,w in(('rep_1h',1),('rep_6h',6),('rep_24h',24)):
    q=np.zeros((H,P),'f4');qc=q.copy()
    for k,s,c in post:
        i,j=np.searchsorted(call,[k,k+w*3600]);q[i:j]+=K5[int(s)];qc[i:j]+=c==2
    G[n+'_5km']=q
    if w==6: G['closed_6h_county']=qc
# National Weather Service flash flood warnings in force at the call, and hours since one covered the point
def inside(poly):
    x,yy=np.array(poly).T;c=np.zeros(P,bool)
    for i in range(len(x)):
        j=i-1;cr=(yy[i]>lat)!=(yy[j]>lat);c^=cr&(lon<(x[j]-x[i])*(lat-yy[i])/np.where(yy[j]==yy[i],1,yy[j]-yy[i])+x[i])
    return c
ts=lambda s:datetime.strptime(s,'%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc).timestamp()
age=np.full((H,P),np.nan,'f4');on=np.zeros((H,P),'f4');end=on.copy()
for w in csv.DictReader(open(B+'fetch/nws_warnings.csv')):
    if (w['year'],w['eventid'])==('2021','61'): continue
    m=inside([tuple(map(float,q.split())) for q in w['polygon'].split(';')])
    if not m.any(): continue
    a,e=ts(w['issue_utc']),ts(w['expire_utc']);f=(call>=a)&(call<e);on[np.ix_(f,m)]+=1
    l=(call>=a)&(call<e+6*3600);sub=np.ix_(l,m);age[sub]=np.fmin(age[sub],((call[l]-a)/3600)[:,None])
G['warn_on'],G['warn_age']=on,age;G['warn_near']=(on>0).astype('f4')@near5
for k,v in fe['f'].items(): G['n_'+k]=v[:,:P]
c=np.zeros(P);hs=np.zeros((H,P),'f4')
for i,h in enumerate(hours):
    if i==0 or h-hours[i-1]!=3600:c[:]=0
    c=.84*c+np.nan_to_num(fe['f']['hp_near'][i,:P]);hs[i]=c
G['n_hp_store']=hs
names=list(G)+['hour_sin','hour_cos','month']+['s_'+k for k in fe['static']]+['prior_closed','prior_caution','near_closed','near_caution','rate_closed','near_rate']
X=np.empty((len(y),len(names)),'f4');j=0
for k in list(G): X[:,j]=G.pop(k)[hx,pt];j+=1
lh=(hours//3600-7)%24;mo=az.astype('datetime64[s]').astype('datetime64[M]').astype(int)%12+1
for v in(np.sin(lh*np.pi/12),np.cos(lh*np.pi/12),mo): X[:,j]=v[hx];j+=1
for v in fe['static'].values(): X[:,j]=v[:P][pt];j+=1
NB=j;del fe
def set_prior(skip):
    q=prior(skip);c,a=q['closed'],q['caution']
    for j,g in enumerate([c,a,c@near5,a@near5,(c+.1)/(expo+5),(c@near5+.1)/(expo@near5+5)]): X[:,NB+j]=g[hx,pt]
