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
