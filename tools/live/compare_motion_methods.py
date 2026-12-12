"""Compare archived rainfall motion methods on identical verification pixels."""
import sys,json,time
from pathlib import Path
import numpy as np
from benchmark_nowcasts import EVENTS
from datetime import datetime,timedelta,timezone
from rainfall_forcing import local_motion,extrapolate
from radar import decode,shift
def run(cache,output):
    from pysteps.motion import get_method
    rows=[]
    for event,stamp in EVENTS:
        t=datetime.strptime(stamp,"%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
        def frame(date):
            return decode((Path(cache)/(date.strftime("%Y%m%d-%H%M%S")+".grib2.gz")).read_bytes(),date)
        frames=np.stack([frame(t-timedelta(minutes=m)) for m in (16,8,0)])
        began=time.perf_counter();v,q,_=local_motion(frames,480);local_seconds=time.perf_counter()-began
        began=time.perf_counter()
        flow=get_method("LK")(10*np.log10(np.maximum(np.nan_to_num(frames),.1)))
        optical=flow[[1,0]]/480
        optical_seconds=time.perf_counter()-began
        one,two=shift(frames[0],frames[1]),shift(frames[1],frames[2])
        regional=(one+two)/960 if one is not None and two is not None and np.linalg.norm(one-two)<=3 else None
        scores=[]
        for lead in (16,30,60,120):
            local,quality=extrapolate(frames[-1],v,q,lead*60)
            lk,_=extrapolate(frames[-1],optical,np.ones(q.shape),lead*60)
            old=None
            if regional is not None:
                old,_=extrapolate(frames[-1],np.broadcast_to(regional[:,None,None],v.shape),np.ones(q.shape),lead*60)
            observed=frame(t+timedelta(minutes=lead))
            valid=np.isfinite(observed)&np.isfinite(local)&np.isfinite(lk)&(quality>0)
            if old is not None:valid &= np.isfinite(old)
            mae=lambda a:float(np.abs(a[valid]-observed[valid]).mean()) if a is not None and valid.any() else None
            scores.append(dict(lead_minutes=lead,cells=int(valid.sum()),regional_mae=mae(old),local_mae=mae(local),pysteps_lk_mae=mae(lk)))
        rows.append(dict(event=event,local_motion_seconds=local_seconds,pysteps_motion_seconds=optical_seconds,scores=scores))
        Path(output).write_text(json.dumps(rows,indent=2));print(json.dumps(rows[-1]),flush=True)
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
