"""Apply rainfall to an isolated, already prepared coarse or all-route case.

The existing runners still acquire NWM boundaries. This command never publishes.
"""
import argparse, hashlib, json, shutil, struct, time
from pathlib import Path
import numpy as np
from rainfall_forcing import prepare

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def inputs(path):
    return {s.split("=",1)[0].strip():s.split("=",1)[1].strip()
            for s in (path/"sfincs.inp").read_text().splitlines() if "=" in s}

def set_inputs(path, values):
    lines=(path/"sfincs.inp").read_text().splitlines()
    result=[]
    for line in lines:
        key=line.split("=",1)[0].strip()
        if key in values: line=f"{key:<20} = {values.pop(key)}"
        result.append(line)
    result.extend(f"{k:<20} = {v}" for k,v in values.items())
    (path/"sfincs.inp").write_text("\n".join(result)+"\n")

def apply_case(source, destination, bundle, mode="C"):
    source,destination=Path(source).resolve(),Path(destination).resolve()
    if source==destination or source in destination.parents:
        raise ValueError("Destination must be a separate case directory")
    if destination.exists(): raise FileExistsError("Refuse to overwrite an existing case")
    shutil.copytree(source,destination,ignore=shutil.ignore_patterns(
        "sfincs_map.nc","sfincs_his.nc","sfincs.log","solver.log","*.rst"))
    # Geometry, boundary inflows and parameters must remain byte-for-byte identical.
    protected={p.name:sha(p) for p in destination.iterdir()
               if p.is_file() and p.name not in ("sfincs.inp","precip_2d.nc","live-case.json")}
    spec=json.loads(Path(bundle).read_text())
    cfg=inputs(destination)
    from datetime import datetime,timezone
    parse=lambda s:datetime.strptime(s,"%Y%m%d %H%M%S").replace(tzinfo=timezone.utc).timestamp()
    if spec["edges"][0]!=parse(cfg["tstart"]) or spec["edges"][-1]!=parse(cfg["tstop"]):
        raise ValueError("Rainfall bundle does not cover exact solver window")
    result=prepare(bundle,destination/"precip_2d.nc",destination/"precip_2d.nc",mode)
    set_inputs(destination,{"amprblock":"1","dtmapout":"300","dtout":"300",
                            "dtwnd":cfg.get("dtwnd","1800") if mode=="A" else "300","dtrstout":"3600"})
    changed=[p for p,digest in protected.items() if sha(destination/p)!=digest]
    if changed: raise ValueError("Protected inputs changed: "+str(changed))
    result["protected_input_hashes"]=protected
    result["output_interval_seconds"]=300
    result["production_publish"]=False
    live_meta=destination/"live-case.json"
    if live_meta.exists():
        meta=json.loads(live_meta.read_text())
        meta["method"]="Experimental MRMS observed history with eligible Pima gauge bias correction, HRRR gap filling, and local radar/HRRR forecast blending. See experimental-rainfall.json."
        meta["rainfallForcing"]={k:result.get(k) for k in ("mode","cutoff","scan","radarIncluded","county_gauge_checks")}
        live_meta.write_text(json.dumps(meta,indent=2))
    (destination/"experimental-rainfall.json").write_text(json.dumps(result,indent=2))
    return result

def restart_check(case, restart, manifest):
    """Fail closed unless matching engine, model, state time and infiltration were validated."""
    case=Path(case); m=json.loads(Path(manifest).read_text()); cfg=inputs(case)
    if m.get("continuous_split_validation")!="passed":
        raise ValueError("Continuous/split solver equivalence not validated")
    if cfg.get("inftype", "").lower() == "cna" or ("scsfile" in cfg and "smaxfile" not in cfg):
        raise ValueError("Legacy Curve Number infiltration does not preserve its soil state")
    with open(restart,"rb") as f: header=f.read(12)
    if len(header)!=12: raise ValueError("Truncated restart")
    _,kind,_=struct.unpack("<iii",header)
    expected=m.get("restart_type")
    if kind!=expected or kind not in (1,4,5,6): raise ValueError("Restart state type mismatch")
    for name,digest in m["model_hashes"].items():
        if sha(case/name)!=digest: raise ValueError("Restart geometry or parameters changed")
    if sha(restart)!=m["restart_sha256"]: raise ValueError("Restart checksum differs")
    if m["time"]!=cfg["tstart"]: raise ValueError("Restart time differs from start")
    return m

def trigger(radar_prediction_mm, hrrr_prediction_mm, last_started, now, busy=False, threshold=1):
    if busy or now-last_started<300: return False
    def peak(a):
        a=np.asarray(a,dtype=float); valid=a[np.isfinite(a)]
        return float(valid.max()) if len(valid) else None
    radar,hrrr=peak(radar_prediction_mm),peak(hrrr_prediction_mm)
    return any(v is not None and v>=threshold for v in (radar,hrrr))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source");p.add_argument("destination");p.add_argument("bundle")
    p.add_argument("--mode",choices=["A","B","C"],default="C")
    a=p.parse_args()
    print(json.dumps(apply_case(a.source,a.destination,a.bundle,a.mode)))
