// SCORECARD input. Terrain road signal with its own weights (metro-heights.js), fitted to past county
// closure hours. Not the 1-hour predictor and never a percent chance. No hydraulic depth estimate.
import {model,profiles} from './metro-heights.js?v=dev';
const clip=n=>Math.min(3,Math.max(-3,n));
export function roadSignal(p,rain,prior,flow){
  if(![rain,prior,flow].every(v=>Number.isFinite(v)&&v>=0))return null;
  const profile=profiles[p.id];
  const features=[1,Math.log1p(rain),Math.log1p(prior),Math.log1p(10*flow),
    ...(profile?profile.slice(1,4).map(clip):[])];
  const fit=profile?model.height:model.weather;
  const raw=fit.weights.reduce((s,w,i)=>s+w*features[i],0);
  const wet=rain>0||prior>0||flow>0;
  const level=!wet?'ok':raw>=fit.cuts[2]?'caution':raw>=fit.cuts[1]?'watch':'ok';
  return {raw,level,profile};
}
// PAG point or line proximity alone cannot separate two streets at an intersection.
const clean=s=>s.toLowerCase().replace(/[^a-z0-9 ]/g,' ').split(/ +/).filter(w=>
  (w.length>2||/^\d/.test(w)) && !/^(road|wash|ave|street|north|south|east|west|near|underpass|between|river|flooding|closed|the|tucson|camino|drive|avenue)$/.test(w));
export function distance(p,parts){
  let best=Infinity;
  for(const part of parts){
    let prev;
    for(const [lon,lat] of part){
      const x=(lon-p.lon)*94000,y=(lat-p.lat)*111000;
      if(prev){
        const dx=prev[0]-x,dy=prev[1]-y;
        const f=Math.max(0,Math.min(1,-(x*dx+y*dy)/(dx*dx+dy*dy||1)));
        best=Math.min(best,Math.hypot(x+f*dx,y+f*dy));
      }
      best=Math.min(best,Math.hypot(x,y));prev=[x,y];
    }
  }
  return best;
}
export function matchEvent(p,events){
  const street=clean(profiles[p.id]?.[5]||p.name);
  return events.filter(e=>distance(p,e.parts)<=60&&clean(e.name).some(w=>street.includes(w)))
    .sort((a,b)=>['closed','work','caution','restriction'].indexOf(a.kind)-['closed','work','caution','restriction'].indexOf(b.kind))[0];
}
export function freshEvents(feed,now){
  if(!Number.isFinite(feed?.checked)||feed.checked>now+60000||now-feed.checked>45*60000||!Array.isArray(feed.entries))return null;
  return feed.entries.filter(e=>e&&typeof e.name==='string'&&Array.isArray(e.parts)&&(!e.stop||e.stop>now));
}
// 1-HOUR PREDICTOR (percent chance). Highest crossing estimate in a ward.
export function outlook(rows){
  const estimated=rows.filter(p=>Number.isFinite(p.result?.oneHour?.chance));
  const max=k=>estimated.length?Math.max(...estimated.map(p=>p.result.oneHour[k])):null;
  return {count:estimated.length,total:rows.length,low:max('chance'),high:max('high'),
    closures:rows.filter(p=>p.result?.officialClosed||p.result?.score===5).length};
}
