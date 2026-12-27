import {test} from 'node:test';
import assert from 'node:assert/strict';
import {points,evaluate} from '../public/metro-model.js';
import {profiles} from '../public/metro-heights.js';
import {missingRoadLevel,reviewedFallback} from '../public/metro-fallback.js';

const now=Date.UTC(2026,11,27,19);
const county=points.find(p=>!p.city&&profiles[p.id]);
const city=points.find(p=>p.city&&profiles[p.id]);
const sample={rain_1h_near:0,rain_3h_near:0,flash_crest_near:0,flash_crest_rise:0,flash_ffg_near:0};
function radar(p,rain=0){
  const cell=(lag,v=0)=>({time:now-lag*3600000,r0:0,c0:0,rows:1,cols:1,
    lat0:p.lat,lon0:360+p.lon,di:.01,dj:.01,values:[v]});
  return {changes:[],history:{day:0,frames:[{at:now-7200000,r:{[p.i]:0},c:{[p.i]:0}}]},
    status:'ok',time:now,rain:[cell(0,rain),cell(1),cell(2)],crest:[cell(0),cell(1)],ffg:[cell(0)]};
}
// Artificial constant output for testing scorecard plumbing only.
function fixture(p){
  return {target:'fresh county flood caution or closure',eligible_for_scorecard:true,
    validation:{outcome:'observed road hazard',pointIds:[p.id],watch:.2,caution:.4},
    weights:Array(14).fill(0),calibration:[0,1]};
}
test('Metro fallback stays off for unreviewed outputs and outside the validated inventory',()=>{
  assert.equal(reviewedFallback,null);
  const model=fixture(county),scan=radar(county);
  for(const m of [null,{...model,eligible_for_scorecard:false},{...model,validation:null},
    {...model,validation:{...model.validation,outcome:'county notices'}},fixture(city),
    {...model,weights:[]},{...model,calibration:[NaN,1]}]){
    assert.equal(missingRoadLevel(county,scan,sample,now,m),null);
  }
  const p=points.find(p=>!profiles[p.id]);
  assert.equal(missingRoadLevel(p,radar(p),sample,now,fixture(p)),null);
});
test('Current SFINCS including zero water, pending coverage and unknown states suppress the fallback',()=>{
  const scan=radar(county);
  for(const sfincs of [0,{status:'ok',maxOver:0},{status:'current',maxOver:.6},{status:'loading'},{}]){
    const p={...county,sfincs};
    assert.deepEqual(evaluate(p,scan,{},null,now,null,fixture(p)),evaluate(p,scan,{},null,now,null));
  }
  for(const sfincs of [null,{status:'unavailable'},{status:'stale'}]){
    assert.equal(missingRoadLevel({...county,sfincs},scan,sample,now,fixture(county)),'caution');
  }
});
test('Metro scorecard consumes one weather vote, preserves +1 hour and yields to official reports',()=>{
  for(const p of [county,city]){
    const model=fixture(p),scan=radar(p);
    const before=evaluate(p,scan,{},null,now,null);
    const after=evaluate(p,scan,{},null,now,null,model);
    assert.ok(before.score<3);
    assert.ok(Number.isFinite(before.weather.chance));
    assert.deepEqual(after,{...before,score:3});
    assert.equal(evaluate(p,radar(p,30),{},null,now,null,model).score,3);
    assert.equal(evaluate(p,scan,{},null,now,{kind:'caution'},model).score,4);
    const closed=evaluate(p,scan,{},null,now,{kind:'closed'},model);
    assert.equal(closed.score,5);
    assert.equal(closed.weather.chance,null);
  }
  assert.equal(evaluate(county,radar(county),{},{...county,status:'Closed'},now,null,fixture(county)).score,5);
});
test('Misaligned, missing, stale and future inputs contribute nothing',()=>{
  const scan=radar(county),m=fixture(county);
  for(const t of [now-1,now+1800001])assert.equal(missingRoadLevel(county,scan,sample,t,m),null);
  assert.equal(missingRoadLevel(county,scan,{...sample,rain_1h_near:NaN},now,m),null);
  scan.crest[1].time-=700000;
  assert.equal(missingRoadLevel(county,scan,sample,now,m),null);
  scan.crest[1]=null;
  assert.equal(missingRoadLevel(county,scan,sample,now,m),null);
});
