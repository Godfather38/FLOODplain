import test from 'node:test';
import assert from 'node:assert/strict';
import {rain,peak} from './forecast_inputs.mjs';
import {toUtm} from '../../public/preview/geo3d/src/utm.js';

const t=Date.parse('2026-07-04T20:00Z'), hour=3600000;
const at=h=>new Date(t+h*hour).toISOString();
const {e,n}=toUtm(-111,32);
const f=(a,b,r)=>({start:at(a),end:at(b),precipMmH:[[r,1],[0,0]]});
const grid={crs:'EPSG:32612',units:'mm/h',x:[e,e+1000],y:[n,n-1000]};
test('rain integrates only overlapping minutes and uses the right cell',()=>{
  const g={...grid,frames:[f(-1,0,300),f(0,.25,8),f(.25,1.5,4)]};
  assert.equal(rain(g,-111,32,t),5);
  assert.equal(rain(g,-112,32,t),null);
});
test('dry differs from missing, partial and overlapping forecasts',()=>{
  for(const frames of [[f(0,1,null)],[f(0,.5,4)],[f(0,.6,4),f(.5,1,4)]])
    assert.equal(rain({...grid,frames},-111,32,t),null);
  assert.equal(rain({...grid,frames:[f(0,1,0)]},-111,32,t),0);
});
test('route peak requires an available run and three complete samples',()=>{
  const d={issuedAt:at(-1),executionMode:'live_current_forcing',status:'complete',quantity:{units:'m'},
    times:[0,.5,1,1.5].map(at),routes:{avra:{frames:[0,.1,.02,.9].map(peakRoadDepthM=>
      ({peakRoadDepthM,coverage:'complete',validStations:1}))}}};
  assert.equal(peak(d,'avra',t).peakSampledM,.1);
  for(const issuedAt of [at(.01),at(-4)])
    assert.equal(peak({...d,issuedAt},'avra',t),null);
  d.routes.avra.frames[1].coverage='partial';
  assert.equal(peak(d,'avra',t),null);
});
