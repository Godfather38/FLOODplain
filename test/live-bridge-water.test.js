import test from 'node:test';
import assert from 'node:assert/strict';
import { liveBridgeWater, loadLiveBridgePublication } from '../public/simulation/live-bridge-water.js';

const commit='f'.repeat(40), stamp=t=>'2026-12-02T'+t+':00Z';
const times=['06:00','06:30','07:00','07:30'].map(stamp);
const now=Date.parse(stamp('06:45'));
const fp={id:'sc-trico-marana',lon:-111.27985,lat:32.45369,routes:['trico']};
function fixture(){
  return {fp, road:{location:{type:'Point',coordinates:[fp.lon,fp.lat]},roadwayEstimate:{verticalDatum:'NAVD88',elevationM:590.85}},
    pub:{commit, manifest:{schema:'floodplain-all-route-web/v1',live:true,builtAt:stamp('06:42'),cases:[{
      key:'northern',routes:['trico'],status:'complete',runId:'fixture-live-20261202',issuedAt:stamp('06:40'),validFrom:times[0],validTo:times.at(-1),
      nativeCells:400000,sourceManifestSha256:'a'.repeat(64),routePoints:[{id:fp.id,lon:fp.lon,lat:fp.lat,routes:['trico'],slot:27,nativeCell:351708}],
      frames:times.map(time=>({time})),
    }]},points:{meaning:'Exact native values at each route point: zs = water surface NAVD88 m, depth = native volume / full cell area (m), per frame time; null = no value.',
      cases:{northern:{times:[...times],points:{[fp.id]:{slot:27,depth:[0,1,.3,.4],zs:[null,600,586.4,586.46]}}}}}}
  };
}

test('current exact native wet frames compare with the same-datum bridge, without old values',()=>{
  const {pub,road}=fixture(), v=liveBridgeWater(pub,fp,road,now);
  assert.equal(v.status,'estimated');assert.equal(v.waterM,586.46);assert.equal(v.time,times[3]);
  assert.ok(v.differenceM>4.38&&v.differenceM<4.4);
  assert.match(v.pointsUrl,new RegExp(commit+'/route-points[.]json$'));
});

test('expired, future, absent and non-covering publications fail closed',()=>{
  for(const change of [
    p=>{p.manifest.cases[0].issuedAt=stamp('03:40')},
    p=>{p.manifest.cases[0].issuedAt=stamp('06:46')},
    p=>{p.manifest.cases=[]},
    p=>{p.manifest.cases[0].validFrom=stamp('07:00')},
    p=>{p.manifest.cases[0].validTo=stamp('06:30')},
    p=>{p.manifest.live=false},
  ]){const {pub,road}=fixture();change(pub);assert.equal(liveBridgeWater(pub,fp,road,now).status,'unavailable');}
  assert.equal(liveBridgeWater(null,fp,fixture().road,now).status,'unavailable');
});

test('wrong datum, location, or no exact point fails closed',()=>{
  for(const change of [
    ({road})=>{road.roadwayEstimate.verticalDatum='NGVD29'},
    ({road})=>{road.location.coordinates[1]+=.00001},
    ({pub})=>{pub.manifest.cases[0].routePoints[0].lon+=.000001},
    ({pub})=>{pub.manifest.cases[0].routePoints=[]},
    ({pub})=>{pub.points.meaning=pub.points.meaning.replace('NAVD88 m', 'NGVD29 ft')},
    ({pub})=>{pub.manifest.cases.push(structuredClone(pub.manifest.cases[0]))},
  ]){const f=fixture();change(f);assert.equal(liveBridgeWater(f.pub,fp,f.road,now).status,'unavailable');}
});

test('point/frame mismatch or incomplete remaining wet samples cannot return bridge clearance',()=>{
  for(const change of [
    s=>{s.slot=23},
    s=>{s.depth[2]=null},
    s=>{s.zs[3]=null},
    s=>{s.zs.pop()},
  ]){const {pub,road}=fixture();change(pub.points.cases.northern.points[fp.id]);assert.equal(liveBridgeWater(pub,fp,road,now).status,'unavailable');}
  for(const change of [c=>{c.times[2]=stamp('07:15')},c=>{c.runId='other-run'}]){
    const {pub,road}=fixture();change(pub.points.cases.northern);assert.equal(liveBridgeWater(pub,fp,road,now).status,'unavailable');
  }
});

test('dry (numeric depth zero) does not use terrain as water or substitute null',()=>{
  const {pub,road}=fixture(), point=pub.points.cases.northern.points[fp.id];
  point.depth[2]=0;point.depth[3]=0;point.zs[2]=null;point.zs[3]=600;
  const v=liveBridgeWater(pub,fp,road,now);
  assert.equal(v.status,'dry');assert.equal(v.differenceM,undefined);assert.equal(v.waterM,undefined);
});

test('loader resolves a public commit then requests only those two immutable point assets',async()=>{
  const {pub}=fixture(), seen=[];
  const res=await loadLiveBridgePublication(async(url)=>{
    seen.push(url);
    if(url.includes('/git/ref/')) return Response.json({ref:'refs/heads/live-all-route-web',object:{type:'commit',sha:commit}});
    assert.match(url,new RegExp('raw.githubusercontent.com/.+/'+commit+'/'));
    return Response.json(url.endsWith('package.json')?pub.manifest:pub.points);
  });
  assert.equal(seen.length,3);assert.deepEqual(res,pub);
  let called=0;
  await assert.rejects(loadLiveBridgePublication(async()=>{called++;return Response.json({ref:'wrong',object:{sha:commit,type:'commit'}});}));
  assert.equal(called,1);
});
