// Tucson Metro uses the 1-hour model's learned weather inputs for the scorecard.
// County closure probability stays a separate output. No road simulation or routing here.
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
// SCORECARD. One weather vote, even when radar and the learned forecast agree.
// A model signal alone cannot declare a road closed. Unknown status never becomes Open.
export function rate(point,official,weather,now){
  const check=official?checkClosures([official],now):null;
  const checks=[];
  if(check && ['danger','caution'].includes(check.level))checks.push(check);
  if(weather){
    const {mm,hour,three,weight}=weather;
    const meets=k=>hour>=RAIN.local[k].h1*25.4 || three>=RAIN.local[k].h3*25.4;
    const level=meets('caution')||mm>=RAIN.local.caution.h1*25.4?'caution':
      meets('watch')||mm>=RAIN.local.watch.h1*25.4||weight>=.5?'watch':'ok';
    checks.push({level});
  }
  const level=checks.length?worst(checks.map(c=>c.level)):'unknown';
  const score=riskScore({level,checks});
  const status=check?.level==='danger'?'County closure':check?.level==='caution'?'County caution':
    point.city?'City inventory · status unknown':check?.level==='ok'?'County lists open':'County status unknown';
  return {score,status,weather,details:check?.detail};
}
export function evaluate(point,radar,closureFlows,report,now){
  const official=report&&Math.hypot((report.lon-point.lon)*94000,(report.lat-point.lat)*111000)<20?report:null;
  if(radar?.status!=='ok'||!Number.isFinite(radar.time)||radar.time>now||now-radar.time>1800000)
    return rate(point,official,null,now);
  const values=closurePointFeatures({...point,status:official?.status},{radar,closureFlows,now});
  const x=Object.fromEntries(CLOSURE_TREE_MODEL.features.map((k,i)=>[k,values[i]]));
  if(![x.rain_1h_near,x.rain_3h_near,x.flash_crest_near,x.flash_ffg_near,x.flash_crest_rise].every(Number.isFinite))
    return rate(point,official,null,now);
  const inputs=stormInputs(point,point.i,radar,x,now);
  const ai=predictStorm(STORM,inputs);
  const known=official?.statusKnown && /^(open|proceed with caution)$/i.test(official.status);
  return rate(point,official,{hour:x.rain_1h_near,three:x.rain_3h_near,mm:ai.rainNext60Mm,
    weight:ai.stormWeight,chance:known?ai.closureNext60:null},now);
}
