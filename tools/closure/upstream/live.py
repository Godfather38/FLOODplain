#!/usr/bin/env python3
"""1-HOUR PREDICTOR (percent chance of closure in the next hour). NOT the scorecard (1-5 rating), and nothing here feeds it.

Works out the upstream half of the 1-hour predictor for every site in public/storm-sites.js from the newest NOAA radar, and
writes it as JSON. public/storm-model.js blends it with the 47-weight half the phone works out itself. Same inputs, in the
same units, as the training table (design.py); test_live.py checks that on past storms. Needs numpy and Pillow.

    python live.py once OUT.json            newest radar, printed and saved
    python live.py serve OUTDIR MINUTES     every ten minutes for MINUTES, running publish.sh after each
"""
import json,re,subprocess,sys,time,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from grib import decode,SHAPE
HERE=Path(__file__).resolve().parent;H=3600;N=526;GY,GX=SHAPE;NB=12;LAGS=24;STORE=36;DECAY=.84
DAY0=18527   # report-day counts start Sep 22, 2020, as in the training table
Z=dict(np.load(HERE/'model.npz'));META=json.loads(str(Z['meta']));NAMES=[str(n) for n in Z['names']];S=len(Z['lat'])
P=dict(rain='RadarOnly_QPE_01H_00.00',rain15='RadarOnly_QPE_15M_00.00',crest='FLASH_CREST_MAXUNITSTREAMFLOW_00.00',hp='FLASH_HP_MAXUNITSTREAMFLOW_00.00',
       ari='FLASH_QPE_ARIMAX_00.00',ffg='FLASH_QPE_FFG01H_00.00',wet='MultiSensor_QPE_72H_Pass1_00.00')
GAUGES={'09486500':(32.3507,-111.0959),'09486520':(32.4716,-111.3020),'09486055':(32.3028,-111.0114),'09486350':(32.3362,-111.0421),'09487000':(32.0757,-111.3387),'09482500':(32.2212,-110.9818)}
lat,lon=Z['lat'],Z['lon'];rr,cc=Z['rr'].astype(int),Z['cc'].astype(int)
D=np.hypot((lat[:,None]-lat[None,:N])*111,(lon[:,None]-lon[None,:N])*94);SELF=np.eye(S,N,dtype=bool)
near4=np.exp(-D/4);near4/=near4.sum(1,keepdims=True)
logp=lambda p:np.log(np.clip(p,1e-12,1));sig=lambda a:1/(1+np.exp(-a))

def get(url,tries=3,missing_ok=False):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'floodplain-one-hour-predictor','Accept':'application/geo+json, application/json, */*'}),timeout=45).read()
        except urllib.error.HTTPError as e:
            if e.code==404 and missing_ok: return None
            if k==tries-1: raise
        except OSError:
            if k==tries-1: raise
        time.sleep(2*(k+1))

class Grids:
    """MRMS crops around Tucson by product and time, kept for a day so a run fetches only what is new."""
    def __init__(s): s.c={}
    def url(s,p,t): d=datetime.fromtimestamp(t,timezone.utc);return f'https://noaa-mrms-pds.s3.amazonaws.com/CONUS/{P[p]}/{d:%Y%m%d}/MRMS_{P[p]}_{d:%Y%m%d-%H%M%S}.grib2.gz'
    def one(s,k):
        if k not in s.c:
            b=get(s.url(*k),missing_ok=True);s.c[k]=None if b is None else decode(b)[0]
        return s.c[k]
    def load(s,keys):
        with ThreadPoolExecutor(6) as ex: list(ex.map(s.one,keys))
    def prune(s,t):
        for k in [k for k in s.c if k[1]<t-(STORE+2)*H or s.c[k] is None]: del s.c[k]

def near(a,f=np.max): return np.array([f(a[r-1:r+2,c-1:c+2]) for r,c in zip(rr,cc)])
def nmax(a): b=np.where(np.isnan(a),-1,a).max();return b if b>=0 else np.nan
def near_n(a): return np.array([nmax(a[r-1:r+2,c-1:c+2]) for r,c in zip(rr,cc)])
def arrive(v,lagmax=14):
    u=(np.arange(50)+.5)/50;W=np.zeros((lagmax,NB))
    for L in range(lagmax):
        for k in range(NB): ta=(-L-1+u)[:,None]+(k+u)[None]/v;W[L,k]=((ta>0)&(ta<=1)).mean()
    return W
WT={v:arrive(v) for v in(1,2.5)}
def basin(sx,f):
    """km2-weighted sum of a field over each site's upstream area, by 3.6 km distance bin: [bin, site]"""
    i=Z['basin_bin'+sx].astype(int)*S+Z['basin_site'+sx];return np.bincount(i,Z['basin_km2'+sx]*f.ravel()[Z['basin_cell'+sx]],NB*S).reshape(NB,S)

def features(T,call,G,events,gauges,warnings,wet_days):
    """All 75 inputs at every site. T: radar time. call: when the estimate is made. Everything used was posted by then."""
    g=lambda p,t:G.one((p,t));x={};z0=np.zeros(SHAPE,'f4')
    fill=lambda a:z0 if a is None else np.nan_to_num(a)
    # Same rounding as the training tables, because the trees split on exact radar values: three decimals for the
    # point samples, half precision for the map crops.
    r3=lambda a:np.round(np.asarray(a,float),3).astype('f4');half=lambda a:None if a is None else a.astype('f2').astype('f4')
    R=[fill(half(g('rain',T-H*k))) for k in range(LAGS)];ph=np.array([near(r) for r in R]);pt=np.array([r3(near(fill(g('rain',T-H*k)))) for k in range(STORE)])
    x['rain_1h']=r3(fill(g('rain',T))[rr,cc]);x['rain_1h_near']=pt[0];x['rain_prev_1h_near']=pt[1];x['rain_3h_near']=pt[:3].sum(0)
    # FLASH maps were only sampled around rain in training: from an hour before to six hours after 0.2 mm at any county site. Elsewhere they read 0.
    rainy=pt[:,:N].max(1)>=.2;flow=[bool(rainy[max(0,k-1):k+7].any()) for k in range(STORE)];none=np.zeros(S)
    w=DECAY**np.arange(STORE);x['rain_store']=(w[:,None]*pt).sum(0);x['n_rain_6h']=ph[:6].sum(0);x['n_rain_24h']=ph.sum(0)
    mid=((T-7*H)//86400)*86400+7*H;a=g('wet',mid);x['rain_72h']=r3(near_n(a)) if a is not None else np.full(S,np.nan)
    for p,nm in(('crest','crest_store'),('hp','n_hp_store')):
        q=[g(p,T-H*k) for k in range(STORE)]
        if q[0] is None: raise RuntimeError('no current '+p)
        if p=='hp': q=[half(b) for b in q]
        x[nm]=sum(w[k]*np.nan_to_num(r3(near_n(b)) if p=='crest' else near_n(b)) for k,b in enumerate(q) if b is not None and (p=='crest' or flow[k]))+np.zeros(S)
        if p=='crest':
            x['flash_crest_near']=r3(near_n(q[0]));x['n_crest_near']=near_n(half(q[0])) if flow[0] else none;x['flash_crest_rise']=r3(near_n(q[0]))-r3(near_n(q[1])) if q[1] is not None else np.full(S,np.nan)
            h0=half(q[0]);x['n_crest_wide']=np.array([nmax(h0[max(0,r-3):r+4,max(0,c-3):c+4]) for r,c in zip(rr,cc)]) if flow[0] else none
        else: x['n_hp_near']=near_n(q[0]) if flow[0] else none
    for p,nm in(('ffg','flash_ffg_near'),('ari','n_ari_near')): a=g(p,T);x[nm]=(r3(near_n(a)) if p=='ffg' else near_n(half(a)) if flow[0] else none) if a is not None else np.full(S,np.nan)
    # nearby rain, this hour and last, excluding the site itself
    k8=np.where((D<=35)&~SELF,np.exp(-D/8),0)
    for j,nm in((0,'area'),(1,'area_prior')): x[nm]=(k8@pt[j][:N])/np.maximum(k8.sum(1),1e-6)
    # rain over the upstream area and when it reaches the crossing
    for sx in('','_wide'):
        ar=Z['area'+sx];lin=[basin(sx,r).sum(0)/ar for r in R];ex=[basin(sx,r*r/(r+25)) for r in R[:15]]
        x['n_basin_1h'+sx],x['n_basin_3h'+sx],x['n_basin_24h'+sx]=lin[0],sum(lin[:3]),sum(lin)
        for v,W in WT.items():
            for nm,sh in(('next',0),('now',1)): x[f'n_flow_{nm}_v{v}'+sx]=sum(W[L]@ex[L+sh] for L in range(14))/3.6
        x['n_flow_unit'+sx]=x['n_flow_next_v2.5'+sx]/ar**.6
        for n in('area','reach','drop','slope'): x[f's_{n}'+sx]=Z[f's_{n}'+sx]
    # 15-minute rain, and the same rain carried forward an hour by the storm's own movement
    Q=T//900*900;g15=[half(g('rain15',Q-900*k)) for k in range(4)];zero=np.zeros(S)
    for n in('rain15_last','rain15_peak','cast','cast_basin','cast_basin_wide'): x['n_'+n]=zero
    if g15[0] is not None and pt[0][:N].max()>=.2:
        q=[np.nan_to_num(a) for a in g15 if a is not None];n15=np.array([near(a) for a in q]);x['n_rain15_last'],x['n_rain15_peak']=n15[0],n15.max(0);d=(0,0)
        if g15[1] is not None and g15[2] is not None and (q[0]>.25).sum()>20 and (q[2]>.25).sum()>20:
            a=np.log1p(q[0]);b=np.log1p(q[2]);a=a-a.mean();b=b-b.mean();f=(320,400)
            c=np.roll(np.fft.irfft2(np.fft.rfft2(a,f)*np.conj(np.fft.rfft2(b,f)),f),(30,30),(0,1))[:61,:61];m=np.unravel_index(c.argmax(),c.shape);d=((m[0]-30)/2,(m[1]-30)/2)
        f=np.zeros(SHAPE,'f4')
        for k in range(1,5):
            dy,dx=round(d[0]*k),round(d[1]*k);s=np.zeros(SHAPE,'f4');s[max(0,dy):GY+min(0,dy),max(0,dx):GX+min(0,dx)]=q[0][max(0,-dy):GY-max(0,dy),max(0,-dx):GX-max(0,dx)];f+=.85**k*s
        x['n_cast']=near(f,np.mean)
        for sx in('','_wide'): x['n_cast_basin'+sx]=basin(sx,f).sum(0)/Z['area'+sx]
    # the two nearest river gauges: highest flow and highest rise
    dg=np.array([np.hypot((lat-a)*111,(lon-b)*94) for a,b in GAUGES.values()]);ng=np.argsort(dg,0)[:2];fl=np.array([gauges.get(k,(np.nan,np.nan)) for k in GAUGES])
    with np.errstate(all='ignore'):
        f2,r2=fl[ng,0],fl[ng,1];ok=~np.isnan(f2).all(0);okr=~np.isnan(r2).all(0)
        x['gauge_flow']=np.log1p(np.where(ok,np.nanmax(np.where(np.isnan(f2),-1,f2),0),np.nan));x['gauge_rise']=np.log1p(np.maximum(0,np.where(okr,np.nanmax(np.where(np.isnan(r2),-1e9,r2),0),np.nan)))
    # county reports posted by the call
    state=np.zeros(N,int);last=np.zeros(N);rep=[];day=(T-7*H)//86400;cnt={1:np.zeros(N),2:np.zeros(N)}
    for s,ev in enumerate(events):
        days={1:set(),2:set()}
        for t,c in sorted(ev):
            if t>call: break
            state[s],last[s]=c,t
            if c:
                rep.append((t,s,c)) if call-t<=24*H else None
                if DAY0<=(t-7*H)//86400<=day-7: days[c].add((t-7*H)//86400)
        for c in(1,2): cnt[c][s]=len(days[c])
    ca=state==1;x['caution']=np.r_[ca.astype(float),np.zeros(S-N)];x['fresh_caution']=np.r_[ca*np.exp(-np.maximum(0,call-last)/(4*H)),np.zeros(S-N)]
    k12=np.where(SELF,0,np.exp(-D/12));x['closed_near']=k12@(state==2);x['caution_near']=k12@ca
    R3=[(t,s) for t,s,c in rep if call-t<3*H];x['recent_county']=np.full(S,sum(np.exp(-(call-t)/H) for t,s in R3));x['recent_local']=sum((np.exp(-(call-t)/H)*np.exp(-D[:,s]/10) for t,s in R3),np.zeros(S))
    for n,h in((1,'rep_1h_5km'),(6,'rep_6h_5km'),(24,'rep_24h_5km')): x[h]=sum((np.exp(-D[:,s]/5) for t,s,c in rep if call-t<n*H),np.zeros(S))
    x['closed_6h_county']=np.full(S,float(sum(c==2 for t,s,c in rep if call-t<6*H)))
    c,a=cnt[2],cnt[1];expo=np.bincount(wet_days[1][wet_days[0]<day-7],minlength=N).astype(float);pad=lambda v:np.r_[v,np.zeros(S-N)];own=np.r_[expo,expo[D[N:].argmin(1)]]
    x['prior_closed'],x['prior_caution'],x['near_closed'],x['near_caution']=pad(c),pad(a),near4@c,near4@a;x['rate_closed']=(pad(c)+.1)/(own+5);x['near_rate']=(near4@c+.1)/(near4@expo+5)
    # Weather Service flash flood warnings in force at the call
    on=np.zeros(S);age=np.full(S,np.nan)
    for poly,a,b in warnings:
        if not a<=call<b+6*H: continue
        m=inside(poly);on[m]+=call<b;age[m]=np.fmin(age[m],(call-a)/H)
    x['warn_on'],x['warn_age'],x['warn_near']=on,age,near4@(on[:N]>0)
    lh=(T//H-7)%24;x['hour_sin'],x['hour_cos']=[np.full(S,f(lh*np.pi/12)) for f in(np.sin,np.cos)];x['month']=np.full(S,float(datetime.fromtimestamp(T-7*H,timezone.utc).month))
    x['height'],x['relief'],x['valley']=Z['terrain'].T
    return np.stack([x[n] for n in NAMES],1).astype('f4')

def inside(poly):
    px,py=np.array(poly).T;c=np.zeros(S,bool)
    for i in range(len(px)):
        j=i-1;cr=(py[i]>lat)!=(py[j]>lat);c^=cr&(lon<(px[j]-px[i])*(lat-py[i])/np.where(py[j]==py[i],1,py[j]-py[i])+px[i])
    return c
def margin(k,X):
    f,c,l,v,r=[Z[f'{k}_{n}'] for n in 'fclvr'];i=np.broadcast_to(r,(len(X),len(r))).copy();row=np.arange(len(X))[:,None]
    while True:
        go=f[i]>=0
        if not go.any(): break
        q=X[row,np.maximum(f[i],0)];right=np.where(np.isnan(q),v[i]==0,~(q<c[i]));i=np.where(go,l[i]+right,i)
    return c[i].astype(float).sum(1)/META[k]['n']+META[k]['base']
def trees(X): return (margin('D_log',X)+logp(sig(margin('U_log',X)))+logp(sig(margin('C',X))))/2
def both(X):
    """Upstream half with the site taken as not at Caution, and as at Caution. County sites keep their real caution age."""
    out=[]
    for c in(0,1):
        Y=X.copy();i,j=NAMES.index('caution'),NAMES.index('fresh_caution');real=Y[:,i]==c;Y[:,i]=c;Y[~real,j]=0;out.append(trees(Y))
    return out

# ---- live sources
def js_sites(): return json.loads(re.search(r'SITES = (\[.*?\n\])',(HERE/'../../../public/storm-sites.js').read_text(),re.S).group(1))
def js_events():
    s=(HERE/'../../../public/storm-events.js').read_text();return int(re.search(r'FROM = (\d+)',s).group(1)),[[(t/1000,c) for t,c in e] for e in json.loads(re.search(r'EVENTS = (\[.*\])',s,re.S).group(1))]
def status(s): s=(s or '').strip().lower();return 2 if s.startswith(('closed','road closed')) else 1 if s.startswith(('proceed','road open with')) else 0
def county():
    since,ev=js_events();ids={s[0]:i for i,s in enumerate(js_sites()[:N])};off=0
    while True:
        q=dict(where="CreationDate >= TIMESTAMP '2026-12-14 00:00:00'",outFields='parentglobalid,_event,_status,_date_time,CreationDate',orderByFields='objectid',returnGeometry='false',resultOffset=off,resultRecordCount=1000,f='json')
        b=json.loads(get('https://services2.arcgis.com/UTBp78iglGpbqp1B/arcgis/rest/services/Road_Closures_viewPAG/FeatureServer/1/query?'+urllib.parse.urlencode(q)))
        if 'features' not in b: raise RuntimeError('county history')
        for a in(f['attributes'] for f in b['features']):
            i=ids.get((a['parentglobalid'] or '').lower().strip('{}'))
            if i is not None and a['_event'] in('Flooding','Ponding Area (Hazard)','Ponding Area Hazard') and a['_date_time'] and (a['CreationDate'] or 0)>=since: ev[i].append((max(a['_date_time'],a['CreationDate'])/1000,status(a['_status'])))
        off+=len(b['features'])
        if not b.get('exceededTransferLimit') or not b['features']: return ev
def flows(s):
    """Recent flow at one USGS gauge as (time, cfs): the service the site itself uses, then USGS's older one."""
    try:
        q=urllib.parse.urlencode(dict(f='json',monitoring_location_id='USGS-'+s,parameter_code='00060',time='PT6H',limit=500,skipGeometry='true',properties='time,value,parameter_code'))
        v=[(f['properties']['time'],f['properties']['value']) for f in json.loads(get('https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/items?'+q))['features']]
    except Exception as e: print('gauge',s,repr(e)[:100]);v=[]
    if not v:
        b=json.loads(get(f'https://waterservices.usgs.gov/nwis/iv/?sites={s}&parameterCd=00060&period=PT6H&format=json'));v=[(p['dateTime'],p['value']) for q in b['value']['timeSeries'] for w in q['values'] for p in w['value']]
    return sorted((datetime.fromisoformat(t.replace('Z','+00:00')).timestamp(),float(x)) for t,x in v if x is not None and float(x)>=0)
def river(T):
    """Same rule as the phone: last reading at most 2 h old, and the last one at least an hour before it."""
    out={}
    for s in GAUGES:
        try: v=[p for p in flows(s) if p[0]<=T]
        except Exception as e: print('gauge',s,repr(e)[:100]);continue
        e=[p for p in v if p[0]<=v[-1][0]-H] if v else []
        if e and T-v[-1][0]<=2*H and v[-1][0]-e[-1][0]<=2*H: out[s]=(v[-1][1],(v[-1][1]-e[-1][1])/((v[-1][0]-e[-1][0])/H))
        else: print('gauge',s,'no usable flow,',len(v),'readings')
    return out
def alerts(feats):
    """One entry per Tucson-office flash flood warning from its updates: outline, first issued, and when it ended or will end."""
    w={}
    for f in feats:
        p=f['properties'];v=next((m for s in(p.get('parameters') or {}).get('VTEC',[]) if (m:=re.search(r'/O\.(\w{3})\.KTWC\.FF\.W\.(\d{4})\.',s))),None)
        if not v or not f.get('geometry'): continue
        ts=lambda k:datetime.fromisoformat(p[k]).timestamp();e=w.setdefault(v[2]+p['sent'][:4],dict(a=np.inf,sent=-1,b=0,poly=None));sent=ts('sent')
        if sent<e['a']: e['a'],e['poly']=sent,f['geometry']['coordinates'][0]
        if sent>e['sent']: e['sent']=sent;e['b']=sent if v[1] in('CAN','EXP') else ts('ends' if p.get('ends') else 'expires')
    return [(e['poly'],e['a'],e['b']) for e in w.values()]
def warned(call):
    s=datetime.fromtimestamp(call-14*H,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ');q=urllib.parse.urlencode(dict(area='AZ',event='Flash Flood Warning',start=s))
    return alerts(json.loads(get('https://api.weather.gov/alerts?'+q))['features'])

def run(G,T,call,wet):
    p=[(k,T-H*i) for i in range(STORE) for k in('rain','crest','hp')]+[('rain15',T//900*900-900*i) for i in range(4)]+[('ari',T),('ffg',T),('wet',((T-7*H)//86400)*86400+7*H)]
    G.load(p)
    if G.one(('rain',T)) is None or sum(G.one(('rain',T-H*i)) is None for i in range(LAGS))>2: raise RuntimeError('radar rain missing')
    ga=river(T);X=features(T,call,G,county(),ga,warned(call),wet);m0,m1=both(X)
    return dict(what='1-hour predictor, upstream half (log odds). Percent chance of closure, not the 1-5 scorecard.',schema='upstream-v1-675',time=T*1000,made=int(call*1000),gauges={k:round(v[0],1) for k,v in ga.items()},open=[round(float(v),3) for v in m0],caution=[round(float(v),3) for v in m1]),X
def newest(now):
    """Newest ten-minute mark with both radar rain and FLASH posted."""
    t=int(now)//600*600
    for k in range(4):
        u=Grids()
        if all(get(u.url(p,t-600*k),missing_ok=True) for p in('crest','hp','rain')): return t-600*k
    raise RuntimeError('no radar in the last 40 minutes')
def main():
    mode,out=sys.argv[1:3];G=Grids();wet=(Z['wet_day'],Z['wet_site'])
    extra=Path(out if mode=='serve' else '.')/'wet.json'
    if mode=='serve' and extra.exists(): e=json.loads(extra.read_text());wet=tuple(np.r_[a,np.array(b,int)] for a,b in zip(wet,e))
    if mode=='once':
        d,X=run(G,newest(time.time()),time.time(),wet);Path(out).write_text(json.dumps(d,separators=(',',':')));m=np.array(d['open']);print(datetime.fromtimestamp(d['time']/1000,timezone.utc),'median',np.median(m),'highest',m.max());print({n:round(float(np.nanmax(X[:,i])),3) for i,n in enumerate(NAMES) if np.isfinite(X[:,i]).any()});return
    end=time.time()+60*float(sys.argv[3]);done=0
    while time.time()<end:
        try:
            T=newest(time.time())
            if T!=done:
                d,X=run(G,T,time.time(),wet);hit=np.flatnonzero(X[:N,NAMES.index('rain_1h_near')]>=10);day=(T-7*H)//86400
                new=[s for s in hit if not((wet[0]==day)&(wet[1]==s)).any()];wet=(np.r_[wet[0],np.full(len(new),day)],np.r_[wet[1],np.array(new,int)])
                k=len(Z['wet_day']);extra.write_text(json.dumps([wet[0][k:].tolist(),wet[1][k:].tolist()]))
                (Path(out)/'upstream.json').write_text(json.dumps(d,separators=(',',':')));subprocess.run(['bash',str(HERE/'publish.sh'),out],check=True);done=T;G.prune(T);print(datetime.now(timezone.utc).strftime('%H:%M'),'published',datetime.fromtimestamp(T,timezone.utc).strftime('%H:%M'),'highest',max(d['open']),flush=True)
        except Exception as e: print(datetime.now(timezone.utc).strftime('%H:%M'),'skipped:',repr(e)[:200],flush=True)
        time.sleep(60)
if __name__=='__main__': main()
