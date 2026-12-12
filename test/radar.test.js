import test from 'node:test';
import assert from 'node:assert/strict';
import { rainAhead, depthAhead, projectedScore } from '../public/radar.js';
import { roadForecastPoint } from '../public/road-forecast.js';

const now = Date.parse('2021-08-17T07:10:00Z');
const hour = 3600000;
const scan = new Date(now).toISOString();
const id = 'brawley-dip';
const rain = value => ({ version: 2, scan, status: 'tracked', points: {[id]: Array(15).fill(value)} });
const model = over => ({status:'current', issuedAt:scan, hours:[{time:now+hour, over}]});
const point = {id, level:'ok', checks:[]};
const route = {id:'avra', points:[point], sfincs:model(0)};
const score = (r, radar) => projectedScore(r, now, radar).score;

test('one-hour accumulation excludes elapsed bins and prorates partial bins', () => {
  const r = rain(0);
  r.points[id][0] = 1;
  r.points[id][12] = .2;
  assert.equal(rainAhead(r,id,now), 1);
  assert.equal(rainAhead(r,id,now+150000), .6);
  assert.equal(rainAhead(r,id,now+900000), .2);
});
test('reject stale, future, incomplete, malformed and untracked scans', () => {
  for (const t of [now-1, now+900001]) assert.equal(rainAhead(rain(.1),id,t),null);
  for (const r of [null, rain(null), rain(-1), {...rain(1),version:1}, {...rain(1),status:'no-track'},
    {...rain(1),points:{[id]:[1]}}]) assert.equal(rainAhead(r,id,now), null);
});
test('depth brackets one hour and rejects missing or stale frames', () => {
  const sf = {...model(0),hours:[{time:now+hour/2,over:0},{time:now+1.5*hour,over:.2}]};
  assert.equal(depthAhead(sf,now),.1);
  assert.equal(depthAhead(sf,now+2*hour),null);
  assert.equal(depthAhead({...sf,issuedAt:new Date(now-4*hour).toISOString()},now),null);
  sf.hours[0].over = null;
  assert.equal(depthAhead(sf,now),null);
});
test('target-hour road depth replaces the run peak without changing the original', () => {
  const peak = roadForecastPoint('avra',{maxOver:.5,level:'danger'});
  const r = {...route,points:[point,peak]};
  assert.equal(score(r),1);
  assert.equal(score({...r,sfincs:model(.1)}),3);
  assert.equal(score({...r,sfincs:model(.3)}),5);
  assert.equal(r.points[1].level,'danger');
});
test('local rain uses the same risk scale and does not duplicate a live rain check', () => {
  assert.deepEqual([0,.02,.04,.08].map(v => score(route,rain(v))),[1,2,3,5]);
  const p = {...point,level:'caution',checks:[{src:'rain-local',level:'caution'}]};
  assert.equal(score({...route,points:[p]},rain(.04)),3);
  assert.equal(score({...route,points:[{...p,checks:[{src:'nws',level:'caution'}]}]},rain(.04)),4);
});
test('rain cannot declare a bridge flooded or raise shallow drainage to danger', () => {
  for (const [name,expected] of [['sc-avra',1],['silverbell-drainage',3]]) {
    const data = rain(.1);
    data.points[name] = data.points[id];
    assert.equal(score({...route,points:[{...point,id:name}]},data),expected);
  }
});
test('missing forecasts are unknown and confirmed closures persist', () => {
  const r = {...route,sfincs:null};
  assert.equal(score(r),null);
  assert.equal(score(r,rain(0)),null);
  assert.equal(score(r,rain(.1)),5);
  for (const src of ['county','road-event'])
    assert.equal(score({...r,points:[{...point,checks:[{src,level:'danger'}]}]}),5);
});
