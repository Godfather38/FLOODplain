// 1-hour predictor only. Join radar, persisted weather, public status history and terrain.
import { sample } from './mrms.js?v=dev';
import { SITES, N } from './storm-sites.js?v=dev';
import { FROM, EVENTS } from './storm-events.js?v=dev';
import { H, valid, top, midnight, fillHistory, storeAt } from './storm-history.js?v=dev';
import { predictStorm, STORM, UPSTREAM_MS, validUpstream } from './storm-model.js?v=dev';
const DAY=24*H, KEY='floodplain.storm.v1.history';
const index=new Map(SITES.map(([id],i)=>[id,i]));
const shared='https://raw.githubusercontent.com/Godfather38/FLOODplain/closure-weather/history.json';
const upstreamUrl='https://raw.githubusercontent.com/Godfather38/FLOODplain/closure-upstream/upstream.json';
const endpoint='https://services2.arcgis.com/UTBp78iglGpbqp1B/arcgis/rest/services/Road_Closures_viewPAG/FeatureServer/1/query';
const dayOf=t=>Math.floor((t-7*H)/DAY);
const dist=(c,i)=>Math.hypot((c.lat-SITES[i][1])*111,(c.lon-SITES[i][2])*94);
const finite=x=>Number.isFinite(x)?x:null;
const cell=(grid,c)=>grid?finite(sample(grid,c.lat,c.lon).max3):null;
async function json(url,fetcher){
  const res=await fetcher(url,{cache:'no-store',signal:AbortSignal.timeout(15000)});
  if(!res.ok)throw Error('History HTTP '+res.status);
  return res.json();
}
function saved(){
  try{return JSON.parse(globalThis.localStorage?.getItem(KEY));}catch{return null;}
}
function write(s){
  try{
    const old=saved();
    if(!valid(old,Date.now())||old.frames.at(-1).at<=s.frames.at(-1).at)
      globalThis.localStorage?.setItem(KEY,JSON.stringify(s));
  }catch{} // Private browsing can disable persistent storage.
}
export async function weather(now,fetcher) {
  const end=top(now)-H;
  const upstream=json(upstreamUrl,fetcher).catch(()=>null); // the other half of the 1-hour predictor; fine without it
  let seed=saved();
  const newest=()=>valid(seed,now)?seed.frames.at(-1).at:0;
  if(newest()<end||seed?.day!==midnight(now)){
    for(const url of [shared,new URL('./storm-seed.json?v=dev',import.meta.url).href]){
      const other=await json(url,fetcher).catch(()=>null);
      if(valid(other,now)&&other.frames.at(-1).at>=newest())seed=other;
      if(newest()>=end)break;
    }
  }
  // Guard against an unbounded national radar download on a phone.
  if(end-newest()>12*H)throw Error('Weather archive is behind');
  const out=await fillHistory(seed,end,now,(url)=>fetcher(url,{signal:AbortSignal.timeout(30000)}),write);
  write(out);
  const u=await upstream;
  return validUpstream(u,SITES.length)?{...out,upstream:u}:out;
}
export async function readChanges(fetcher) {
  const changes=[];
  for(let offset=0;offset<100000;){
    const q=new URLSearchParams({where:"CreationDate >= TIMESTAMP '2026-12-14 00:00:00'",
      outFields:'parentglobalid,_event,_status,_date_time,CreationDate',orderByFields:'objectid',
      returnGeometry:'false',resultOffset:offset,resultRecordCount:1000,f:'json'});
    const body=await json(endpoint+'?'+q,fetcher);
    if(body.error||!Array.isArray(body.features))throw Error('Missing county history');
    for(const {attributes:a} of body.features){
      if(!['Flooding','Ponding Area (Hazard)','Ponding Area Hazard'].includes(a._event)
        ||!a._date_time||!a.CreationDate||a.CreationDate<FROM)continue;
      const i=index.get(a.parentglobalid?.toLowerCase().replace(/[{}]/g,''));
      if(i==null||i>=N)continue;
      const s=(a._status??'').trim().toLowerCase();
      const code=/^(closed|road closed)/.test(s)?2:/^(proceed|road open with)/.test(s)?1:0;
      changes.push([i,Math.max(a._date_time,a.CreationDate),code]);
    }
    if(!body.exceededTransferLimit)return changes;
    if(!body.features.length)break;
    offset+=body.features.length;
  }
  throw Error('Incomplete county history');
}
export function county(now,changes) {
  const rows=EVENTS.map(v=>v.slice());
  for(const [i,at,code] of changes)rows[i].push([at,code]);
  return rows.map(list=>{
    const days=[null,new Set(),new Set()];
    let recent=0,state=0,last=0;
    for(const [at,code] of list){
      if(at>now)continue;
      if(at>last||(at===last&&code>state)){last=at;state=code;}
      if(!code)continue;
      if(dayOf(at)<dayOf(now)-7)days[code].add(dayOf(at));
      if(now-at<3*H)recent+=Math.exp((at-now)/H);
    }
    return {recent,state,last,closed:days[2].size,caution:days[1].size};
  });
}
const memo=new WeakMap();
function context(radar,now){
  let ctx=memo.get(radar);
  if(!ctx||ctx.now!==now){
    const area=radar.rain.slice(0,2).map(grid=>SITES.slice(0,N).map(([,lat,lon])=>cell(grid,{lat,lon})));
    ctx={now,area,status:county(now,radar.changes)};
    memo.set(radar,ctx);
  }
  return ctx;
}
export function siteFor(c) {
  const byId=index.get(c.id);
  if(byId!=null&&dist(c,byId)<.02)return byId;
  let best=.015, match=-1;
  for(let j=0;j<N;j++){
    const d=dist(c,j);
    if(d<best){best=d;match=j;}
  }
  return match;
}
export function stormInputs(c,i,radar,x,now) {
  const {history}=radar;
  const {area,status}=context(radar,now);
  let closed_near=0,caution_near=0,recent_local=0,recent_county=0;
  const sum=[0,0],den=[0,0];
  for(let j=0;j<N;j++){
    const d=dist(c,j), s=status[j];
    recent_county+=s.recent;
    recent_local+=s.recent*Math.exp(-d/10);
    if(i===j)continue;
    if(s.state===2)closed_near+=Math.exp(-d/12);
    if(s.state===1)caution_near+=Math.exp(-d/12);
    if(d<=35)for(let k=0;k<2;k++){
      const r=area[k]?.[j];
      if(r!=null){const w=Math.exp(-d/8);sum[k]+=r*w;den[k]+=w;}
    }
  }
  const own=status[i], [,lat,lon,height,relief,valley]=SITES[i];
  const rain=finite(x.rain_1h_near), crest=finite(x.flash_crest_near);
  const prev=cell(radar.rain[1],c), cprev=cell(radar.crest[1],c);
  const hour=top(now)/1000;
  const u=history.upstream, age=now-u?.time;
  return {hour,...(age>=0&&age<=UPSTREAM_MS?{upstream:[u.open[i],u.caution[i]]}:{}),height,relief,valley,monsoon:x.monsoon,caution:x.caution_now,
    fresh_caution:x.caution_now&&own?.state===1?Math.exp((own.last-now)/(4*H)):0,
    prior_closed:own?.closed??0,prior_caution:own?.caution??0,
    recent_county,recent_local,closed_near,caution_near,
    rain_1h_near:rain,rain_prev_1h_near:prev,rain_3h_near:finite(x.rain_3h_near),
    rain_72h:history.day===midnight(now)?history.wet[i]:null,
    flash_crest_near:crest,flash_crest_rise:finite(x.flash_crest_rise),
    flash_ffg_near:finite(x.flash_ffg_near),gauge_flow:finite(x.gauge_flow),gauge_rise:finite(x.gauge_rise),
    rain_store:storeAt(history,'r',i,radar.rain[0].time,rain,prev),
    crest_store:storeAt(history,'c',i,radar.crest[0].time,crest,cprev),
    area:den[0]?sum[0]/den[0]:null,area_prior:den[1]?sum[1]/den[1]:null};
}
export function stormProbability(c,radar,x,now) {
  const i=siteFor(c);
  if(i<0||!radar.history||!Array.isArray(radar.changes)||
     ![x.rain_1h_near,x.flash_crest_near,x.flash_ffg_near].every(Number.isFinite))return NaN;
  try{return predictStorm(STORM,stormInputs(c,i,radar,x,now)).closureNext60;}
  catch{return NaN;}
}
