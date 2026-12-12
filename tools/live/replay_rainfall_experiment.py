"""Causal archived A/B/C replay using original HRRR, MRMS and NWM files.

Archive Last-Modified must precede the cutoff. Missing inputs stop the case.
No present-day NWPS response or NWM retrospective substitutes for original flows.
"""
import sys,json,time,hashlib,io,shutil,subprocess
from pathlib import Path
from datetime import datetime,timedelta,timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import xarray as xr
import h5py
from scipy.sparse import save_npz
import run_live_sfincs as live
from rainfall_forcing import conservative_mrms_weights,area_remap
from experimental_case import apply_case,set_inputs,inputs
from collect_rainfall import qpe
from radar import decode,STAMP

def replay(source,root,cutoff_text,cycle_text,case_name=None,cache_path=None):
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    cutoff=datetime.fromisoformat(cutoff_text.replace("Z","+00:00"))
    cycle=datetime.fromisoformat(cycle_text.replace("Z","+00:00"))
    start=cycle-timedelta(hours=45);end=cycle+timedelta(hours=18)
    cache=root/"cache";cache.mkdir(exist_ok=True)
    if cache_path: cache=Path(cache_path).resolve()
    if case_name:
        from run_live_all_route import case_entry
        live.REACHES=[(i["reachId"],"registry inlet") for i in case_entry(case_name)["inlets"]]
    receipts=[]
    def fetch(url,headers=None,tries=1):
        key=hashlib.sha256((url+str(headers)).encode()).hexdigest()
        p=cache/key;mp=cache/(key+".json")
        if not p.exists():
            with urlopen(Request(url,headers=headers or {}),timeout=60) as response:
                modified=response.headers.get("Last-Modified")
                if not modified:raise ValueError("Missing archive availability: "+url)
                available=parsedate_to_datetime(modified)
                if available>cutoff:raise ValueError("Not available by cutoff: "+url+" at "+modified)
                blob=response.read()
                receipt={"url":url,"available_at":available.timestamp(),"sha256":hashlib.sha256(blob).hexdigest()}
            p.write_bytes(blob);mp.write_text(json.dumps(receipt))
        receipt=json.loads(mp.read_text())
        if receipt["available_at"]>cutoff.timestamp():raise ValueError("Cached source is from future")
        receipts.append(receipt)
        return p.read_bytes()
    live.get=fetch
    base=root/"prepared"
    if base.exists():
        cfg=inputs(base)
        if cfg["tstart"]!=start.strftime("%Y%m%d %H%M%S") or cfg["tstop"]!=end.strftime("%Y%m%d %H%M%S"):
            raise ValueError("Existing replay has a different simulation window")
    else:
        shutil.copytree(source,base,ignore=shutil.ignore_patterns(
            "sfincs_map.nc","sfincs_his.nc","sfincs.log","solver.log","*.rst"))
    set_inputs(base,{"tref":start.strftime("%Y%m%d %H%M%S"),"tstart":start.strftime("%Y%m%d %H%M%S"),
                    "tstop":end.strftime("%Y%m%d %H%M%S"),"t0out":"0"})
    with xr.open_dataset(base/"precip_2d.nc") as ds:
        x,y=ds.x.values,ds.y.values
    lon,lat=live.utm_to_lonlat(*np.meshgrid(x,y))
    folder=root/"forcing";folder.mkdir(exist_ok=True)
    records=[]
    def save(a,name,a_time,b_time,available,priority,kind,url,units):
        p=folder/(name+".npy");np.save(p,a)
        records.append(dict(path=p.name,start=int(a_time.timestamp()),end=int(b_time.timestamp()),
            available_at=available,priority=priority,kind=kind,source=url,units=units,
            sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    def hrrr(k):
        t=start+timedelta(hours=k);c,lead=(t,1) if t<cycle else (cycle,k-45+1)
        a,la,lo=live.apcp_hour(c,lead)
        return k,live.regrid(a,la,lo,lat,lon),t
    for k,a,t in map(hrrr,range(63)):
        save(a,f"hrrr-{k}",t,t+timedelta(hours=1),cutoff.timestamp(),0,"forecast","HRRR; exact archive receipts recorded separately","mm")
    print("HRRR prepared",flush=True)
    matrix=conservative_mrms_weights(x,y);save_npz(folder/"area-weights.npz",matrix)
    import collect_rainfall
    collect_rainfall.cached=lambda url,unused:fetch(url)
    for k in range(63):
        a_time=start+timedelta(hours=k);b_time=a_time+timedelta(hours=1)
        if b_time>cutoff:continue
        try:
            a,url=qpe(b_time,cache)
            save(area_remap(a,matrix,(len(y),len(x))),f"mrms-{k}",a_time,b_time,cutoff.timestamp(),20,"observation",url,"mm")
        except Exception as error:
            print("MRMS fallback",b_time.isoformat(),str(error),flush=True)
    scan=(cutoff-timedelta(minutes=4)).replace(second=0,microsecond=0)
    scan-=timedelta(minutes=scan.minute%2)
    frames=[]
    for minutes in (16,8,0):
        t=scan-timedelta(minutes=minutes)
        u=t.strftime("https://mtarchive.geol.iastate.edu/%Y/%m/%d/mrms/ncep/PrecipRate/PrecipRate_00.00_%Y%m%d-%H%M%S.grib2.gz")
        frames.append(decode(fetch(u),t))
    np.save(folder/"radar.npy",np.stack(frames))
    def boundary(k):
        t=start+timedelta(hours=k)
        if t<=cycle:
            path=t.strftime("nwm.%Y%m%d/analysis_assim/nwm.t%Hz.analysis_assim.channel_rt.tm00.conus.nc")
        else:
            lead=int((t-cycle).total_seconds()/3600)
            path=cycle.strftime("nwm.%Y%m%d/short_range/nwm.t%Hz.short_range.channel_rt.")+f"f{lead:03d}.conus.nc"
        url="https://storage.googleapis.com/national-water-model/"+path
        blob=fetch(url)
        with h5py.File(io.BytesIO(blob)) as f:
            ids=f["feature_id"][:];flow=f["streamflow"]
            units=flow.attrs["units"];units=units.decode() if isinstance(units,bytes) else str(units)
            if units!="m3 s-1":raise ValueError("NWM flow units differ")
            out=[]
            for reach,_ in live.REACHES:
                at=np.flatnonzero(ids==int(reach))
                if len(at)!=1:raise ValueError("Missing or duplicate NWM reach")
                v=float(flow[int(at[0])])
                if v==float(flow.attrs.get("_FillValue",-9999)) or not np.isfinite(v) or v<0:
                    raise ValueError("Invalid NWM flow")
                out.append(v*float(flow.attrs.get("scale_factor",1))+float(flow.attrs.get("add_offset",0)))
            # Preserve actual source valid time; don't relabel unrelated output.
            ft=f["time"];unit=ft.attrs["units"];unit=unit.decode() if isinstance(unit,bytes) else str(unit)
            if unit!="minutes since 1970-01-01 00:00:00 UTC":raise ValueError("Unsupported NWM time")
            if abs(float(np.asarray(ft).ravel()[0])*60-t.timestamp())>1:raise ValueError("NWM valid time differs")
        return k,out
    with ThreadPoolExecutor(4) as pool:flows=list(pool.map(boundary,range(64)))
    (base/"sfincs.dis").write_text("\n".join(str(k*3600)+" "+" ".join(map(str,q)) for k,q in flows)+"\n")
    spec=dict(cutoff=cutoff.timestamp(),edges=list(range(int(start.timestamp()),int(end.timestamp())+1,300)),
              crs="EPSG:32612",x=x.tolist(),y=y.tolist(),records=records,
              radar=dict(path="radar.npy",area_weights="area-weights.npz",scan=scan.timestamp(),
                         available_at=cutoff.timestamp(),interval_seconds=480))
    bundle=folder/"bundle.json";bundle.write_text(json.dumps(spec))
    (root/"archive-receipts.json").write_text(json.dumps(receipts,indent=2))
    reports=[]
    for mode in ("A","B","C"):
        case=root/mode
        if case.exists():
            # Resume an already-running native solve instead of restarting its cold spin-up.
            active=[]
            for cid in subprocess.check_output(["docker","ps","-q"],text=True).split():
                info=json.loads(subprocess.check_output(["docker","inspect",cid],text=True))[0]
                own=any(m["Destination"]=="/work" and m["Source"].replace(chr(92),"/").lower().endswith("/"+root.name.lower()) for m in info["Mounts"])
                if own and info["Config"]["WorkingDir"]=="/work/"+mode:active.append(cid)
            if len(active)>1:raise ValueError("Duplicate active solver for this case")
            if active:
                print("Waiting for existing solver "+mode,flush=True)
                subprocess.run(["docker","wait",active[0]],check=True,capture_output=True,text=True)
            native=case/"sfincs.log"
            if not native.exists() or "Simulation finished" not in native.read_text(errors="replace"):
                raise ValueError("Existing case is incomplete and has no active solver; retained for inspection")
            (case/"solver.log").write_text(native.read_text(errors="replace"))
            meta=json.loads((case/"experimental-rainfall.json").read_text())
            reports.append(dict(mode=mode,wall_seconds=None,radar_included=meta["radarIncluded"],road_accuracy=None,
                                resumed_existing_solver=True))
            (root/"replay-results.json").write_text(json.dumps(reports,indent=2))
            continue
        meta=apply_case(base,case,bundle,mode)
        began=time.perf_counter()
        command=["docker","run","--rm","--network","none","--cpus","2","--mount",
                 f"type=bind,source={root},target=/work","--mount",
                 f"type=bind,source={Path(source).resolve().parent/'engine'},target=/engine,readonly",
                 "--workdir","/work/"+mode,"--env","OMP_NUM_THREADS=2",
                 "floodplain-local-sfincs-20261206","/engine/sfincs"]
        result=subprocess.run(command,capture_output=True,text=True)
        (case/"solver.log").write_text(result.stdout+result.stderr)
        if result.returncode or "Simulation finished" not in result.stdout:raise RuntimeError(result.stderr+" SFINCS incomplete")
        reports.append(dict(mode=mode,wall_seconds=time.perf_counter()-began,radar_included=meta["radarIncluded"],
                            road_accuracy=None))
        (root/"replay-results.json").write_text(json.dumps(reports,indent=2))
        print(json.dumps(reports[-1]),flush=True)
    return reports
if __name__=="__main__":
    if sys.argv[-1].startswith("--wait-pids="):
        pids=[int(p) for p in sys.argv.pop().split("=",1)[1].split(",")]
        subprocess.run(["powershell","-NoProfile","-Command",
                        "Wait-Process -Id "+",".join(map(str,pids))+" -ErrorAction SilentlyContinue"],check=False)
    try:replay(*sys.argv[1:])
    except Exception as error:
        root=Path(sys.argv[2]);root.mkdir(parents=True,exist_ok=True)
        (root/"blocked.json").write_text(json.dumps({"error":str(error),"complete":False},indent=2))
        raise
