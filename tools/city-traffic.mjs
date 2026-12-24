// Read Tucson street closures separately from county barricades. Publish only traffic fields.
import {writeFileSync} from 'node:fs';
import {normalizeRoadEvents,roadEventTiming} from '../public/logic.js';
import {pathToFileURL} from 'node:url';
async function load(method,body) {
  for(const origin of ['https://maps.pagregion.com/transview/','https://transview.org/']){
    try {
      const res=await fetch(origin+'Map.aspx/'+method,{method:'POST',
        headers:{'Content-Type':'application/json; charset=utf-8',Referer:origin+'Map.aspx'},
        body:JSON.stringify(body),signal:AbortSignal.timeout(18000)});
      if(!res.ok)continue;
      const {d}=await res.json();
      if(d && (method==='GetData'?Array.isArray(d):typeof d==='object'))return Object.values(d);
    }catch{}
  }
  return null;
}
const city=s=>/^(city of )?tucson$/i.test((s??'').trim());
const clean=s=>String(s??'').replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim().slice(0,120);
// MULTIPOINT identifies separate pins. Never connect them across unrelated roads.
function geometry(e){
  return e.type==='MULTIPOINT'?e.parts.flat().map(pt=>[pt]):e.parts;
}
const bounds=[-111.35,31.99,-110.55,32.55];
function trafficRows(closed,work,incident,now){
  const rows=[];
  const title=e=>clean(e.headline).replace(/\bUnknown\b/gi,'').trim();
  for(const e of normalizeRoadEvents(closed,work,bounds)){
    const name=title(e);
    if(!name)continue;
    const base={name,parts:geometry(e)};
    if(e.id.startsWith('work-')){
      if(roadEventTiming(e,now)!=='active')continue;
      const {start,stop,dailyStart,dailyEnd}=e;
      rows.push({...base,kind:e.closed?'workClosure':'work',start,stop,dailyStart,dailyEnd});
    }else rows.push({...base,kind:e.closed?'closed':'restriction'});
  }
  // Exclude unrelated calls, source IDs, free text, and exact dispatch locations.
  for(const e of normalizeRoadEvents(incident,[],bounds)){
    if(!/traffic incident|traffic accident|traffic collision|vehicle crash|motor vehicle accident/i.test(e.headline))continue;
    const [lon,lat]=e.parts[0][0];
    rows.push({kind:'incident',name:'Approximate location',parts:[[[+lon.toFixed(3),+lat.toFixed(3)]]]});
  }
  return rows;
}
export function buildFeed(closed,work,incident,now){
  const direct=closed.filter(c=>city(c.jurisdiction));
  const roadIncidents=(incident??[]).filter(c=>city(c.jurisdiction)&&/road closed|closure|flood/i.test(c.trafficImpacts??''));
  const jobs=(work??[]).filter(c=>city(c.Jurisdiction));
  const entries=[];
  for(const r of [...direct,...roadIncidents]){
    const [e]=normalizeRoadEvents([r],[]);
    if(!e)continue;
    const text=clean(r.trafficImpacts);
    const kind=/^road closed\b/i.test(text)?'closed':/caution/i.test(text)?'caution':'restriction';
    entries.push({id:e.id,kind,name:clean(e.headline),parts:geometry(e),reported:clean(r.created),
      flood:/\bflood(ing|ed)?\b/i.test([r.headline,r.description,text].join(' '))});
  }
  for(const e of normalizeRoadEvents([],jobs)){
    if(!e.closed||roadEventTiming(e,now)!=='active')continue;
    entries.push({id:e.id,kind:'work',name:clean(e.headline),parts:geometry(e),stop:e.stop});
  }
  return {checked:now,work:!!work,incidents:!!incident,entries,
    traffic:trafficRows(closed,work,incident,now)};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [closed,work,incident]=await Promise.all([
    load('GetData',{theDataType:'RoadClosure'}),load('GetConstructionEvents',{type:''}),
    load('GetData',{theDataType:'Incident'})
  ]);
  if(!closed)throw Error('Missing TransView closure list');
  const output=buildFeed(closed,work,incident,Date.now());
  console.log('Tucson closure listings',output.entries.length,'regional traffic reports',output.traffic.length);
  writeFileSync(process.argv[2],JSON.stringify(output)+'\n');
}
