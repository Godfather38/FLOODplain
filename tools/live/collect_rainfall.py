"""Public MRMS ingestion for a prepared live case. Archive downloads are cached.

Historical causal replay requires recorded availability times; current download
time is never passed off as historical publication time.
"""
import sys,json,time,hashlib,gzip
from pathlib import Path
from datetime import datetime,timedelta,timezone
from urllib.request import urlopen
import numpy as np
import xarray as xr
import eccodes
from scipy.ndimage import map_coordinates
from pyproj import Transformer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rainfall_forcing import conservative_mrms_weights,area_remap
from scipy.sparse import save_npz
from radar import decode,latest_sequence,archive,BASE,STAMP,download

def cached(url,cache):
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    path=cache/(hashlib.sha256(url.encode()).hexdigest()+".gz")
    if not path.exists():
        body=download(url)
        path.write_bytes(body)
    return path.read_bytes()

def qpe(t,cache,product="RadarOnly_QPE_01H"):
    url=t.strftime("https://mtarchive.geol.iastate.edu/%Y/%m/%d/mrms/ncep/")+product+"/"+product+"_00.00_"+t.strftime(STAMP)+".grib2.gz"
    blob=cached(url,cache)
    handle=eccodes.codes_new_from_message(gzip.decompress(blob))
    try:
        if eccodes.codes_get(handle,"Ni")!=7000 or eccodes.codes_get(handle,"Nj")!=3500:
            raise ValueError("Unexpected MRMS QPE grid")
        if eccodes.codes_get(handle,"validityDate")!=int(t.strftime("%Y%m%d")) or eccodes.codes_get(handle,"validityTime")!=int(t.strftime("%H%M")):
            raise ValueError("MRMS accumulation time differs")
        # Every hourly product is used once on its explicit preceding-hour support.
        values=eccodes.codes_get_values(handle).reshape(3500,7000)[2100:2450,1700:2050].copy()
        values[(values<0)|(values>=999)]=np.nan
        return values,url
    finally:eccodes.codes_release(handle)

def build(work,output,cache,gauges=None):
    work=Path(work);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    meta=json.loads((work/"live-case.json").read_text())
    prepared=datetime.fromisoformat(meta["preparedAt"].replace("Z","+00:00")).timestamp()
    if time.time()-prepared>10800: raise ValueError("Prepared live HRRR case is stale; historical availability cannot be inferred")
    with xr.open_dataset(work/"precip_2d.nc") as ds:
        x,y=ds.x.values,ds.y.values
        times=ds.time.values.astype("datetime64[s]").astype("int64")
        values=ds.Precipitation.values
    end=int(datetime.fromisoformat(meta["end"].replace("Z","+00:00")).timestamp())
    start=int(times[0]);records=[]
    def save(a,name,begin,end,available,priority,kind,source,units="mm/hour"):
        p=output/(name+".npy");np.save(p,a)
        records.append(dict(path=p.name,start=int(begin),end=int(end),available_at=available,
            priority=priority,kind=kind,source=source,units=units,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    for k,t in enumerate(times):
        save(values[k],f"hrrr-{k}",t,min(t+3600,end),prepared,0,"forecast","prepared HRRR forcing")
    xx,yy=np.meshgrid(x,y)
    lon,lat=Transformer.from_crs(32612,4326,always_xy=True).transform(xx,yy)
    coords=np.stack([(33.995-lat)*100,(lon+112.995)*100])
    matrix=conservative_mrms_weights(x,y)
    save_npz(output/"area-weights.npz",matrix)
    now=datetime.now(timezone.utc)
    failures=[]
    # Hourly observation substitution, no summing a rolling accumulation twice.
    for t in times:
        finish=datetime.fromtimestamp(int(t)+3600,timezone.utc)
        if finish>now:continue
        try:
            a,url=qpe(finish,cache)
            sampled=area_remap(a,matrix,(len(y),len(x)))
            save(sampled,"mrms-"+str(t),t,t+3600,time.time(),20,"observation",url,"mm")
        except Exception as error:failures.append({"end":finish.isoformat(),"error":str(error)})
    radar=None
    try:
        times=latest_sequence(datetime.now(timezone.utc))
        scan=times[-1]
        interval=(times[1]-times[0]).total_seconds()
        frames=np.stack([decode(cached(BASE+"MRMS_PrecipRate_00.00_"+t.strftime(STAMP)+".grib2.gz",cache),t)
                         for t in times])
        np.save(output/"radar.npy",frames)
        for i in range(2):
            a_time=times[i];b_time=times[i+1]
            values=area_remap((frames[i]+frames[i+1])/2,matrix,(len(y),len(x)))
            save(values,f"radar-history-{i}",a_time.timestamp(),b_time.timestamp(),time.time(),10,
                 "observation","MRMS scan-pair mean; QPE takes priority")
        radar={"path":"radar.npy","area_weights":"area-weights.npz",
               "scan":scan.timestamp(),"available_at":time.time(),"interval_seconds":interval}
    except Exception as error:failures.append({"radar":str(error)})
    gauge_notes={}
    if gauges:
        gauge_records=json.loads(Path(gauges).read_text())
    else:
        try:gauge_records,gauge_notes=county_gauges(x,y)
        except Exception as error:gauge_records=[];gauge_notes={"unavailable":str(error)}
    cutoff=time.time()
    if radar:
        tail_end=min(cutoff,radar["scan"]+120)
        if tail_end>radar["scan"]:
            save(area_remap(frames[-1],matrix,(len(y),len(x))),"radar-tail",radar["scan"],tail_end,
                 radar["available_at"],10,"observation","Latest MRMS rate held for at most two minutes")
    spec={"cutoff":cutoff,"edges":list(range(start,end+1,300)),"records":records,
          "crs":"EPSG:32612","x":x.tolist(),"y":y.tolist(),
          "source_failures":failures,"historical_replay":False,
          "spatial_method":"projected MRMS cell quadrilateral area overlap; solver spatial interpolation remains to validate"}
    if radar:spec["radar"]=radar
    spec["gauges"]=gauge_records
    spec["county_source"]=gauge_notes
    path=output/"bundle.json";path.write_text(json.dumps(spec,indent=2))
    print(json.dumps({"bundle":str(path),"observed_hours":sum(r["kind"]=="observation" for r in records),
                      "fallback_hours":len(failures),"radar":radar is not None}),flush=True)
    return path



def county_gauges(x,y):
    """Screen Pima ALERT hourly totals using the feed's own Arizona creation clock."""
    from snapshot_alert import BASE as ALERT_BASE,UA,AZ,num
    from urllib.request import Request
    with urlopen(Request(ALERT_BASE+"currain.php",headers={"User-Agent":UA}),timeout=60) as response:
        body=json.load(response)
    received=time.time()
    end=datetime.strptime(body["meta"]["created"],"%m-%d-%Y %H:%M").replace(tzinfo=AZ).timestamp()
    if not 0<=received-end<=900:raise ValueError("County snapshot is stale or future dated")
    tx=Transformer.from_crs(4326,32612,always_xy=True)
    out=[]
    for row in body["data"]:
        if row.get("source")!="pima" or row.get("UnderMaintenance"):continue
        rain=row.get("rain") or []
        mm=num(rain[2]) if len(rain)>2 else None
        if mm is None or mm<0:continue
        e,n=tx.transform(float(row["longitude"]),float(row["latitude"]))
        ix=int(np.abs(x-e).argmin());iy=int(np.abs(y-n).argmin())
        if abs(x[ix]-e)>abs(x[1]-x[0])/2 or abs(y[iy]-n)>abs(y[1]-y[0])/2:continue
        try:last=datetime.fromisoformat(row["last_rpt"]).replace(tzinfo=AZ).timestamp()
        except (ValueError,TypeError):continue
        # A stale last report is not proof of functioning dry instrumentation.
        if not 0<=end-last<=3600:continue
        site=str(row["site"])
        out.append(dict(site=site,start=end-3600,end=end,available_at=received,row=iy,column=ix,
                        mm=mm*25.4,quality="screened",withheld=int(hashlib.sha256(site.encode()).hexdigest()[:8],16)%5==0,
                        source=ALERT_BASE+"currain.php",provisional=True))
    return out,{"created":end,"received":received,"eligible_gauges":len(out),"source":"Pima ALERT provisional"}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("work");p.add_argument("output");p.add_argument("cache");p.add_argument("--gauges")
    a=p.parse_args();build(a.work,a.output,a.cache,a.gauges)
