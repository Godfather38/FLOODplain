import test from 'node:test';
import assert from 'node:assert/strict';
import {points,matches,evaluate,rate} from '../public/metro-model.js';
import {latestWithLags} from '../public/mrms.js';
import {H,midnight} from '../public/storm-history.js';
import {SITES} from '../public/storm-sites.js';
test('Metro covers the six wards and searchable county points',()=>{
  assert.equal(points.length,493);
  assert.equal(new Set(points.map(p=>p.id)).size,493);
  for(let w=1;w<=6;w++)assert.ok(points.some(p=>matches(p,'Ward '+w,'')));
  assert.ok(points.some(p=>matches(p,'Marana','sandario road')));
  assert.ok(points.some(p=>matches(p,'Ward 3','Bronx')));
});
test('Metro scorecard uses weather once and respects county closures even without radar',()=>{
  const p=points[0],now=Date.now(),wet={hour:16,three:20};
  assert.equal(rate(p,null,wet,now).score,3);
  assert.equal(rate(p,{...p,status:'Proceed with Caution'},wet,now).score,4);
  assert.equal(evaluate(p,null,{},{...p,status:'Closed'},now).score,5);
  assert.equal(evaluate(p,{status:'ok',time:now-1800001},{},null,now).score,null);
  assert.equal(rate(p,null,{hour:0,three:0},now).score,1);
  // Real December 28 dry-weather case: the October 6 El Tiro county caution.
  const date=Date.UTC(2026,11,28,16,32);
  const dry={hour:0,three:0,road:{level:'ok'}};
  const older={...p,location:'El Tiro Rd west of Cocio Rd',status:'Proceed with Caution',updated:'10/06/26, 12:09'};
  const lowered=rate(p,older,dry,date);
  assert.equal(lowered.score,1);
  assert.equal(lowered.status,'County caution · 10/06/26');
  assert.match(lowered.details,/Proceed with Caution.*updated 10\/06\/26/);
  assert.equal(lowered.officialCaution,true);
  assert.equal(lowered.weather,dry);
  assert.equal(rate(p,{...older,updated:'12/28/26, 08:00'},dry,date).score,3);
  assert.equal(rate(p,{...older,updated:'11/31/26, 08:00'},dry,date).score,3);
  assert.equal(rate(p,{...older,updated:null},dry,date).score,3);
  assert.equal(rate(p,older,null,date).score,3);
  assert.equal(rate(p,older,{...dry,road:null},date).score,3);
  assert.equal(rate(p,older,{...dry,three:NaN},date).score,3);
  assert.equal(rate(p,older,wet,date).score,4);
  assert.equal(rate(p,older,{...dry,road:{level:'caution'}},date).score,4);
  const closed={...older,status:'Closed',updated:'11/01/26, 19:57'};
  const wilds=rate(p,closed,dry,date);
  assert.equal(wilds.score,1);
  assert.equal(wilds.officialClosed,true);
  assert.match(wilds.status,/CLOSED.*11\/01\/26.*Do not enter/);
  for(const w of [null,wet,{...dry,road:null}])assert.equal(rate(p,closed,w,date).score,5);
  for(const updated of [null,'12/02/26, 10:53','12/28/26, 09:01'])
    assert.equal(rate(p,{...closed,updated},dry,date).score,5);
  const nogales=rate(p,{...older,updated:'12/02/26, 10:53'},dry,date);
  assert.equal(nogales.score,1);
  assert.equal(nogales.officialCaution,true);
  assert.equal(rate(p,{...older,updated:'12/21/26, 01:00'},dry,date).score,3);
  assert.equal(rate(p,older,dry,date,{kind:'closed'}).score,5);
});
// SCORECARD (1-5 rating) and 1-HOUR PREDICTOR (percent chance) stay apart on Metro: docs/SCORING.md.
const grid=(time,v)=>({time,r0:2220,c0:1820,lat0:54.995,lon0:230.005,di:.01,dj:.01,rows:110,cols:150,values:new Float32Array(16500).fill(v)});
function wetRadar(now,{rain=[0,0,0],crest=[0,0],ffg=0}={}){
  const day=midnight(now);
  return {status:'ok',time:now,changes:[],rain:rain.map((v,k)=>grid(now-k*H,v)),crest:crest.map((v,k)=>grid(now-k*H,v)),ffg:[grid(now,ffg)],
    history:{day,wet:SITES.map(()=>0),frames:[{at:now-2*H,r:SITES.map(()=>0),c:SITES.map(()=>0)}]}};
}
test('Metro 1-hour predictor never moves the 1-5 scorecard',()=>{
  const now=Date.UTC(2026,7,1,22),p=points[0];
  // FLASH guidance and river gauges belong to the 1-hour predictor only.
  const calm=evaluate(p,wetRadar(now),{},null,now);
  const loaded=evaluate(p,wetRadar(now,{ffg:400}),{},null,now);
  assert.notEqual(loaded.oneHour.chance,calm.oneHour.chance);
  assert.equal(loaded.score,calm.score);
  assert.equal(calm.score,1);
  // The same radar rates the same when the predictor can't run at all.
  const radar=wetRadar(now,{rain:[12,0,0],crest:[.5,.1]});
  const both=evaluate(p,radar,{},null,now),alone=evaluate(p,{...radar,history:null},{},null,now);
  assert.ok(Number.isFinite(both.oneHour.chance));
  assert.equal(alone.oneHour,null);
  assert.equal(alone.score,3);
  assert.deepEqual(alone.weather,both.weather);
  assert.deepEqual(Object.keys(both.weather).sort(),['hour','road','three']);
  // A listed closure hides the percent chance. It doesn't change it into a rating.
  const shut=evaluate(p,radar,{},{...p,status:'Closed'},now);
  assert.equal(shut.score,5);
  assert.equal(shut.oneHour.chance,null);
  assert.equal(shut.oneHour.high,null);
});
test('Newest and lagged scans start concurrently',async()=>{
  let count=0,peak=0;
  await latestWithLags('test',Date.UTC(2026,1,2,2),[3600000,7200000],{},async url=>{
    if(url.includes('list-type'))return new Response([0,1,2].map(h=>'<Key>x_20260202-0'+h+'0000.grib2.gz</Key>').join(''));
    peak=Math.max(peak,++count);await Promise.resolve();count--;
    return new Response('',{status:404});
  });
  assert.equal(peak,3);
});

import {roadSignal,matchEvent,freshEvents,outlook} from '../public/metro-road.js';
import {bench} from '../public/metro-bench.js';
import {profiles} from '../public/metro-heights.js';
test('Next-hour city scenarios and road signal remain separate from traffic reports',()=>{
 const c=points.find(p=>p.name==='6th ave Underpass');
 const closure={name:'6th Ave closed',kind:'closed',parts:[[[c.lon,c.lat]]]};
 assert.equal(matchEvent(c,[{...closure,name:'Stone Ave'}]),undefined);
 assert.equal(matchEvent(c,[closure]),closure);
 assert.equal(freshEvents({checked:0,entries:[closure]},46*60000),null);
 assert.equal(evaluate(c,null,{},null,100,closure).score,5);
 assert.equal(roadSignal(c,0,0,0).level,'ok');
 assert.equal(roadSignal(c,40,40,4).level,'caution');
 assert.equal(roadSignal(c,null,0,0),null);
 assert.deepEqual(roadSignal(c,1,1,1).profile,profiles[c.id]);
 assert.equal(Object.keys(profiles).length,488);
 assert.equal(bench.length,6);
 assert.equal(bench.reduce((n,b)=>n+b.sites,0),123);
 assert.equal(bench.find(b=>b.ward===2).closures,0);
 assert.deepEqual(outlook([{result:{oneHour:{chance:.01,high:.03}}},{result:{oneHour:{chance:.02,high:.025}}}]),
   {count:2,total:2,low:.02,high:.03,closures:0});
});
