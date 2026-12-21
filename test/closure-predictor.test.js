import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {closureGaugeInputs,closureProbability,routeClosureEstimate,closureEstimateHtml,closureTreeProbability,closurePointFeatures,routeClosureModel,closureStatusClass} from '../public/closure-predictor.js';
import {CLOSURE_TREE_MODEL as trees} from '../public/closure-tree-model.js';
const fixture=JSON.parse(fs.readFileSync(new URL('./fixtures/closure-status-pilot.json',import.meta.url)));
const H=3600000,now=fixture.issueTime;
const series=fixture.flows.map(f=>({'00060':[{t:f.validTime-H,v:f.flow-f.rise},{t:f.validTime,v:f.flow}]}));
const inputs=closureGaugeInputs(['a','b'],series,now);
test('production features reproduce a saved held-out probability from the selected model',()=>{
 assert.ok(Math.abs(closureProbability(Object.values(inputs),now)-fixture.expected)<1e-12);
});
test('future samples cannot enter the model and missing or stale history is unavailable',()=>{
 const withFuture=series.map(s=>({'00060':[...s['00060'],{t:now+1,v:999999}]}));
 assert.deepEqual(closureGaugeInputs(['a','b'],withFuture,now),inputs);
 assert.equal(closureProbability(Object.values(inputs),now+3*H),null);
 assert.equal(closureProbability(Object.values(closureGaugeInputs(['a'],[{'00060':[{t:now,v:0}]}],now)),now),null);
 assert.equal(closureProbability([null],now),null);
});
test('official closure suppresses model percent; simulated danger alone does not become official',()=>{
 const r={id:'trico',points:[{checks:[{src:'county',level:'danger'}]}],closureModel:{status:'estimated',hour:0.2,points:[]}};
 assert.equal(routeClosureEstimate(r,{},now).status,'closed');
 assert.doesNotMatch(closureEstimateHtml(r,{},now),/\d+%/);
 r.points[0].checks[0].src='sfincs';
 assert.equal(routeClosureEstimate(r,{},now).status,'estimated');
 assert.equal(routeClosureEstimate(r,{},now).today,null);
 assert.match(closureEstimateHtml(r,{},now),/next hour \(1-hour predictor\): 20%/);
 assert.doesNotMatch(closureEstimateHtml(r,{},now),/today/i);
});
test('the browser tree walk matches scikit-learn on saved rows',()=>{
 for(const [i,x] of trees.check.x.entries()) assert.ok(Math.abs(closureTreeProbability(x.map(v=>v ?? NaN))-trees.check.p[i])<1e-9);
});
// A radar grid covering the app box with one value everywhere.
const flat=(v)=>({lat0:54.995,lon0:230.005,di:0.01,dj:0.01,r0:2250,c0:1860,rows:40,cols:60,values:new Float32Array(2400).fill(v)});
const radar=(rain)=>({status:'ok',time:now,rain:[flat(rain),flat(rain),flat(rain)],crest:[flat(1),flat(0.5)],ffg:[flat(0.2)]});
test('point inputs: rain sums, crest rise, nearest gauges, own status and the others in the box',()=>{
 const pts=[{location:'A Rd at Wash',status:'Proceed with Caution',lat:32.35,lon:-111.1},{location:'B Rd',status:'Closed',lat:32.3,lon:-111.0},{location:'C Rd',status:'Open',lat:32.4,lon:-111.2},{location:'Far Rd',status:'Closed',lat:31.9,lon:-110.5}];
 const x=Object.fromEntries(trees.features.map((f,i)=>[f,closurePointFeatures(pts[0],{radar:radar(2),closures:pts,closureFlows:{'09486500':{cfs:100,rate:-5},'09486350':{cfs:40,rate:3}},now:Date.UTC(2026,7,15,2)})[i]]));
 assert.equal(x.rain_1h_near,2);assert.equal(x.rain_3h_near,6);assert.equal(x.flash_crest_rise,0.5);
 assert.equal(x.caution_now,1);assert.equal(x.box_closed_now,1);assert.equal(x.box_caution_now,0);assert.equal(x.monsoon,1);
 assert.ok(Math.abs(x.gauge_flow-Math.log1p(100))<1e-12);assert.ok(Math.abs(x.gauge_rise-Math.log1p(3))<1e-12);
 assert.equal(closureStatusClass('Road closed except residents and employees'),2);
});
test('route figure combines its open county points, and needs current radar',()=>{
 const feature={properties:{id:'x',legs:[{road:'A Rd'}]},geometry:{type:'LineString',coordinates:[[-111.11,32.35],[-111.09,32.35]]}};
 const closures=[{location:'A Rd at Wash',status:'Open',lat:32.35,lon:-111.1}];
 assert.equal(routeClosureModel(feature,[],{closures,closureRadar:{status:'unavailable'}}).status,'unavailable');
 const dry=routeClosureModel(feature,[],{closures,closureRadar:radar(0),now:Date.UTC(2026,0,10)});
 const wet=routeClosureModel(feature,[],{closures,closureRadar:radar(40),now:Date.UTC(2026,7,15)});
 assert.equal(dry.status,'estimated');assert.equal(dry.points.length,1);
 assert.ok(wet.hour>dry.hour,`${wet.hour} > ${dry.hour}`);
 assert.equal(routeClosureModel({...feature,properties:{id:'x',legs:[{road:'Other Rd'}]}},[],{closures,closureRadar:radar(0)}).status,'unavailable');
});
test('missing input is unavailable, never a zero-percent claim',()=>{
 const html=closureEstimateHtml({id:'trico',points:[]},{},now);
 assert.match(html,/next hour \(1-hour predictor\): unavailable/);assert.doesNotMatch(html,/: 0%/);
});

test('1-hour predictor tile: percent chance, Loading or the real reason, never 0% without inputs, never called a score', async () => {
  const { closurePercentTile } = await import('../public/closure-predictor.js');
  const now = Date.parse('2026-12-21T20:00:00Z');
  const route = { id: 'avra', points: [], closureModel: { status: 'estimated', hour: 0.004, points: [] } };
  const text = (d) => closurePercentTile(route, d, now).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  assert.match(text({}), /Chance of closure, next hour Loading Reading NOAA radar/);
  assert.match(text({ closureRadar: { status: 'unavailable' } }), /Unavailable NOAA radar files did not load/);
  assert.match(text({ closureRadar: { status: 'ok', time: now - 31 * 60000 } }), /Unavailable NOAA radar over 30 min old/);
  assert.match(text({ closureRadar: { status: 'ok', time: now - 5 * 60000 } }), /Chance of closure, next hour under 1% ML percent chance/);
  const bare = { id: 'pr-ina', points: [], closureModel: { status: 'unavailable' } };
  const t = closurePercentTile(bare, { closureRadar: { status: 'ok', time: now - 60000 } }, now);
  assert.match(t, /Unavailable/); assert.match(t, /No point on this route to predict/); assert.doesNotMatch(t, /0%/);
  const crossing = { ...bare, crossingClosure: { status: 'estimated', low: 0.002, high: 0.03 } };
  assert.match(closurePercentTile(crossing, { closureRadar: { status: 'ok', time: now - 60000 } }, now), /under 1% to 3%.*Highest crossing chance/);
  for (const d of [{}, { closureRadar: { status: 'ok', time: now - 60000 } }]) {
    const tile = closurePercentTile(route, d, now);
    assert.match(tile, /data-angle="one-hour-predictor"/); assert.doesNotMatch(tile, /score/i);
  }
});
