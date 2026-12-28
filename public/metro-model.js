// Tucson Metro uses the 1-hour model's learned weather inputs for the scorecard.
// County closure probability stays a separate output. No road simulation or routing here.
import {roadSignal} from './metro-road.js?v=dev';
import {catalog} from './metro-sites.js?v=dev';
import {SITES,N} from './storm-sites.js?v=dev';
import {STORM,predictStorm} from './storm-model.js?v=dev';
import {stormInputs} from './storm-live.js?v=dev';
import {closurePointFeatures} from './closure-predictor.js?v=dev';
import {CLOSURE_TREE_MODEL} from './closure-tree-model.js?v=dev';
import {checkClosures,parseCountyClosures,riskScore,worst} from './logic.js?v=dev';
import {RAIN} from './config.js?v=dev';

export const points=catalog.map(([i,name,area,hood,kind])=>{
  const [id,lat,lon]=SITES[i];
  return {i,name,area,hood,kind,id,lat,lon,city:i>=N};
});
export const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\bavenue\b|\bave\b/g,'av').replace(/\bstreet\b/g,'st').replace(/\broad\b/g,'rd').replace(/\bboulevard\b|\bblvd\b/g,'bl').replace(/[^a-z0-9]+/g,' ').trim();
export function matches(p,area,query){
  if(area && !(area==='Tucson'?p.area.startsWith('Ward '):area===p.area))return false;
  const text=normalize([p.area,p.hood,p.kind,p.name,p.area.startsWith('Ward ')?'Tucson':''].join(' '));
  return normalize(query).split(' ').every(w=>text.includes(w));
}
export function countyReports(body){
  const reports=new Map();
  for(const row of body?.features??[]){
    const id=row.attributes?.globalid?.toLowerCase().replace(/[{}]/g,'');
    const c=parseCountyClosures({features:[row]}).points[0];
    if(c && id)reports.set(id,c);
  }
  return reports;
}
// Match the existing county stale-Open convention (30 days), not an arbitrary weather timeout.
// A longstanding caution is still a road notice, but cannot alone prove present flood risk.
const OLD_CAUTION_MS=30*86400000;
function oldCountyCaution(official,now){
  const m=/^(\d\d)\/(\d\d)\/(\d\d), (\d\d):(\d\d)$/.exec(String(official?.updated??'').trim());
  if(!m||!Number.isFinite(now))return false;
  const [,month,day,year,hour,minute]=m.map(Number);
  const local=Date.UTC(2000+year,month-1,day,hour,minute);
  const date=new Date(local);
  if(date.getUTCFullYear()!==2000+year||date.getUTCMonth()!==month-1||date.getUTCDate()!==day||
     date.getUTCHours()!==hour||date.getUTCMinutes()!==minute)return false;
  return now-(local+7*3600000)>OLD_CAUTION_MS; // county timestamps are Arizona local time
}
// SCORECARD. One weather vote, even when radar and the learned forecast agree.
// A model signal alone cannot declare a road closed. Unknown status never becomes Open.
export function rate(point,official,weather,now,event){
  const check=official?checkClosures([official],now):null;
  const checks=[];
  if(event)checks.push({level:['closed','work'].includes(event.kind)?'danger':'caution'});
  let dryLow=false;
  if(weather){
    const {mm,hour,three,weight}=weather;
    const meets=k=>hour>=RAIN.local[k].h1*25.4 || three>=RAIN.local[k].h3*25.4;
    const level=meets('caution')||mm>=RAIN.local.caution.h1*25.4?'caution':
      meets('watch')||mm>=RAIN.local.watch.h1*25.4||weight>=.5?'watch':'ok';
    const weatherLevel=worst([level,weather.road?.level??'ok']);
    checks.push({level:weatherLevel});
    // Only de-escalate with a complete, low weather and road-model signal. Missing radar,
    // uncertain model inputs, wet weather or a fresh notice retain the original caution.
    dryLow=[mm,hour,three,weight].every(v=>Number.isFinite(v)&&v>=0)&&
      weatherLevel==='ok'&&weather.road?.level==='ok';
  }
  const oldCaution=check?.level==='caution'&&oldCountyCaution(official,now);
  const datedCaution=oldCaution&&dryLow;
  if(check && (check.level==='danger'||check.level==='caution'&&!datedCaution))checks.push(check);
  const level=checks.length?worst(checks.map(c=>c.level)):'unknown';
  const score=riskScore({level,checks});
  const status=check?.level==='danger'?'County closure':check?.level==='caution'?(oldCaution?'County caution · '+official.updated.slice(0,8):'County caution'):
    point.city?'City inventory · status unknown':check?.level==='ok'?'County lists open':'County status unknown';
  const label=event?({closed:'TransView closure listed',work:'Scheduled work closure',restriction:'Restriction listed',caution:'TransView caution'})[event.kind]:status;
  return {score,status:check?.level==='danger'?status:label,weather:score===5&&weather?{...weather,chance:null,high:null}:weather,details:check?.detail,event,officialCaution:check?.level==='caution'};
}
export function evaluate(point,radar,closureFlows,report,now,event){
  const official=report&&Math.hypot((report.lon-point.lon)*94000,(report.lat-point.lat)*111000)<20?report:null;
  if(radar?.status!=='ok'||!Number.isFinite(radar.time)||radar.time>now||now-radar.time>1800000)
    return rate(point,official,null,now,event);
  const values=closurePointFeatures({...point,status:official?.status},{radar,closureFlows,now});
  const x=Object.fromEntries(CLOSURE_TREE_MODEL.features.map((k,i)=>[k,values[i]]));
  if(![x.rain_1h_near,x.rain_3h_near,x.flash_crest_near,x.flash_ffg_near,x.flash_crest_rise].every(Number.isFinite))
    return rate(point,official,null,now,event);
  const inputs=stormInputs(point,point.i,radar,x,now);
  const ai=predictStorm(STORM,inputs);
  const road=roadSignal(point,inputs.rain_1h_near,inputs.rain_prev_1h_near,inputs.flash_crest_near);
  // Run both possible caution states at city sites. An absent feed never implies Open.
  const scenario=caution=>predictStorm(STORM,{...inputs,caution,fresh_caution:0}).closureNext60;
  const known=official?.statusKnown && /^(open|proceed with caution)$/i.test(official.status);
  const estimates=known?[ai.closureNext60]:event?.kind==='caution'?[scenario(1)]:[scenario(0),scenario(1)];
  return rate(point,official,{hour:x.rain_1h_near,three:x.rain_3h_near,mm:ai.rainNext60Mm,
    weight:ai.stormWeight,road,chance:Math.min(...estimates),high:Math.max(...estimates),proxy:!known},now,event);
}
