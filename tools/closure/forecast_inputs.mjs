// Offline adapter for a local checkout of live-model. These fields are
// candidates for a future model, not inputs to the frozen benchmark.
import {readFileSync, existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {toUtm} from '../../public/preview/geo3d/src/utm.js';

const H=3600000;
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const local=p=>read(new URL(p,import.meta.url));
const valid=(issued,t)=>t>=Date.parse(issued) && t-Date.parse(issued)<=3*H;
function nearest(axis,z) {
  if(axis.length<2 || !Number.isFinite(z)) return -1;
  const step=axis[1]-axis[0], i=Math.round((z-axis[0])/step);
  return i>=0 && i<axis.length && Math.abs(axis[i]-z)<=Math.abs(step)/2+.01 ? i : -1;
}

// Accumulate forecast rates only over the requested hour. Missing time is unknown.
export function rain(r,lon,lat,t) {
  if(r.crs!=='EPSG:32612'||r.units!=='mm/h') return null;
  const {e,n}=toUtm(lon,lat), x=nearest(r.x,e), y=nearest(r.y,n);
  if(x<0||y<0) return null;
  let cursor=t,mm=0;
  for(const f of r.frames){
    const a=Math.max(t,Date.parse(f.start)), b=Math.min(t+H,Date.parse(f.end));
    if(b<=a) continue;
    const rate=f.precipMmH?.[y]?.[x];
    if(a!==cursor||!Number.isFinite(rate)||rate<0) return null;
    mm+=rate*(b-a)/H;
    cursor=b;
  }
  return cursor===t+H?mm:null;
}

// Native peaks are route-wide. Never attach them to individual barricades.
export function peak(d,route,t) {
  if(!valid(d.issuedAt,t)||d.status!=='complete'||d.executionMode!=='live_current_forcing'||
     d.quantity?.units!=='m'||!d.routes[route]) return null;
  const byTime=new Map(d.times.map((stamp,i)=>[Date.parse(stamp),d.routes[route].frames[i]]));
  const frames=[t,t+H/2,t+H].map(k=>byTime.get(k));
  if(frames.some(f=>f?.coverage!=='complete'||!(f.validStations>0)||
    !Number.isFinite(f.peakRoadDepthM)||f.peakRoadDepthM<0)) return null;
  const [now,half,end]=frames.map(f=>f.peakRoadDepthM);
  return {runId:d.runId,issuedAt:d.issuedAt,nowM:now,halfHourM:half,hourM:end,
          peakSampledM:Math.max(now,half,end)};
}

export function snapshot(root,t) {
  if(!Number.isFinite(t)||t%H!==0) throw Error('Give an exact UTC hour.');
  const manifest=read(resolve(root,'live/manifest.json'));
  if(!manifest.finished||!valid(manifest.issuedAt,t)||Date.parse(manifest.hrrrCycle)>t)
    throw Error('Run unavailable as of this hour');
  function checked(name){
    const bytes=readFileSync(resolve(root,'live',name));
    if(createHash('sha256').update(bytes).digest('hex')!==manifest.files[name].sha256)
      throw Error('Mismatched artifact: '+name);
    const data=JSON.parse(name.endsWith('.gz')?gunzipSync(bytes):bytes);
    if(data.runId!==manifest.runId) throw Error('Mismatched run');
    return data;
  }
  const r=checked('rainfall.json'), water=checked('water.json.gz');
  const roads=local('../../public/data/road-cells.json');
  const points=new Map(local('data/closures.json').map(c=>[c.id,c]));
  const members=local('data/route-points.json');
  const surfaces=[t,t+H].map(k=>water.frames.find(f=>Date.parse(f.time)===k)?.surfaceM);
  const routes={};
  for(const name of ['northern','picture-rocks','gates']){
    const path=resolve(root,'all-route',name,'compact/road-forecast.json');
    if(!existsSync(path)) continue;
    const d=read(path);
    for(const route of Object.keys(d.routes)) routes[route]=peak(d,route,t);
  }
  const rows=[];
  for(const [route,ids] of Object.entries(members)) for(const id of ids){
    const c=points.get(id);
    if(!c) throw Error('Missing point '+id);
    // A proximity screen for review, not a verified crossing match.
    const candidates=(roads.routes[route]??[]).map(([cell,road,bed,x,y,deck])=>
      ({cell,road,bed,deck,distanceM:Math.hypot((x-c.lon)*94000,(y-c.lat)*111000)}))
      .filter(a=>a.distanceM<=100).sort((a,b)=>a.distanceM-b.distanceM);
    const best=candidates[0];
    const depths=surfaces.map(s=>{
      if(!best||s?.length!==roads.cellCount) return null;
      const z=s[best.cell];
      if(!Number.isFinite(z)||z<=-9999) return null;
      return z-best.bed<.0091?0:Math.max(0,Math.min(z-best.road,z-best.bed));
    });
    rows.push({route,id,rainNext60Mm:rain(r,c.lon,c.lat,t),
      nearbyCell:best?{...best,depthNowM:depths[0],depthNextHourM:depths[1]}:null});
  }
  return {asOf:new Date(t).toISOString(),runId:r.runId,issuedAt:manifest.issuedAt,
    cycle:manifest.hrrrCycle,routeDepths:routes,pointRoutes:rows};
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(snapshot(process.argv[2],Date.parse(process.argv[3])),null,2));
