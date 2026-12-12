"""Compare modeled road wetness with reported event windows, not exact closure times."""
import json,gzip
from pathlib import Path
from datetime import datetime,timedelta,timezone
import h5py,numpy as np
AZ=timezone(timedelta(hours=-7))
CASES=[("982491","replay-982491-serial",32.39322,-111.29459,["avra"]),
       ("1053904","replay-1053904",32.3353,-111.2166,["pr-avra","pr-twinpeaks"])]
def run(root):
    root=Path(root)
    events={r["EVENT_ID"]:r for r in json.loads((root/"noaa-events.json").read_text())}
    table=json.loads(Path("public/data/road-cells.json").read_text())
    display=json.loads(gzip.decompress(Path("public/simulation/data/frozen-terrain-display.json.gz").read_bytes()))
    mask=np.load(root/"baseline"/"active-mask.npy").astype(bool)
    ny,nx=np.where(mask)
    if not np.array_equal(np.asarray(display["vertices"])[:,:2],np.stack([nx*100+50,ny*100+50],axis=1)):
        raise ValueError("Road lookup and model active-cell order differ")
    rows=[]
    for event,folder,lat,lon,routes in CASES:
        truth=events[event]
        parse=lambda s:datetime.strptime(s,"%d-%b-%y %H:%M:%S").replace(tzinfo=AZ).timestamp()
        begin,end=parse(truth["BEGIN_DATE_TIME"]),parse(truth["END_DATE_TIME"])
        cells={}
        for route in routes:
            for entry in table["routes"][route]:
                if np.hypot((entry[3]-lon)*94000,(entry[4]-lat)*111000)<=200:
                    cells[entry[0]]=entry
        row={"event":event,"nearby_road_cells":len(cells),"search_radius_m":200,
             "window_start_utc":datetime.fromtimestamp(begin,timezone.utc).isoformat(),
             "window_end_utc":datetime.fromtimestamp(end,timezone.utc).isoformat(),
             "exact_closure_or_reopening_time":None,"models":{}}
        for mode in ("A","B","C"):
            with h5py.File(root/folder/mode/"sfincs_map.nc") as f:
                units=f["time"].attrs["units"].decode()
                origin=datetime.fromisoformat(units.split("since ")[1]).replace(tzinfo=timezone.utc).timestamp()
                times=f["time"][:]+origin
                selected=np.flatnonzero((times>=begin)&(times<=end))
                if not cells or not len(selected):
                    row["models"][mode]={"event_window_wet":None};continue
                water=f["zs"][selected[0]:selected[-1]+1]
                depths=[]
                for cell,road,bed,*_ in cells.values():
                    surface=water[:,ny[cell],nx[cell]]
                    over=np.maximum(0,np.minimum(surface-road,surface-bed))
                    over=np.where(surface-bed<.0091,0,over)
                    over=np.where(np.isfinite(surface)&(surface>-9999),over,np.nan)
                    depths.append(over)
                peak=float(np.nanmax(depths))
                row["models"][mode]={"event_window_wet":peak>.05,"maximum_road_depth_m":peak}
        rows.append(row)
    result={"kind":"exploratory event-window check","events":rows,"sample_size":len(rows),
            "false_positive_rate":None,"precision":None,"reopening_error":None,
            "advance_detection_15_30_60_120_minutes":None,
            "limits":"Two reported-positive event windows; no verified open-road controls or exact road closure timestamps. Current geometry applied retrospectively. No production accuracy claim."}
    (root/"road-window-comparison.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)
if __name__=="__main__":
    import sys
    run(sys.argv[1])
