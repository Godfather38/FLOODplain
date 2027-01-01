// 1-hour predictor (percent chance), upstream half: blend, freshness and fallback. Not the 1-5 scorecard.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {STORM,predictStorm,blendUpstream,validUpstream,UPSTREAM_MS} from '../public/storm-model.js';
import {SITES} from '../public/storm-sites.js';
import {stormInputs} from '../public/storm-live.js';
const fixture=JSON.parse(fs.readFileSync(new URL('./fixtures/upstream-parity.json',import.meta.url)));
const H=3600000;
test('the blend gives the percents that were scored on the 2025-26 storms',()=>{
  for(const [p,trees,want] of fixture.rows)assert.ok(Math.abs(blendUpstream(p,trees)/want-1)<2e-3,`${blendUpstream(p,trees)} vs ${want}`);
});
function radarAt(now,upstream){
  const flat=v=>({lat0:54.995,lon0:230.005,di:.01,dj:.01,r0:2200,c0:1840,rows:160,cols:120,time:now,values:new Float32Array(19200).fill(v)});
  const zero=Array(SITES.length).fill(0);
  return {status:'ok',time:now,rain:[flat(3),flat(1),flat(0)],crest:[flat(1),flat(.5)],ffg:[flat(.2)],changes:[],
    history:{day:Math.floor((now-7*H)/(24*H))*24*H+7*H,wet:zero,frames:[{at:now-2*H,r:zero,c:zero}],upstream}};
}
test('fresh upstream numbers change the percent, old or missing ones leave the earlier predictor as it was',()=>{
  const now=Date.UTC(2027,7,2,1),n=SITES.length,x={rain_1h_near:3,rain_3h_near:4,flash_crest_near:1,flash_crest_rise:.5,flash_ffg_near:.2,gauge_flow:0,gauge_rise:0,caution_now:0,monsoon:1};
  const up=time=>({schema:'upstream-v1-675',time,open:Array(n).fill(-4),caution:Array(n).fill(-3)});
  const chance=u=>predictStorm(STORM,stormInputs({lat:SITES[0][1],lon:SITES[0][2]},0,radarAt(now,u),x,now));
  const alone=chance(undefined);
  const fresh=chance(up(now-10*60000));
  assert.ok(Math.abs(fresh.closureNext60-blendUpstream(alone.closureNext60,-4))<1e-12);
  assert.equal(fresh.stormWeight,alone.stormWeight);assert.equal(fresh.rainNext60Mm,alone.rainNext60Mm);
  assert.deepEqual(chance(up(now-UPSTREAM_MS-1)),alone);
  assert.deepEqual(chance(up(now+60000)),alone);
});
test('a malformed upstream file is refused',()=>{
  const a=Array(675).fill(-9);
  assert.equal(validUpstream({schema:'upstream-v1-675',time:1,open:a,caution:a},675),true);
  assert.equal(validUpstream({schema:'upstream-v1-675',time:1,open:a.slice(1),caution:a},675),false);
  assert.equal(validUpstream({schema:'upstream-v1-675',time:1,open:[null,...a.slice(1)],caution:a},675),false);
  assert.equal(validUpstream(null,675),false);
});
