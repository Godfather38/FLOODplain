// Routing only. Read the scorecard and the 1-hour predictor independently.
import {STORM} from './storm-model.js?v=dev';
const xy=([x,y])=>[x*94000,y*111000];
const pos=p=>[p.lon,p.lat];
const coords=([x,y])=>({lon:x/94000,lat:y/111000});
function distance2([x,y],[a,b],[c,d]){
  const dx=c-a,dy=d-b;
  const t=Math.max(0,Math.min(1,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy||1)));
  return (a+t*dx-x)**2+(b+t*dy-y)**2;
}
const close=(p,a,b)=>distance2(p,a,b)<=45**2;
const side=([x,y],[a,b],[c,d])=>(a-x)*(d-y)-(b-y)*(c-x);
function intersects(a,b,c,d){
  return (side(a,b,c)*side(a,b,d)<0&&side(c,d,a)*side(c,d,b)<0)
    ||close(c,a,b)||close(d,a,b)||close(a,c,d)||close(b,c,d);
}
const closed=e=>['closed','workClosure','work'].includes(e.kind);
const avoid=e=>closed(e)||e.kind==='caution'||/\bflood(?:ed|ing)?\b/i.test(e.name);
export function routeChecks(line,points,events){
  const vertices=line.map(xy);
  const segments=vertices.slice(1).map((b,i)=>[vertices[i],b]);
  const warnings=[],traffic=[],forecasts=[],hazards=[];
  let unknown=0,nearby=0,noForecast=0;
  for(const p of points){
    const where=xy(pos(p));
    const i=segments.findIndex(([a,b])=>close(where,a,b));
    if(i<0)continue;
    nearby++;
    const score=p.result?.score; // SCORECARD (1-5 rating)
    const oneHour=p.result?.oneHour; // 1-HOUR PREDICTOR (percent chance)
    if(!Number.isFinite(score))unknown++;
    // Lower scenario when caution status is unknown. Never assume a missing value is zero.
    if(!Number.isFinite(oneHour?.chance))noForecast++;
    const predicted=Number.isFinite(oneHour?.chance)&&oneHour.chance>=STORM.testCut;
    if(predicted)forecasts.push(p);
    // Official road cautions retain the existing routing exclusion even if the current flood score is low.
    const closure=score===5||p.result?.officialClosed===true;
    const caution=closure||score>=3||p.result?.officialCaution===true;
    if(caution)warnings.push(p);
    if(predicted||caution)hazards.push({i,where,reason:(closure?'Closure · ':predicted?'1-hour forecast · ':'Road caution · ')+p.name});
  }
  for(const e of events??[]){
    for(const part of e.parts??[]){
      const path=part.map(xy);
      const i=segments.findIndex(([a,b])=>path.some((c,j)=>j?intersects(a,b,path[j-1],c):close(c,a,b)));
      if(i<0)continue;
      traffic.push(e);
      if(avoid(e)){
        const [a,b]=segments[i];
        const point=path.find(c=>close(c,a,b));
        hazards.push({i,where:point||[(a[0]+b[0])/2,(a[1]+b[1])/2],reason:(closed(e)?'Closure · ':'Traffic caution · ')+e.name});
      }
      break;
    }
  }
  warnings.sort((a,b)=>b.result.score-a.result.score);
  hazards.sort((a,b)=>a.i-b.i);
  const blocked=traffic.some(closed)||warnings.some(p=>p.result.officialClosed||p.result.score===5);
  return {nearby,unknown,noForecast,warnings,forecasts,traffic,blocked,hazards};
}

// The router can snap a start or end to a different street. Check both gaps as well.
export function rankRoutes(routes,start,end,points,events){
  const checks=routes.map(route=>{
    const line=route.geometry.coordinates;
    const check=routeChecks([pos(start),...line,pos(end)],points,events);
    return {route,check};
  });
  const base=checks[0];
  const choices=checks.filter(x=>!x.check.hazards.length);
  // Prefer covered crossings. Minor incidents and restrictions break close travel-time ties.
  const cost=x=>x.route.duration+Math.min(180,60*x.check.traffic.length);
  choices.sort((a,b)=>(a.check.noForecast>0)-(b.check.noForecast>0)||cost(a)-cost(b));
  const pick=choices[0]||null;
  return {base,pick,count:checks.length};
}

// If OSRM didn't supply a usable alternative, probe either side of the first conflict.
// These are only search hints. Every returned polyline must pass the full check again.
export function probes(base,start,end){
  const hit=base.check.hazards[0];
  if(!hit)return [];
  const v=[pos(start),...base.route.geometry.coordinates,pos(end)].map(xy);
  const [x,y]=hit.where;
  if([v[0],v.at(-1)].some(([a,b])=>Math.hypot(a-x,b-y)<=45))return [];
  let i=hit.i,j=i+1;
  while(i>0&&Math.hypot(v[i][0]-x,v[i][1]-y)<300)i--;
  while(j<v.length-1&&Math.hypot(v[j][0]-x,v[j][1]-y)<300)j++;
  const dx=v[j][0]-v[i][0],dy=v[j][1]-v[i][1],len=Math.hypot(dx,dy);
  if(len<1)return [];
  const ratio=Math.min(2100,Math.max(650,base.route.distance*.16))/len;
  return [-1,1].map(sign=>coords([x-sign*dy*ratio,y+sign*dx*ratio]));
}

// Carry the chosen corridor into Maps using a point far from the rejected road.
export function viaPoint(base,pick){
  if(!pick||base===pick)return null;
  const path=base.route.geometry.coordinates.map(xy);
  const line=pick.route.geometry.coordinates;
  let best=0,via=null;
  const step=Math.max(1,Math.floor(line.length/160));
  for(let i=1;i<line.length-1;i+=step){
    const p=xy(line[i]);
    let d=Infinity;
    for(let j=1;j<path.length&&d>best;j++)d=Math.min(d,distance2(p,path[j-1],path[j]));
    if(d>best){best=d;via=coords(p);}
  }
  return via;
}
