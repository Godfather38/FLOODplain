// City-only retrospective paired replay of the live scoring code. Raw grid extracts built by crops.py.
import fs from 'node:fs';
import {points,evaluate} from '../../public/metro-model.js';
import {sample} from '../../public/mrms.js';
import {midnight,H} from '../../public/storm-history.js';
import {SITES} from '../../public/storm-sites.js';
import {STORM} from '../../public/storm-model.js';
import {outlook} from '../../public/metro-road.js';
const observations=JSON.parse(fs.readFileSync(new URL('observations.json',import.meta.url)));
function radar(at){
  function grid(k,t){
    const file=fs.readFileSync(process.argv[2]+'/'+k+'-'+t/1000+'.bin');
    if(file.length!==66000)throw Error('Unexpected grid');
    return {time:t,r0:2220,c0:1820,lat0:54.995,lon0:230.005,di:.01,dj:.01,rows:110,cols:150,
      values:new Float32Array(file.buffer,file.byteOffset,16500)};
  }
  const day=midnight(at),wet=grid(3,day);
  const project=g=>SITES.map(([,lat,lon])=>{const x=sample(g,lat,lon).max3;return Number.isFinite(x)?x:null;});
  const rain=[grid(0,at),grid(0,at-H),grid(0,at-2*H)],crest=[grid(1,at),grid(1,at-H)];
  // The short replay starts at the oldest rain grid, without earlier CREST or gauges.
  return {time:at,status:'ok',changes:[],rain,crest,ffg:[grid(2,at)],history:{day,wet:project(wet),
    frames:[{at:at-2*H,r:project(rain[2]).map(v=>v??0),c:SITES.map(()=>0)}]}};
}
function run(w,at){
  const data=radar(at);
  const list=points.filter(p=>p.city&&p.area==='Ward '+w)
    .map(p=>({...p,result:evaluate(p,data,{},null,at)}));
  const info=outlook(list);
  if(!info.count)throw Error('No data in ward '+w);
  return {list,info,road:list.some(p=>['watch','caution'].includes(p.result.weather?.road?.level))};
}
const result=[];
for(let ward=1;ward<=6;ward++){
 const rows=observations.filter(x=>+x.ward===ward);
 const row={ward,sites:points.filter(p=>p.city&&p.area==='Ward '+ward).length,closures:0,flagged:0,matched:0,exactHits:0,
   floodHours:0,flaggedFlood:0,priorDay:0,roadHits:0,roadPrior:0,roadClosures:0,roadExact:0,controlWatch:0,controlProbability:0};
 for(const x of rows){
   const event=run(ward,x.at*1000),control=run(ward,x.at*1000-24*H);
   const hit=event.info.low>=STORM.testCut;
   if(x.observations.some(y=>y.closure)){
     row.closures++;row.controlWatch+=+control.road;row.controlProbability+=+(control.info.low>=STORM.testCut);row.flagged+=+hit;row.roadClosures+=+event.road;
     for(const obs of x.observations.filter(y=>y.point)){
       const m=event.list.find(p=>p.id===obs.point);
       if(!m?.result.weather)throw Error(obs.point);
       row.matched++;row.roadExact+=+(m.result.weather.road.level!=="ok");row.exactHits+=+(m.result.weather.chance>=STORM.testCut);
     }
   }
   if(x.at>=Date.UTC(2025,0)/1000){
     row.floodHours++;row.flaggedFlood+=+hit;row.priorDay+=+(control.info.low>=STORM.testCut);
     row.roadHits+=+event.road;row.roadPrior+=+control.road;
   }
 }
 result.push(row);
}
console.table(result);
fs.writeFileSync('public/metro-bench.js','// Offline city-only ward replay. See docs/METRO.md for definitions.\nexport const bench='+JSON.stringify(result,null,2)+';\n');
