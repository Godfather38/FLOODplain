// 1-hour predictor. Keep measured hourly rain and CREST stores for the county sites and crossings.
// A checkpoint is the end of an hour, never a forecast. Both fields must advance together.
import { SITES } from './storm-sites.js?v=dev';
import { sample, cropFor, fetchCrop } from './mrms.js?v=dev';
export const H = 3600000, DECAY = .84;
export const CROP = cropFor([-111.55,31.55,-110.45,32.55]);
export const RAIN='RadarOnly_QPE_01H_00.00', CREST='FLASH_CREST_MAXUNITSTREAMFLOW_00.00';
export const WET='MultiSensor_QPE_72H_Pass1_00.00';
const schema='storm-v1-675-metro-20261224';
const numeric = x=>Number.isFinite(x)&&x>=0;
const vector = v=>Array.isArray(v)&&v.length===SITES.length&&v.every(numeric);
export const top = t=>Math.floor(t/H)*H;
export const midnight = t=>Math.floor((t-7*H)/(24*H))*24*H+7*H;
export function valid(snapshot,now) {
  const frames=snapshot?.frames;
  return snapshot?.schema===schema && Array.isArray(frames)&&frames.length>=3&&frames.length<=6
    && frames.every((f,i)=>f&&Number.isSafeInteger(f.at)&&f.at%H===0&&f.at<=now&&
      (!i||f.at===frames[i-1].at+H)&&vector(f.r)&&vector(f.c))
    && Number.isSafeInteger(snapshot.day)&&midnight(snapshot.day)===snapshot.day&&snapshot.day<=now
    && Array.isArray(snapshot.wet)&&snapshot.wet.length===SITES.length&&snapshot.wet.some(numeric)
    && snapshot.wet.every(v=>v===null||numeric(v));
}
export function project(grid) {
  const values=SITES.map(([,lat,lon])=>sample(grid,lat,lon).max3);
  if(!values.some(numeric))throw Error('No local observations');
  return values.map(v=>numeric(v)?v:null);
}
export function append(frames,at,rain,crest) {
  const prior=frames.at(-1);
  if(at%H || (prior&&prior.at+H!==at))throw Error('Nonconsecutive weather history');
  if(![rain,crest].every(a=>a.length===SITES.length&&a.some(numeric)&&a.every(x=>numeric(x)||x===null)))
    throw Error('Invalid hourly samples');
  // Like the training code, missing individual pixels contribute no increment.
  const carry=(values,k)=>values.map((v,i)=>DECAY*(prior?.[k][i]??0)+(v??0));
  return [...frames.slice(-5),{at,r:carry(rain,'r'),c:carry(crest,'c')}];
}
export async function fillHistory(seed,end,now,fetcher=fetch,onProgress=()=>{}) {
  if(end>now||end%H)throw Error('Invalid weather cutoff');
  let frames=valid(seed,now)?seed.frames:[];
  const start=end-96*H;
  if(!frames.length||frames.at(-1).at<start)frames=[];
  const resuming=frames.length>0;
  const read=async (p,t)=>project(await fetchCrop(p,t,CROP,fetcher));
  const day=midnight(now);
  let wet=seed?.day===day&&frames.length?seed.wet:null;
  if(!wet) {
    try {wet=await read(WET,day);}
    catch(e) {
      // The midnight multi-sensor product can arrive after the live radar.
      if(now-day>2*H||!frames.length||seed.day!==day-24*H)throw e;
    }
  }
  const snapshot=()=>({schema,frames,wet:wet??seed.wet,day:wet?day:seed.day});
  // Download up to two missing hours concurrently. Commit each pair in time order.
  for(let at=frames.length?frames.at(-1).at+H:start;at<=end;at+=2*H) {
    const times=at+H<=end?[at,at+H]:[at];
    const batch=await Promise.all(times.map(t=>Promise.all([read(RAIN,t),read(CREST,t)])));
    for(const [i,[rain,crest]] of batch.entries()){
      frames=append(frames,times[i],rain,crest);
      if(resuming&&frames.length>=3&&times[i]<end)onProgress(snapshot());
    }
  }
  const out=snapshot();
  if(!valid(out,now))throw Error('Weather history incomplete');
  return out;
}
// At :00 this is exactly the fitted hourly recurrence. Between hours interpolate the
// two older stores, then add the two latest non-overlapping one-hour measurements.
export function storeAt(history,key,i,scan,v0,v1) {
  const t=scan-2*H, at=top(t), frac=(t-at)/H;
  const a=history.frames.find(f=>f.at===at)?.[key][i];
  const b=frac?history.frames.find(f=>f.at===at+H)?.[key][i]:a;
  if(!numeric(a)||!numeric(b))throw Error('History does not cover scan');
  return (v0??0)+DECAY*((v1??0)+DECAY*(a+(b-a)*frac));
}
