"""Experimental interval-based rainfall forcing. Never publishes model output.

All times are UTC epoch seconds. Source records carry available_at as well as
valid time. Arrays use (time,y,x); rates are mm/hour, accumulations are mm.
"""
from __future__ import annotations
import argparse, hashlib, json, math, time
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter, zoom
from scipy.signal import correlate2d
import xarray as xr

STEP = 300

def eligible(record, cutoff):
    return record["available_at"] <= cutoff and record["start"] < record["end"]

def integrate(records, edges, shape, cutoff):
    """Priority mosaic of nonoverlapping time fragments; missing remains NaN."""
    out = np.zeros((len(edges)-1, *shape), dtype=float)
    covered = np.zeros_like(out)
    records = [r for r in records if eligible(r, cutoff)]
    for i, (a,b) in enumerate(zip(edges[:-1], edges[1:])):
        cuts = sorted({a,b} | {max(a,min(b,r[k])) for r in records for k in ("start","end")})
        for l,h in zip(cuts[:-1], cuts[1:]):
            value = np.full(shape, np.nan)
            for r in sorted(records, key=lambda r: (r["priority"],r["available_at"]), reverse=True):
                if r["start"] <= l and r["end"] >= h:
                    v = np.asarray(r["values"],dtype=float)
                    if v.shape != shape: raise ValueError("Source grid differs")
                    if r["units"] == "mm": v = v * 3600/(r["end"]-r["start"])
                    elif r["units"] != "mm/hour": raise ValueError("Unknown rain units")
                    good = ~np.isfinite(value) & np.isfinite(v) & (v >= 0)
                    value[good] = v[good]
            good = np.isfinite(value)
            out[i,good] += value[good]*(h-l)/3600
            covered[i,good] += h-l
    out[covered < np.diff(edges)[:,None,None]-1e-6] = np.nan
    return out, covered

def local_motion(frames, interval_seconds, tile=48, radius=10):
    """Independent local normalized template matches; confidence is not a probability."""
    if len(frames) < 3 or interval_seconds <= 0: raise ValueError("Three equally spaced scans required")
    frames = np.asarray(frames,dtype=float)
    ny,nx = frames.shape[1:]
    yy = list(range(tile//2+radius,ny-tile//2-radius+1,tile//2))
    xx = list(range(tile//2+radius,nx-tile//2-radius+1,tile//2))
    if not yy or not xx: raise ValueError("Radar domain too small for local motion")
    vectors = np.zeros((2,len(yy),len(xx))); conf=np.zeros((len(yy),len(xx)))
    trends=np.zeros_like(conf)
    for iy,y in enumerate(yy):
        for ix,x in enumerate(xx):
            results=[]
            for old,new in zip(frames[-3:-1],frames[-2:]):
                a=old[y-tile//2:y+tile//2,x-tile//2:x+tile//2]
                b=new[y-tile//2-radius:y+tile//2+radius,x-tile//2-radius:x+tile//2+radius]
                if np.isfinite(a).mean()<.98 or np.isfinite(b).mean()<.98 or (a>1).sum()<12:
                    break
                a=np.sqrt(np.maximum(a,0)); b=np.sqrt(np.maximum(b,0))
                numerator=2*correlate2d(b,a,mode="valid")
                energy=correlate2d(b*b,np.ones(a.shape),mode="valid")+(a*a).sum()
                scores=numerator/np.maximum(energy,1e-9)
                j,k=np.unravel_index(scores.argmax(),scores.shape)
                results.append((np.array([j-radius,k-radius]),float(scores[j,k])))
            if len(results)!=2: continue
            v1,c1=results[0]; v2,c2=results[1]
            agreement=np.linalg.norm(v1-v2)
            if min(c1,c2)<.55 or agreement>3 or np.max(np.abs(v2))>=radius: continue
            vectors[:,iy,ix]=(v1+v2)/2/interval_seconds
            conf[iy,ix]=min(c1,c2)*max(0,1-agreement/4)
            dy,dx=v2.astype(int)
            old=frames[-2,y-tile//2-dy:y+tile//2-dy,x-tile//2-dx:x+tile//2-dx]
            new=frames[-1,y-tile//2:y+tile//2,x-tile//2:x+tile//2]
            # Descriptive growth only; do not invent future development.
            trends[iy,ix]=(np.nanmean(new)-np.nanmean(old))/(interval_seconds/60)
    ygrid,xgrid=np.indices((ny,nx),dtype=float)
    coords=[(ygrid-yy[0])/(tile/2),(xgrid-xx[0])/(tile/2)]
    full=np.stack([map_coordinates(v,coords,order=1,mode="nearest") for v in vectors])
    confidence=map_coordinates(conf,coords,order=1,mode="nearest")
    return full, confidence, {"tile_centers_y":yy,"tile_centers_x":xx,
        "velocity_pixels_per_second":vectors.tolist(),"confidence":conf.tolist(),
        "speed_km_hour":(np.hypot(vectors[0]*1.11,vectors[1]*.94)*3600).tolist(),
        "direction_toward_degrees":(np.degrees(np.arctan2(vectors[1]*.94,-vectors[0]*1.11))%360).tolist(),
        "intensity_trend_mm_hour_per_minute":trends.tolist(),
        "uncertainty":"Uncalibrated match quality; no probability interpretation"}

def extrapolate(last, velocity, confidence, lead_seconds):
    y,x=np.indices(last.shape,dtype=float)
    # Backtrace spatially varying motion in small steps instead of one global translation.
    sy,sx=y.copy(),x.copy()
    steps=max(1,int(math.ceil(lead_seconds/60)))
    for _ in range(steps):
        v=np.stack([map_coordinates(a,[sy,sx],order=1,mode="nearest") for a in velocity])
        sy-=v[0]*lead_seconds/steps; sx-=v[1]*lead_seconds/steps
    rain=map_coordinates(last,[sy,sx],order=1,mode="constant",cval=np.nan)
    quality=map_coordinates(confidence,[sy,sx],order=1,mode="constant",cval=0)
    return rain,quality

def blend(radar, hrrr, quality, lead_minutes, handoff=60):
    if handoff not in (60,120,180): raise ValueError("Unsupported experimental handoff")
    weight=np.interp(lead_minutes,[0,15,30,handoff],[1,1,.5,0])
    w=np.where(np.isfinite(radar),weight*np.clip(quality,0,1),0)
    if not np.isfinite(hrrr).all(): raise ValueError("Forecast fallback incomplete")
    return np.where(w>0,np.nan_to_num(radar)*w,0)+hrrr*(1-w),w

def corrected_gauges(radar, records, cutoff, already_gauge_corrected=False):
    """A bounded domain bias factor from independent, matching-period gauges."""
    if already_gauge_corrected: return radar, {"factor":1,"reason":"Already gauge corrected"}
    ratios=[]
    for r in records:
        if r["available_at"]>cutoff or r.get("withheld") or r.get("quality") not in ("verified","screened"): continue
        y,x=r["row"],r["column"]
        predicted=float(radar[y,x]); observed=float(r["mm"])
        if np.isfinite(predicted) and predicted>=1 and np.isfinite(observed) and observed>=0:
            ratios.append(observed/predicted)
    factor=float(np.clip(np.median(ratios),.5,2)) if len(ratios)>=3 else 1.
    return radar*factor,{"factor":factor,"gauges":len(ratios),"calibrated":False}

def write_precip(template, destination, edges, amounts, provenance):
    """Preserve spatial metadata and exact interval totals on the existing rain grid."""
    ds=xr.open_dataset(template).load()
    if ds.Precipitation.dims!=("time","y","x"): raise ValueError("Unexpected rainfall dimensions")
    if amounts.shape != (len(edges)-1,ds.sizes["y"],ds.sizes["x"]): raise ValueError("Rain shape mismatch")
    if not np.isfinite(amounts).all() or (amounts<0).any(): raise ValueError("Incomplete rainfall")
    if np.any(np.diff(edges)<=0): raise ValueError("Rain times not increasing")
    attrs=dict(ds.Precipitation.attrs)
    ds=ds.drop_dims("time")
    # Terminal value explicitly spans the final interval for the SFINCS reader.
    rates=amounts*3600/np.diff(edges)[:,None,None]
    values=np.concatenate([rates,rates[-1:]],axis=0).astype("float32")
    origin=int(edges[0])
    ds["time"]=("time",(edges-origin)/60,{"units":"minutes since "+time.strftime("%Y-%m-%dT%H:%M:%S",time.gmtime(origin)),
         "calendar":"proleptic_gregorian"})
    attrs.update(units="mm/hour",interval_label="start",data_role="experimental_blended_rainfall")
    ds["Precipitation"]=(("time","y","x"),values,attrs)
    ds.attrs["rainfall_provenance"]=json.dumps(provenance,separators=(",",":"))
    destination=Path(destination); temp=destination.with_suffix(".tmp.nc")
    ds.to_netcdf(temp,engine="netcdf4")
    ds.close()
    with xr.open_dataset(temp) as check:
        reconstructed=check.Precipitation.values[:-1]*np.diff(edges)[:,None,None]/3600
        if not np.allclose(reconstructed,amounts,rtol=1e-6,atol=1e-6):
            raise ValueError("Rain volume changed during serialization")
    temp.replace(destination)
    return {"intervals":len(amounts),"maximum_cell_total_mm":float(amounts.sum(axis=0).max()),
            "spatial_grid":"unchanged from template","temporal_conservation":"passed"}

def prepare(bundle, template, destination, mode="C"):
    """Bundle contains preprojected, provenance-bearing inputs on one rain grid."""
    started=time.perf_counter()
    bundle=Path(bundle); spec=json.loads(bundle.read_text())
    cutoff=spec["cutoff"]
    if spec.get("crs") != "EPSG:32612": raise ValueError("Expected EPSG:32612 rain grid")
    edges=np.asarray(spec["edges"],dtype=float)
    if np.any(np.diff(edges)!=STEP): raise ValueError("Expected five-minute intervals")
    with xr.open_dataset(template) as ds:
        shape=(ds.sizes["y"],ds.sizes["x"])
        if not (np.array_equal(ds.x.values,spec["x"]) and np.array_equal(ds.y.values,spec["y"])):
            raise ValueError("Bundle and model rain coordinates differ")
    records=[]
    for item in spec["records"]:
        r=dict(item)
        if not r.get("source") or not r.get("sha256"): raise ValueError("Source identity required")
        data_path=bundle.parent/r["path"]
        if hashlib.sha256(data_path.read_bytes()).hexdigest()!=r["sha256"]: raise ValueError("Source hash differs")
        r["values"]=np.load(bundle.parent/r.pop("path"),allow_pickle=False)
        if r.get("kind")=="observation" and r["end"]>cutoff: raise ValueError("Future observation")
        if r.get("kind")=="observation" and mode=="A": continue
        if r.get("kind") not in ("observation","forecast"): raise ValueError("Source kind required")
        records.append(r)
    records,gauge_notes=gauge_bias(records,spec.get("gauges",[]),shape,cutoff)
    amounts,coverage=integrate(records,edges,shape,cutoff)
    metadata={"mode":mode,"cutoff":cutoff,"radarIncluded":False,"source_manifest_sha256":hashlib.sha256(bundle.read_bytes()).hexdigest(),"county_gauge_checks":gauge_notes}
    if mode=="C" and "radar" in spec:
        r=spec["radar"]
        if r["available_at"]>cutoff or r["scan"]>cutoff: raise ValueError("Future radar")
        age=cutoff-r["scan"]
        frames=np.load(bundle.parent/r["path"],allow_pickle=False)
        recent=[g for g in gauge_notes if g.get("gauges",0)>=3 and cutoff-g["end"]<=3600]
        factor=recent[0]["factor"] if recent else 1.
        frames=frames*factor
        metadata["radar_county_bias_factor"]=factor
        sample = None
        matrix = None
        if "area_weights" in r:
            from scipy.sparse import load_npz
            matrix=load_npz(bundle.parent/r["area_weights"])
        if "sample_coordinates" in r:
            sample=np.load(bundle.parent/r["sample_coordinates"],allow_pickle=False)
            if sample.shape!=(2,*shape): raise ValueError("Radar sample mapping shape differs")
        elif matrix is None and frames.shape[1:]!=shape:
            raise ValueError("Radar projection differs from rain grid")
        if age<=900:
            velocity,confidence,tracks=local_motion(frames,r["interval_seconds"])
            for k,(a,b) in enumerate(zip(edges[:-1],edges[1:])):
                if a<cutoff: continue
                lead=(a+b)/2-r["scan"]
                if lead/60 >= spec.get("handoff_minutes",60): continue
                rain,q=extrapolate(frames[-1],velocity,confidence,lead)
                if matrix is not None:
                    rain=area_remap(rain,matrix,shape)
                    q=area_remap(q,matrix,shape)
                elif sample is not None:
                    rain=map_coordinates(rain,sample,order=1,mode="constant",cval=np.nan)
                    q=map_coordinates(q,sample,order=1,mode="constant",cval=0)
                rates,w=blend(rain,amounts[k]*3600/(b-a),q,lead/60,spec.get("handoff_minutes",60))
                amounts[k]=rates*(b-a)/3600
                metadata["radarIncluded"] |= bool(np.any(w>0))
            metadata.update(scan=r["scan"],tracks=tracks)
        else: metadata["radarFallback"]="Scan older than 15 minutes"
    result=write_precip(template,destination,edges,amounts,metadata)
    result.update(metadata,processing_seconds=time.perf_counter()-started)
    Path(str(destination)+".json").write_text(json.dumps(result,indent=2))
    return result



def conservative_mrms_weights(x,y,shape=(350,350)):
    """Area overlap of projected MRMS cell quadrilaterals and existing rain cells."""
    from pyproj import Transformer
    from shapely.geometry import Polygon, box
    from scipy.sparse import csr_matrix
    tx=Transformer.from_crs(4326,32612,always_xy=True)
    inv=Transformer.from_crs(32612,4326,always_xy=True)
    sx=float(np.diff(x)[0]);sy=float(np.diff(y)[0])
    dx,dy=abs(sx),abs(sy)
    if not np.allclose(np.diff(x),sx) or not np.allclose(np.diff(y),sy) or dx==0 or dy==0:
        raise ValueError("Expected monotonic regular projected rain grid")
    rows=[];cols=[];weights=[];polygons={}
    for iy,cy in enumerate(y):
        for ix,cx in enumerate(x):
            target=box(cx-dx/2,cy-dy/2,cx+dx/2,cy+dy/2)
            lon,lat=inv.transform(*np.asarray(target.exterior.coords).T)
            r=(33.995-np.asarray(lat))*100;c=(np.asarray(lon)+112.995)*100
            for sy in range(max(0,int(np.floor(r.min()))-1),min(shape[0],int(np.ceil(r.max()))+2)):
                for sx in range(max(0,int(np.floor(c.min()))-1),min(shape[1],int(np.ceil(c.max()))+2)):
                    key=sy*shape[1]+sx
                    if key not in polygons:
                        lo=-112.995+sx*.01;la=33.995-sy*.01
                        px,py=tx.transform([lo-.005,lo+.005,lo+.005,lo-.005],
                                           [la-.005,la-.005,la+.005,la+.005])
                        polygons[key]=Polygon(zip(px,py))
                    area=target.intersection(polygons[key]).area
                    if area>0:
                        rows.append(iy*len(x)+ix);cols.append(key);weights.append(area/(dx*dy))
    matrix=csr_matrix((weights,(rows,cols)),shape=(len(y)*len(x),shape[0]*shape[1]))
    sums=np.asarray(matrix.sum(axis=1)).ravel()
    if not np.allclose(sums,1,atol=1e-5):raise ValueError("Radar extent does not cover all rain cells")
    return matrix

def area_remap(values,matrix,shape):
    valid=np.isfinite(values).ravel()
    coverage=np.asarray(matrix@valid.astype(float)).ravel()
    result=np.asarray(matrix@np.nan_to_num(values).ravel()).ravel()
    result[coverage<.99999]=np.nan
    return result.reshape(shape)



def gauge_bias(records,gauges,shape,cutoff):
    """Match rolling gauge windows to rain intervals, keeping withheld gauges out of fitting."""
    notes=[]
    windows=sorted({(g["start"],g["end"]) for g in gauges},key=lambda w:w[1],reverse=True)
    used=[]
    for start,end in windows:
        if end>cutoff or any(start<b and end>a for a,b in used):continue
        observations=[r for r in records if r["kind"]=="observation"]
        if any(r.get("gauge_corrected",False) and r["start"]<end and r["end"]>start for r in observations):
            notes.append({"start":start,"end":end,"reason":"Already gauge corrected"});continue
        total,_=integrate(observations,np.array([start,end]),shape,cutoff)
        group=[g for g in gauges if g["start"]==start and g["end"]==end]
        _,note=corrected_gauges(total[0],group,cutoff)
        factor=note["factor"]
        held=[g for g in group if g.get("withheld") and np.isfinite(total[0,g["row"],g["column"]])]
        note.update(start=start,end=end,withheld_gauges=len(held),
            withheld_mae_mm=float(np.mean([abs(total[0,g["row"],g["column"]]*factor-g["mm"]) for g in held])) if held else None)
        notes.append(note);used.append((start,end))
        if factor==1:continue
        split=[]
        for r in records:
            if r["kind"]!="observation" or r["end"]<=start or r["start"]>=end:
                split.append(r);continue
            rate=r["values"]*(3600/(r["end"]-r["start"]) if r["units"]=="mm" else 1)
            cuts=sorted({r["start"],r["end"],max(r["start"],start),min(r["end"],end)})
            for a,b in zip(cuts[:-1],cuts[1:]):
                corrected=start<=a and b<=end
                split.append(dict(r,start=a,end=b,units="mm/hour",values=rate*(factor if corrected else 1),
                                  county_bias_factor=factor if corrected else 1))
        records=split
    return records,notes

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("bundle"); p.add_argument("template"); p.add_argument("destination")
    p.add_argument("--mode",choices=["A","B","C"],default="C")
    args=p.parse_args()
    print(json.dumps(prepare(args.bundle,args.template,args.destination,args.mode)))
