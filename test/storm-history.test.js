import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {H,append,storeAt,valid,midnight,fillHistory} from '../public/storm-history.js';
import {weather,county,readChanges} from '../public/storm-live.js';
import {STORM,predictStorm} from '../public/storm-model.js';
import {SITES} from '../public/storm-sites.js';
import {crossingClosureModel} from '../public/closure-predictor.js';
import {FAILURE_POINTS} from '../public/config.js';
const seed=JSON.parse(fs.readFileSync(new URL('../public/storm-seed.json',import.meta.url)));
const end=seed.frames.at(-1).at;
const vec=x=>Array(SITES.length).fill(x);
test('1-hour predictor resumes without replaying the last hour or accepting a gap',async()=>{
  assert.ok(valid(seed,end));
  assert.ok(!valid(seed,end-1));
  assert.ok(!valid({...seed,frames:[null,...seed.frames]},end));
  const fetched=()=>{throw Error('unexpected request');};
  assert.deepEqual(await fillHistory(seed,end,end,fetched),seed);
  assert.throws(()=>append(seed.frames,end+2*H,vec(1),vec(1)),/Nonconsecutive/);
  const copy=JSON.stringify(seed);
  await assert.rejects(fillHistory(seed,end+H,end+H,async()=>new Response(null,{status:503})));
  assert.equal(JSON.stringify(seed),copy);
  const f=append(seed.frames,end+H,vec(10),vec(3));
  const g=append(f,end+2*H,vec(1),vec(.5));
  const replay=storeAt(seed,'r',1,end+2*H,1,10);
  assert.equal(replay,g.at(-1).r[1]);
  assert.equal(storeAt(seed,'c',3,end+2*H,.5,3),g.at(-1).c[3]);
  assert.throws(()=>storeAt(seed,'r',1,end+3*H,1,10));
  assert.ok(Math.abs(storeAt({frames:f},'r',1,end+2.5*H,1,10)-
    (1+.84*(10+.84*(seed.frames.at(-1).r[1]+f.at(-1).r[1])/2)))<1e-9);
});
test('1-hour predictor loads shared history once, reuses local data, rejects stale cold starts',async()=>{
  const store=new Map(),old=Object.getOwnPropertyDescriptor(globalThis,'localStorage');
  Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)}});
  try{
    const count={calls:0};
    const read=async(url)=>{if(String(url).includes('closure-upstream'))return new Response('',{status:404});count.calls++;return Response.json(seed);};
    await weather(end,read);
    await weather(end,read);
    assert.equal(count.calls,1);
    await assert.rejects(weather(end+16*H,read),/behind/);
  }finally{if(old)Object.defineProperty(globalThis,'localStorage',old);else delete globalThis.localStorage;}
});
test('1-hour predictor respects county entry time and ignores future entries',async()=>{
  const row={parentglobalid:SITES[0][0],_event:'Flooding',_status:'Closed',_date_time:end-H,CreationDate:end+1};
  const log=await readChanges(async()=>Response.json({features:[{attributes:row}]}));
  assert.equal(log.length,1);
  assert.deepEqual(county(end,log)[0],county(end,[])[0]);
  assert.equal(county(end+1,log)[0].recent,1);
  assert.equal(county(end+1,log)[0].closed,county(end+1,[])[0].closed);
  assert.equal(county(end+9*24*H,log)[0].closed,county(end+9*24*H,[])[0].closed+1);
});
test('1-hour predictor covers the mapped crossings and respects official closures',()=>{
  const grid={time:end,lat0:54.995,lon0:230.005,di:.01,dj:.01,r0:2200,c0:1800,rows:200,cols:200,values:new Float32Array(40000).fill(1)};
  const data={now:end,closures:[],closureRadar:{time:end,status:'ok',rain:[grid,grid,grid],crest:[grid,grid],ffg:[grid],changes:[],history:seed}};
  for(const fp of FAILURE_POINTS){
    const m=crossingClosureModel(fp,data);
    assert.ok(m.low>0&&m.low<=m.high&&m.high<=1,fp.id);
    assert.equal(crossingClosureModel(fp,data,{officialClosed:true}).status,'closed');
    assert.equal(crossingClosureModel(fp,{...data,now:end+H}).status,'unavailable');
  }
});
test('1-hour predictor reproduces the frozen Python model for September storm samples',()=>{
  const cases=JSON.parse(fs.readFileSync(new URL('./fixtures/storm-parity.json',import.meta.url)));
  for(const c of cases)assert.ok(Math.abs(predictStorm(STORM,c.row).closureNext60-c.expected)<1e-7);
  assert.equal(STORM.weights.length,47);
  assert.equal(midnight(end),seed.day);
});
