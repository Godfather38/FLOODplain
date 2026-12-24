import test from 'node:test';
import assert from 'node:assert/strict';
import {points,matches,evaluate,rate} from '../public/metro-model.js';
import {latestWithLags} from '../public/mrms.js';
test('Metro covers the six wards and searchable county points',()=>{
  assert.equal(points.length,493);
  assert.equal(new Set(points.map(p=>p.id)).size,493);
  for(let w=1;w<=6;w++)assert.ok(points.some(p=>matches(p,'Ward '+w,'')));
  assert.ok(points.some(p=>matches(p,'Marana','sandario road')));
  assert.ok(points.some(p=>matches(p,'Ward 3','Bronx')));
});
test('Metro scorecard uses weather once and respects county closures even without radar',()=>{
  const p=points[0],now=Date.now(),wet={mm:11,hour:16,three:20,weight:.99};
  assert.equal(rate(p,null,wet,now).score,3);
  assert.equal(rate(p,{...p,status:'Proceed with Caution'},wet,now).score,4);
  assert.equal(evaluate(p,null,{},{...p,status:'Closed'},now).score,5);
  assert.equal(evaluate(p,{status:'ok',time:now-1800001},{},null,now).score,null);
  assert.equal(rate(p,null,{mm:0,hour:0,three:0,weight:0},now).score,1);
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
