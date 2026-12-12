import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {closureGaugeInputs,closureProbability,routeClosureEstimate,closureEstimateHtml} from '../public/closure-predictor.js';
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
 const data={closureFlows:{'09486520':inputs.a,'09486500':inputs.b}};
 const r={id:'trico',points:[{checks:[{src:'county',level:'danger'}]}]};
 assert.equal(routeClosureEstimate(r,data,now).status,'closed');
 assert.doesNotMatch(closureEstimateHtml(r,data,now),/\d+%/);
 r.points[0].checks[0].src='sfincs';
 assert.equal(routeClosureEstimate(r,data,now).status,'estimated');
 assert.equal(routeClosureEstimate(r,data,now).today,null);
 assert.match(closureEstimateHtml(r,data,now),/today: unavailable/);
});
test('missing input is unavailable, never a zero-percent claim',()=>{
 const html=closureEstimateHtml({id:'trico',points:[]},{},now);
 assert.match(html,/1 hour: unavailable/);assert.doesNotMatch(html,/1 hour: 0%/);
});
