import test from 'node:test';
import assert from 'node:assert/strict';
import {previewUrl,directions,routeChecks} from '../public/metro-nav.js';

const from={lat:32.2,lon:-111},to={lat:32.2,lon:-110.99};
const line=[[-111,32.2],[-110.99,32.2]];
test('route preview and driving directions use provider-specific coordinate order',()=>{
  assert.match(previewUrl(from,to),/driving\/-111,32.2;-110.99,32.2\?/);
  const q=new URL(directions(to,from)).searchParams;
  assert.equal(q.get('destination'),'32.2,-110.99');
  assert.equal(q.get('origin'),'32.2,-111');
  assert.equal(q.get('travelmode'),'driving');
  assert.ok(!new URL(directions(to,{...from,device:true})).searchParams.has('origin'));
  assert.equal(directions({lat:NaN,lon:0}),null);
  assert.equal(previewUrl(null,to),null);
});
test('route review catches crossing lines even when all vertices are distant',()=>{
  const cross={kind:'closed',name:'Cross road',parts:[[[-110.995,32.202],[-110.995,32.198]]]};
  const near={kind:'caution',parts:[[[-110.993,32.2003]]]};
  const far={kind:'work',parts:[[[-110.998,32.201],[-110.997,32.201]]]};
  const result=routeChecks(line,[],[cross,near,far]);
  assert.deepEqual(result.traffic,[cross,near]);
  assert.equal(result.blocked,true);
  assert.equal(routeChecks(line,[],[far,near]).blocked,false);
});
test('risk ratings, unknown readings and unavailable traffic stay distinct',()=>{
  const severe={lon:-110.995,lat:32.2,result:{score:5}};
  const moderate={...from,result:{score:3}};
  const far={...severe,lat:32.3};
  const result=routeChecks([...line,line[1]],[moderate,to,severe,far],null);
  assert.equal(result.nearby,3);
  assert.equal(result.unknown,1);
  assert.equal(result.blocked,true);
  assert.deepEqual(result.warnings,[severe,moderate]);
});

import {rankRoutes,probes,viaPoint} from '../public/metro-detours.js';
import {readRoutes} from '../public/metro-nav.js';
import {STORM} from '../public/storm-model.js';
const direct={geometry:{coordinates:line},duration:80,distance:940};
const other={geometry:{coordinates:[line[0],[-110.995,32.204],line[1]]},duration:100,distance:1150};
const crossing={lon:-110.995,lat:32.2,name:'Dip',result:{score:1,weather:{chance:STORM.testCut}}};
const options=[direct,other];
test('a 1-hour forecast alone diverts the drive, including the exact cutoff',()=>{
  const {base,pick}=rankRoutes(options,from,to,[crossing],[]);
  assert.equal(pick.route,other);
  assert.equal(base.check.blocked,false);
  assert.equal(base.check.forecasts.length,1);
  assert.equal(crossing.result.score,1);
  assert.deepEqual(pick.check.hazards,[]);
  const q=new URL(directions(to,from,viaPoint(base,pick))).searchParams;
  assert.equal(q.get('waypoints'),'32.204,-110.995');
  assert.match(previewUrl(from,to),/alternatives=3/);
  assert.equal(rankRoutes(options,from,to,[],[]).pick.route,direct);
});
test('both fallback hints yield checkable driving requests, never unchecked detours',()=>{
  const {base,pick}=rankRoutes([direct],from,to,[crossing],[]);
  assert.equal(pick,null);
  const hints=probes(base,from,to);
  assert.equal(hints.length,2);
  for(const hint of hints)assert.match(previewUrl(from,to,hint),/radiuses=150;400;150/);
  const blocked={...crossing,...to,result:{score:5}};
  const all=rankRoutes(options,from,to,[blocked],[]);
  assert.equal(all.pick,null);
  assert.deepEqual(probes(all.base,from,to),[]);
});
test('traffic closure and flood notices veto. Routine work only influences preference',()=>{
  const event={name:'A St',parts:[[[-110.995,32.2]]]};
  for(const kind of ['workClosure','closed','caution']){
    assert.equal(rankRoutes(options,from,to,[],[{...event,kind}]).pick.route,other);
  }
  assert.equal(rankRoutes([direct],from,to,[],[{...event,name:'Flooding',kind:'restriction'}]).pick,null);
  assert.equal(rankRoutes([direct],from,to,[],[{...event,kind:'construction'}]).pick.route,direct);
  assert.equal(rankRoutes(options,from,to,[],[{...event,kind:'incident'}]).pick.route,other);
});
test('a stale estimate is unknown and a live scorecard caution independently diverts',()=>{
  const unknown={...crossing,result:{score:1,weather:null}};
  assert.equal(rankRoutes([direct],from,to,[unknown],null).base.check.noForecast,1);
  assert.equal(rankRoutes(options,from,to,[{...crossing,result:{score:3}}],null).pick.route,other);
  const dryClosure={...crossing,result:{score:1,officialClosed:true,weather:{chance:null}}};
  const check=routeChecks(direct.geometry.coordinates,[dryClosure],[]);
  assert.equal(check.blocked,true);
  assert.match(check.hazards[0].reason,/Closure/);
  assert.equal(rankRoutes(options,from,to,[dryClosure],[]).pick.route,other);
  const dryNotice={...crossing,result:{score:1,officialCaution:true,weather:{chance:0,high:0}}};
  assert.equal(rankRoutes(options,from,to,[dryNotice],null).pick.route,other);
  assert.equal(routeChecks(line,[dryNotice],[]).warnings.length,1);
  assert.equal(rankRoutes(options,from,to,[{...crossing,result:{score:1,weather:{chance:0,high:1}}}],[]).pick.route,direct);
});
test('check gaps to snapped endpoints and reject broken provider geometry',()=>{
  const stop={...crossing,lon:-110.9999,result:{score:5}};
  const snapped={...direct,geometry:{coordinates:[[-110.999,32.2],line[1]]}};
  assert.equal(rankRoutes([snapped],from,to,[stop],[]).pick,null);
  assert.deepEqual(readRoutes({code:'Ok',routes:[null,direct,{...direct,duration:NaN},{...direct,geometry:{coordinates:[null,line[1]]}}]}),[direct]);
  assert.deepEqual(readRoutes({code:'NoRoute'}),[]);
});
