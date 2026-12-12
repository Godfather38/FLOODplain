"""Native high-resolution road/event check using existing lidar stations."""
import json
from pathlib import Path
from datetime import datetime,timedelta,timezone
import numpy as np,h5py
AZ=timezone(timedelta(hours=-7))
CASES=[("982491","replay-982491-northern"),("1053904","replay-1053904-picture-rocks")]

def mapping(case,stations):
    with h5py.File(case/"sfincs.nc") as f:
        faces=f["mesh2d_face_nodes"][:]
        valid=faces>=0
        x=f["mesh2d_node_x"][:][np.maximum(faces,0)]
        y=f["mesh2d_node_y"][:][np.maximum(faces,0)]
        lo_x=np.where(valid,x,np.inf).min(axis=1);hi_x=np.where(valid,x,-np.inf).max(axis=1)
        lo_y=np.where(valid,y,np.inf).min(axis=1);hi_y=np.where(valid,y,-np.inf).max(axis=1)
        area=(hi_x-lo_x)*(hi_y-lo_y)
    selected={};missing=0
    for s in stations:
        ids=np.flatnonzero((lo_x<=s["e"])&(s["e"]<=hi_x)&(lo_y<=s["n"])&(s["n"]<=hi_y))
        if not len(ids) or not np.isfinite(s["roadM"]):missing+=1;continue
        # Deterministic smallest native cell on shared boundaries.
        i=int(ids[np.argmin(area[ids])])
        selected[i]=min(selected.get(i,float("inf")),s["roadM"])
    return selected,area,missing

def run(root):
    root=Path(root)
    events={r["EVENT_ID"]:r for r in json.loads((root/"noaa-events.json").read_text())}
    roads={r["event"]:r for r in json.loads((root/"event-road-stations.json").read_text())}
    rows=[]
    for event,folder in CASES:
        path=root/folder;truth=events[event]
        parse=lambda v:datetime.strptime(v,"%d-%b-%y %H:%M:%S").replace(tzinfo=AZ).timestamp()
        begin,end=parse(truth["BEGIN_DATE_TIME"]),parse(truth["END_DATE_TIME"])
        cells,area,missing=mapping(path/"prepared",roads[event]["stations"])
        row={"event":event,"native_cells":len(cells),"unmapped_stations":missing,"models":{}}
        for mode in ("A","B","C"):
            log=(path/mode/"solver.log").read_text()
            if "Simulation finished" not in log:raise ValueError("Incomplete native solver output")
            ids=np.array(sorted(cells));road=np.array([cells[int(i)] for i in ids])
            with h5py.File(path/mode/"sfincs_map.nc") as f:
                units=f["time"].attrs["units"].decode()
                origin=datetime.fromisoformat(units.split("since ")[1]).replace(tzinfo=timezone.utc).timestamp()
                times=f["time"][:]+origin
                first=int(np.searchsorted(times,begin));last=int(np.searchsorted(times,end,side="right"))
                if not len(ids) or first==last:
                    row["models"][mode]={"event_window_wet":None};continue
                water=f["zs"][first:last][:,ids]
                volume=f["subgrid_volume"][first:last][:,ids]
                valid=np.isfinite(water)&(water>-9999)&np.isfinite(volume)&(volume>=0)
                depth=np.where(volume/area[ids]>=.0091,np.maximum(0,water-road),0)
                depth=np.where(valid,depth,np.nan)
                peak=float(np.nanmax(depth))
                row["models"][mode]={"event_window_wet":peak>.05,"maximum_road_depth_m":peak}
        rows.append(row)
    result={"kind":"native exploratory event-window check","events":rows,
       "exact_closure_warning_leads":None,"false_positive_rate":None,"precision":None,
       "reopening_error":None,"production_accuracy_established":False,
       "limits":"Reported-positive windows only. No verified open-road controls or exact closure/reopening times. Current geometry used retrospectively; no measured depth calibration."}
    (root/"native-road-comparison.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)
if __name__=="__main__":
    import sys
    run(sys.argv[1])
