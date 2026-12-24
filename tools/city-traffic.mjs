// Read Tucson street closures separately from county barricades. Publish only traffic fields.
import {writeFileSync} from 'node:fs';
import {normalizeRoadEvents,roadEventTiming} from '../public/logic.js';
const now=Date.now();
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
const [closed,work,incident]=await Promise.all([
  load('GetData',{theDataType:'RoadClosure'}),load('GetConstructionEvents',{type:''}),
  load('GetData',{theDataType:'Incident'})
]);
if(!closed)throw Error('Missing TransView closure list');
const city=s=>/^(city of )?tucson$/i.test((s??'').trim());
const clean=s=>String(s??'').replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim().slice(0,120);
const direct=closed.filter(c=>city(c.jurisdiction));
const roadIncidents=(incident??[]).filter(c=>city(c.jurisdiction)&&/road closed|closure|flood/i.test(c.trafficImpacts??''));
const jobs=(work??[]).filter(c=>city(c.Jurisdiction));
const entries=[];
for(const r of [...direct,...roadIncidents]){
  const [e]=normalizeRoadEvents([r],[]);
  if(!e)continue;
  const text=clean(r.trafficImpacts);
  const kind=/^road closed\b/i.test(text)?'closed':/caution/i.test(text)?'caution':'restriction';
  entries.push({id:e.id,kind,name:clean(e.headline),parts:e.parts,reported:clean(r.created),
    flood:/\bflood(ing|ed)?\b/i.test([r.headline,r.description,text].join(' '))});
}
for(const e of normalizeRoadEvents([],jobs)){
  if(!e.closed||roadEventTiming(e,now)!=='active')continue;
  entries.push({id:e.id,kind:'work',name:clean(e.headline),parts:e.parts,stop:e.stop});
}
const output={checked:now,work:!!work,incidents:!!incident,entries};
console.log('City traffic',entries.length,'listings',direct.length,'closure records',jobs.length,'work records');
writeFileSync(process.argv[2],JSON.stringify(output)+'\n');
