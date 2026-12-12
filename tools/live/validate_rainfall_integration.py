"""One real-model integration check; no synthetic rainfall or road-accuracy claims."""
import sys,json,time,hashlib,subprocess
from pathlib import Path
import numpy as np
import xarray as xr
from experimental_case import apply_case
from rainfall_forcing import STEP

def run(root):
    root=Path(root).resolve()
    source=root/"baseline"
    bundle_dir=root/"saved-forcing";bundle_dir.mkdir(exist_ok=True)
    with xr.open_dataset(source/"precip_2d.nc") as ds:
        stamps=ds.time.values.astype("datetime64[s]").astype("int64")
        p=ds.Precipitation.values
        start=int(stamps[0]);end=int(stamps[-1]+3600)
        records=[]
        for k,t in enumerate(stamps):
            file=bundle_dir/f"hour-{k}.npy";np.save(file,p[k])
            records.append({"path":file.name,"start":int(t),"end":int(t+3600),
                "available_at":start,"priority":0,"units":"mm/hour","kind":"forecast",
                "source":"saved-case integration fixture; not an as-of historical forecast",
                "sha256":hashlib.sha256(file.read_bytes()).hexdigest()})
        spec={"cutoff":start,"edges":list(range(start,end+1,STEP)),"records":records,
              "crs":"EPSG:32612","x":ds.x.values.tolist(),"y":ds.y.values.tolist()}
        reference=p.sum(axis=0)
    bundle=bundle_dir/"bundle.json";bundle.write_text(json.dumps(spec))
    candidate=root/"five-minute"
    metadata=apply_case(source,candidate,bundle,"B")
    with xr.open_dataset(candidate/"precip_2d.nc") as ds:
        error=float(np.max(np.abs(ds.Precipitation.values[:-1].sum(axis=0)/12-reference)))
    if error>0.001:raise ValueError("Rainfall totals not conserved")
    command=["docker","run","--rm","--network","none","--cpus","2","--mount",
             f"type=bind,source={root},target=/work","--workdir","/work/five-minute",
             "--env","OMP_NUM_THREADS=2","floodplain-local-sfincs-20261206","/work/engine/sfincs"]
    began=time.perf_counter()
    result=subprocess.run(command,capture_output=True,text=True,timeout=900)
    (candidate/"solver.log").write_text(result.stdout+result.stderr)
    seconds=time.perf_counter()-began
    if result.returncode or "Simulation finished" not in result.stdout:
        raise RuntimeError("SFINCS did not finish: "+result.stderr)
    with xr.open_dataset(source/"sfincs_map.nc") as a,xr.open_dataset(candidate/"sfincs_map.nc") as b:
        final=np.abs(a.zs.isel(time=-1).values-b.zs.isel(time=-1).values)
        final=final[np.isfinite(final)]
        times=b.time.values.astype("datetime64[s]").astype("int64")
        report={"check":"real saved wet-case integration, not road forecast validation",
          "solver_completed":True,"elapsed_wall_seconds":seconds,
          "rainfall_total_max_error_mm":error,
          "final_water_surface_max_difference_m":float(final.max()),
          "final_water_surface_mean_difference_m":float(final.mean()),
          "output_frames":len(times),"output_interval_seconds":int(np.diff(times).min()),
          "unchanged_protected_inputs":list(metadata["protected_input_hashes"]),
          "historical_road_sample_size":0,"accuracy_improvement_percentage_points":None}
    (root/"integration-result.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
if __name__=="__main__":run(sys.argv[1])
