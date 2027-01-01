import {showForecastProof} from './forecast-proof.js?v=dev';
import {mountNavigation} from './metro-nav.js?v=dev';
import {mountTraffic,visibleTraffic} from './metro-traffic.js?v=dev';
import {freshEvents,matchEvent,outlook} from './metro-road.js?v=dev';
import {bench} from './metro-bench.js?v=dev';
// Metro shows the SCORECARD (1-5 rating: result.score, result.weather) beside the 1-HOUR PREDICTOR
// (percent chance: result.oneHour). Neither feeds the other. Independent of the routes app.
import {outlines} from './metro-sites.js?v=dev';
import {points,matches,evaluate,countyReports} from './metro-model.js?v=dev';
import {closureGaugeInputs,loadClosureRadar} from './closure-predictor.js?v=dev';
import {parseContinuous} from './logic.js?v=dev';
import {loadGaugeReadings} from './gauge-feed.js?v=dev';
import {SOURCES,USGS_SITES,TEXT_API} from './config.js?v=dev';
import {createStreetMap} from './street-map.js?v=dev';
import {RISK_COLORS,UNKNOWN_COLOR} from './semantic-colors.js?v=dev';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[<>&"]/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;'}[c]));
const time=t=>new Date(t).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit',timeZone:'America/Phoenix'});
const tone=n=>RISK_COLORS[n]??UNKNOWN_COLOR;
const words=['No data','Low','Minor','Moderate','High','Severe'];
const inches=v=>(v/25.4).toFixed(2)+'″';
const coords=p=>[p.lat,p.lon];
showForecastProof($('stamp'));
const area=$('area'),search=$('search');
const regions=[...new Set(points.map(p=>p.area))].sort();
for(const a of [...regions.filter(a=>a.startsWith('Ward ')),...regions.filter(a=>!a.startsWith('Ward '))])
  area.add(new Option(a,a));
const params=new URLSearchParams(location.search);
if(regions.includes(params.get('area'))||params.get('area')==='Tucson')area.value=params.get('area');
search.value=params.get('q')??'';
for(const a of ['','Tucson','Marana',...regions.filter(n=>n.startsWith('Ward '))]){
  const b=document.createElement('button');
  b.textContent=a||'All';b.dataset.area=a;
  b.onclick=()=>{area.value=a;search.value='';filter();};
  $('quick').append(b);
}
$('scale').innerHTML=[1,2,3,4,5].map(n=>`<i style="--tone:${tone(n)}">${n}</i>`).join('');
const map=L.map('map',{minZoom:8,maxZoom:18,preferCanvas:true,scrollWheelZoom:false,zoomSnap:.25});
const streets=createStreetMap(L,map);
streets.street.addTo(map);streets.names.addTo(map);
for(const [name,path] of Object.entries(outlines)){
  L.polygon(path,{color:'#526469',opacity:.48,weight:1,dashArray:'4 4',fill:false,interactive:false}).addTo(map);
}
const layer=L.layerGroup().addTo(map);
let shown=[],selected=null,limit=18,busy=false,radar,flows={},reports=new Map(),checked=0;
const nav=mountNavigation({map,L,points});
const overlay=mountTraffic({map,L});
let feed=null;
// 1-HOUR PREDICTOR (percent chance) text.
const pct=q=>q<.0001?'&lt;0.01%':(q*100).toFixed(2)+'%';
function range(low,high){
  if(!Number.isFinite(low))return busy?'Loading…':'Unavailable';
  return pct(low)===pct(high)?pct(low):pct(low)+'–'+pct(high);
}
function wards(){
  $('wards').innerHTML=bench.map(b=>{
    const name='Ward '+b.ward;
    const local=points.filter(p=>p.city&&p.area===name);
    const result=outlook(local);
    // SCORECARD input shown beside it: the terrain road signal.
    const signals=local.map(p=>p.result?.weather?.road?.level);
    const watch=signals.includes('caution')?'Road caution':signals.includes('watch')?'Road watch':signals.includes('ok')?'Low road signal':'No road data';
    const level=result.closures?'Closure listed':result.count?range(result.low,result.high):busy?'Checking…':'Unavailable';
    return `<button data-ward="${b.ward}" aria-pressed="${area.value===name}">Ward ${b.ward}<strong>${level}</strong><small data-angle="scorecard">${watch}</small><small>${result.count}/${result.total} estimates</small></button>`;
  }).join('');
}
$('wards').onclick=e=>{
  const b=e.target.closest('[data-ward]');
  if(!b)return;
  area.value='Ward '+b.dataset.ward;search.value='';filter();
};
const hits=(n,d)=>d?n+'/'+d:'—';
$('benchRows').innerHTML=bench.map(b=>`<tr><th>${b.ward}</th><td>${hits(b.roadClosures,b.closures)}</td><td>${hits(b.flagged,b.closures)}</td><td>${hits(b.roadHits,b.floodHours)}</td><td>${hits(b.roadPrior,b.floodHours)}</td></tr>`).join('');
const loc=p=>[p.area,p.hood].filter(Boolean).join(' · ');
const desc=p=>p.result?.status??'Checking…';
const priority=p=>p.result?.officialClosed?5:Math.max(p.result?.score??0,p.result?.officialCaution?3:0);
// SCORECARD (1-5 rating) badge.
function badge(p){
  const n=p.result?.score;
  return `<span data-angle="scorecard" class="badge" aria-label="Flood risk ${n?n+' of 5':'unavailable'}" style="--tone:${tone(p.result?.officialClosed?5:n)}">${n??'–'}</span>`;
}
function detail(){
  const p=selected;
  nav.select(p);
  $('selection').hidden=!p;
  if(!p)return;
  const r=p.result,w=r?.weather; // SCORECARD
  const o=r?.oneHour,q=o?.chance; // 1-HOUR PREDICTOR
  const chance=range(q,o?.high);
  $('selection').innerHTML=`<button id="dismiss" aria-label="Close details">×</button>
    <div style="display:flex;gap:10px;align-items:center">${badge(p)}<div><strong>${esc(p.name)}</strong><span class="sub">${esc(loc(p))}</span></div></div>
    <p data-angle="scorecard"><b>Flood risk · ${words[r?.score??0]}</b> · ${esc(desc(p))}</p>
    ${w?`<p>Nearby rain · Last hour <b>${inches(w.hour)}</b>${o?` · <span data-angle="one-hour-predictor">AI next hour <b>${inches(o.rainNext)}</b></span>`:''}</p>`:'<p>'+ (busy?'Checking weather…':'Weather unavailable')+'</p>'}
    ${Number.isFinite(q)?`<p data-angle="one-hour-predictor">${o.proxy?'1-hour closure estimate · Experimental':'County closure in 1 hour'} · <b>${chance}</b></p>`:''}
    ${r?.event?`<p>TransView · ${esc(r.event.name)}</p>`:''}
    ${o?.proxy?'<p class="sub" data-angle="one-hour-predictor">County model applied here. The range tests both possible caution states. City probabilities are uncalibrated.</p>':''}
    ${w?.road?`<p data-angle="scorecard">Road model · ${esc({ok:'Low signal',watch:'Watch',caution:'Caution'}[w.road.level])} · ${w.road.profile?'Terrain near '+esc(w.road.profile[5])+' ≈ '+Math.round(w.road.profile[0]*3.28084).toLocaleString('en-US')+' ft elevation':'Weather only'}</p>`:''}
    <p class="sub">${esc(p.city?'Operation Splash · '+p.kind:r?.details||'County flood inventory')} · ${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}</p>`;
  $('dismiss').onclick=()=>{selected=null;detail();draw(false);fit();};
}
function select(p){
  selected=p;detail();draw(false);map.setView(coords(p),15,{animate:false});
  if(matchMedia('(max-width:760px)').matches)$('map').scrollIntoView({block:'start'});
}
function fit(){
  if(shown.length)map.fitBounds(shown.map(coords),{padding:[19,19],maxZoom:15,animate:false});
  else map.setView([32.23,-110.96],10,{animate:false});
}
function list(){
  wards();
  $('count').textContent=shown.length+' crossing'+(shown.length===1?'':'s');
  $('list').innerHTML=shown.slice(0,limit).map(p=>`<button class="item" data-index="${p.i}" aria-pressed="${p===selected}">
    ${badge(p)}<span class="label">${esc(p.name)}<span class="sub">${esc(loc(p))}</span>
    <span class="status">${esc(desc(p))}</span>
    ${Number.isFinite(p.result?.oneHour?.chance)?`<span data-angle="one-hour-predictor" class="chance">1 hr · ${range(p.result.oneHour.chance,p.result.oneHour.high)}${p.result.oneHour.proxy?' · Experimental':''}</span>`:''}</span><span aria-hidden="true">›</span></button>`).join('')+
    (shown.length>limit?'<button id="more">Show more</button>':shown.length?'':'<p class="empty">No matching crossings in this inventory. Try a nearby street or another area.</p>');
}
$('list').onclick=e=>{
  if(e.target.id==='more'){limit+=30;list();return;}
  const b=e.target.closest('[data-index]');if(b)select(shown.find(p=>p.i===+b.dataset.index));
};
function draw(refit){
  layer.clearLayers();
  shown=[...points].filter(p=>matches(p,area.value,search.value))
    .sort((a,b)=>priority(b)-priority(a)||a.name.localeCompare(b.name));
  for(const p of [...shown].reverse()){
    const n=p.result?.score;
    L.circleMarker(coords(p),{radius:6,weight:1.5,color:'#fff',fillColor:tone(p.result?.officialClosed?5:n),fillOpacity:.94})
      .bindTooltip(esc(p.name)+' · '+(p.result?.officialClosed||p.result?.officialCaution?esc(desc(p))+' · ':'')+'Flood risk '+(n?n+'/5':'–')).on('click',()=>select(p)).addTo(layer);
  }
  if(selected)L.circleMarker(coords(selected),{radius:12,weight:3,color:'#143e43',fill:false,interactive:false}).addTo(layer);
  list();detail();if(refit)fit();
}
function filter(){
  selected=null;limit=18;
  for(const b of $('quick').children)b.setAttribute('aria-pressed',String(b.dataset.area===area.value));
  const url=new URL(location.href);
  for(const [key,v] of [['area',area.value],['q',search.value]])v?url.searchParams.set(key,v):url.searchParams.delete(key);
  history.replaceState(null,'',url);
  draw(true);
}
area.onchange=filter;
let keyTimer;
search.oninput=()=>{clearTimeout(keyTimer);keyTimer=setTimeout(filter,150);};
$('reset').onclick=()=>{area.value='';search.value='';filter();};
const read=async url=>{
  const res=await fetch(url,{signal:AbortSignal.timeout(12000),cache:'no-store'});
  if(!res.ok)throw Error('Feed unavailable');
  return res.json();
};
const cache={
  get(k){try{return JSON.parse(localStorage.getItem(k));}catch{return null;}},
  set(k,v){try{localStorage.setItem(k,JSON.stringify(v));}catch{}}
};
async function gauges(now){
  const sites=Object.keys(USGS_SITES);
  const {series}=await loadGaugeReadings(sites,{store:cache,parse:parseContinuous,fetchJson:read,
    proxyUrl:TEXT_API?TEXT_API+'?feed=usgs':null,
    directUrl:id=>SOURCES.usgs+'/collections/continuous/items?f=json&monitoring_location_id=USGS-'+id+'&parameter_code=00060&time=PT6H&limit=500&skipGeometry=true&properties=time,value,parameter_code'});
  return closureGaugeInputs(sites,series,now);
}
function update(){
  const now=Date.now();
  const events=freshEvents(feed,now);
  overlay.update(feed);
  for(const p of points){
    const event=events&&p.city?matchEvent(p,events):null;
    const report=reports.get(p.id);
    try{p.result=evaluate(p,radar,flows,report,now,event);}
    catch{p.result=evaluate(p,null,flows,report,now,event);}
  }
  const transport=visibleTraffic(feed,now);
  // Include city incident closures even when absent from the regional traffic overlay.
  const routing=transport?.map(e=>e.kind==='work'?{...e,kind:'construction'}:e)??events;
  if(transport&&events){
    for(const e of events){
      if(!routing.some(r=>r.name===e.name&&(r.kind===e.kind||(r.kind==='workClosure'&&e.kind==='work'))&&
          JSON.stringify(r.parts)===JSON.stringify(e.parts)))routing.push(e);
    }
  }
  nav.update(routing,{loading:busy,county:reports.size>0,weather:points.some(p=>p.result.weather),
    partial:!!routing&&!!feed&&(!transport||!feed.work||!feed.incidents)});
  $('citytime').textContent=events?'Tucson · '+events.length+' listings · Checked '+time(feed.checked)+' MST':busy?'Checking Tucson…':'Tucson feed unavailable or stale';
  const weather=points.filter(p=>p.result.weather).length;
  $('stamp').textContent=(weather?'Weather '+time(radar.time)+' MST · '+weather+'/'+points.length+' rated':busy?'Reading radar…':'Weather unavailable')+
    (reports.size?' · County '+time(checked):busy?'':' · County feed unavailable');
  draw(false);
}
async function refresh(){
  if(busy)return;
  busy=true;nav.update(null,{loading:true});$('refresh').disabled=true;$('refresh').textContent='Checking…';
  const now=Date.now();
  const query=new URLSearchParams({where:'1=1',outFields:'GlobalID,Location,Status,Direction,timeUpdated',returnGeometry:'true',outSR:4326,f:'json'});
  const status=read(SOURCES.closures+'/query?'+query).then(countyReports).catch(()=>new Map()).then(v=>{reports=v;checked=Date.now();update();});
  const weather=loadClosureRadar(now,(url,opts)=>fetch(url,opts??{signal:AbortSignal.timeout(30000)})).catch(()=>null);
  const city=read('https://raw.githubusercontent.com/Godfather38/FLOODplain/metro-traffic/city.json')
    .catch(()=>feed).then(value=>{feed=value;update();});
  const gauge=gauges(now).catch(()=>({}));
  await Promise.all([weather.then(value=>{radar=value;update();}),
    gauge.then(value=>{flows=value;if(radar)update();}),status,city]);
  busy=false;$('refresh').disabled=false;$('refresh').textContent='Refresh';update();
}
$('refresh').onclick=refresh;
filter();refresh();
function tick(){
  if(document.hidden)return;
  if(feed&&!freshEvents(feed,Date.now())){feed=null;update();}
  if(radar?.status==='ok'&&Date.now()-radar.time>1800000){radar=null;update();}
  if(!busy&&Date.now()-checked>=600000){reports.clear();update();refresh();}
}
setInterval(tick,30000);
document.addEventListener('visibilitychange',tick);
