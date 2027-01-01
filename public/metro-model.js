// Tucson Metro computes two separate things per crossing (docs/SCORING.md):
//   SCORECARD, the 1-5 rating: scorecardWeather() + rate(). Result fields score and weather.
//   1-HOUR PREDICTOR, the percent chance of closure: oneHourChance(). Result field oneHour.
// They read some of the same NOAA radar grids. Neither ever reads the other's output.
// No road simulation or routing here.
import {roadSignal} from './metro-road.js?v=dev';
import {catalog} from './metro-sites.js?v=dev';
import {SITES,N} from './storm-sites.js?v=dev';
import {STORM,predictStorm} from './storm-model.js?v=dev';
import {stormInputs} from './storm-live.js?v=dev';
import {closurePointFeatures} from './closure-predictor.js?v=dev';
import {CLOSURE_TREE_MODEL} from './closure-tree-model.js?v=dev';
import {sample} from './mrms.js?v=dev';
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
// Use the historical county window in storm-live (seven full prior Arizona days).
// Keep the longer 30-day threshold for a full closure. Neither limit expires access restrictions.
function historicalNotice(official,now,closed){
  const m=/^(\d\d)\/(\d\d)\/(\d\d), (\d\d):(\d\d)$/.exec(String(official?.updated??'').trim());
  if(!m||!Number.isFinite(now))return false;
  const [,month,day,year,hour,minute]=m.map(Number);
  const local=Date.UTC(2000+year,month-1,day,hour,minute);
  const date=new Date(local);
  if(date.getUTCFullYear()!==2000+year||date.getUTCMonth()!==month-1||date.getUTCDate()!==day||
     date.getUTCHours()!==hour||date.getUTCMinutes()!==minute)return false;
  const mst=now-7*3600000;
  return closed?mst-local>30*86400000:Math.floor(mst/86400000)-Math.floor(local/86400000)>7; // county timestamps are Arizona local time
}
// SCORECARD weather inputs. Measured radar rain over the crossing and the terrain road signal.
// Nothing here comes from the 1-hour predictor. Missing grids return null, never zero.
function scorecardWeather(point,radar){
  const near=grid=>grid?sample(grid,point.lat,point.lon).max3:NaN;
  const [hour,previous,earlier]=[0,1,2].map(k=>near(radar.rain[k]));
  const three=hour+previous+earlier,crest=near(radar.crest[0]);
  if(![hour,three,crest].every(Number.isFinite))return null;
  return {hour,three,road:roadSignal(point,hour,previous,crest)};
}
// SCORECARD (1-5 rating). One weather vote, even when radar and the road signal agree.
// The road signal alone cannot declare a road closed. Unknown status never becomes Open.
export function rate(point,official,weather,now,event){
  const check=official?checkClosures([official],now):null;
  const checks=[];
  if(event)checks.push({level:['closed','work'].includes(event.kind)?'danger':'caution'});
  let dryLow=false;
  if(weather){
    const {hour,three}=weather;
    const meets=k=>hour>=RAIN.local[k].h1*25.4 || three>=RAIN.local[k].h3*25.4;
    const level=meets('caution')?'caution':meets('watch')?'watch':'ok';
    const weatherLevel=worst([level,weather.road?.level??'ok']);
    checks.push({level:weatherLevel});
    // Only de-escalate with complete, low radar rain and a low road signal. Missing radar,
    // wet weather or a fresh notice retain the original caution.
    dryLow=[hour,three].every(v=>Number.isFinite(v)&&v>=0)&&
      weatherLevel==='ok'&&weather.road?.level==='ok';
  }
  const officialClosed=check?.level==='danger';
  const officialCaution=check?.level==='caution';
  const historical=(officialCaution||officialClosed&&official.status==='Closed')&&
    historicalNotice(official,now,officialClosed);
  if((officialClosed||officialCaution)&&!(historical&&dryLow&&!event))checks.push(check);
  const level=checks.length?worst(checks.map(c=>c.level)):'unknown';
  const score=riskScore({level,checks});
  const status=officialClosed?(historical?'County CLOSED · '+official.updated.slice(0,8)+' · Do not enter':'County closure'):officialCaution?(historical?'County caution · '+official.updated.slice(0,8):'County caution'):
    point.city?'City inventory · status unknown':check?.level==='ok'?'County lists open':'County status unknown';
  const label=event?({closed:'TransView closure listed',work:'Scheduled work closure',restriction:'Restriction listed',caution:'TransView caution'})[event.kind]:status;
  return {score,status:check?.level==='danger'?status:label,weather,details:check?.detail,event,officialCaution,officialClosed};
}
// 1-HOUR PREDICTOR (percent chance of closure in the next hour), for one Metro crossing. Never a
// score, and never passed to rate(). Returns null when its own inputs are missing.
// rainNext is the predictor's own next-hour rain estimate, shown beside it and used nowhere else.
function oneHourChance(point,official,radar,closureFlows,now,event){
  const values=closurePointFeatures({...point,status:official?.status},{radar,closureFlows,now});
  const x=Object.fromEntries(CLOSURE_TREE_MODEL.features.map((k,i)=>[k,values[i]]));
  if(![x.rain_1h_near,x.rain_3h_near,x.flash_crest_near,x.flash_ffg_near,x.flash_crest_rise].every(Number.isFinite))
    return null;
  let inputs,ai;
  try{
    inputs=stormInputs(point,point.i,radar,x,now);
    ai=predictStorm(STORM,inputs);
  }catch{return null;}
  const proxy=!(official?.statusKnown && /^(open|proceed with caution)$/i.test(official.status));
  // No percent chance over a listed closure. This reads the reports, not the scorecard.
  if(checkClosures(official?[official]:[],now)?.level==='danger'||['closed','work'].includes(event?.kind))
    return {chance:null,high:null,proxy,rainNext:ai.rainNext60Mm};
  // Run both possible caution states at city sites. An absent feed never implies Open.
  const scenario=caution=>predictStorm(STORM,{...inputs,caution,fresh_caution:0}).closureNext60;
  const estimates=!proxy?[ai.closureNext60]:event?.kind==='caution'?[scenario(1)]:[scenario(0),scenario(1)];
  return {chance:Math.min(...estimates),high:Math.max(...estimates),proxy,rainNext:ai.rainNext60Mm};
}
// Both measures for one crossing, side by side: score and weather are the SCORECARD, oneHour is
// the 1-HOUR PREDICTOR. Either can be missing without changing the other.
export function evaluate(point,radar,closureFlows,report,now,event){
  const official=report&&Math.hypot((report.lon-point.lon)*94000,(report.lat-point.lat)*111000)<20?report:null;
  const fresh=radar?.status==='ok'&&Number.isFinite(radar.time)&&radar.time<=now&&now-radar.time<=1800000;
  const scorecard=rate(point,official,fresh?scorecardWeather(point,radar):null,now,event);
  return {...scorecard,oneHour:fresh?oneHourChance(point,official,radar,closureFlows,now,event):null};
}
