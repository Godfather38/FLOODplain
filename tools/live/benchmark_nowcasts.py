"""Historical radar-only benchmark. Future scans are verification targets only."""
import sys,json,time,hashlib
from pathlib import Path
from datetime import datetime,timedelta,timezone
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from radar import archive,decode
from rainfall_forcing import local_motion,extrapolate

EVENTS=[("718272","20170802-210400"),("718399","20170813-094400"),
        ("981231","20210812-070000"),("982491","20210817-071000"),
        ("1053904","20220819-194200")]

def run(cache,output):
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    results=[]
    def scan(t):
        name=t.strftime("%Y%m%d-%H%M%S")
        p=cache/(name+".grib2.gz")
        if not p.exists(): p.write_bytes(archive(t))
        return decode(p.read_bytes(),t)
    for event,stamp in EVENTS:
        started=time.perf_counter()
        row={"event":event,"scan":stamp,"road_accuracy":None,
             "publication_delay":"unknown; scan-time experiment only"}
        try:
            t=datetime.strptime(stamp,"%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
            frames=np.stack([scan(t-timedelta(minutes=m)) for m in (16,8,0)])
            v,q,tracks=local_motion(frames,480)
            row["tracked_fraction"]=float((q>0).mean())
            scores=[]
            for lead in (16,30,60,120):
                predicted,quality=extrapolate(frames[-1],v,q,lead*60)
                observed=scan(t+timedelta(minutes=lead))
                valid=np.isfinite(predicted)&np.isfinite(observed)&(quality>0)
                scores.append({"lead_minutes":lead,"valid_cells":int(valid.sum()),
                    "mae_mm_hour":float(np.abs(predicted[valid]-observed[valid]).mean()) if valid.any() else None})
            row["rainfall_scores"]=scores
            row["status"]="complete"
        except Exception as error:
            row.update(status="unavailable",error=str(error))
        row["elapsed_seconds"]=time.perf_counter()-started
        results.append(row)
        Path(output).write_text(json.dumps(results,indent=2))
        print(json.dumps(row),flush=True)
    return results

if __name__=="__main__":run(sys.argv[1],sys.argv[2])
