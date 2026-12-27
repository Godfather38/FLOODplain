// Metro scorecard only. No model is active until an independent road-hazard
// evaluation establishes the applicable crossings and thresholds for these weights.
import {profiles} from './metro-heights.js?v=dev';

export const reviewedFallback=null;

function aligned(radar,now){
  if(radar?.status!=='ok'||!Number.isFinite(now))return false;
  const scans=[radar.rain?.[0],radar.rain?.[1],radar.rain?.[2],radar.crest?.[0],radar.crest?.[1],radar.ffg?.[0]];
  const lags=[0,1,2,0,1,0];
  return scans.every((grid,i)=>{
    const at=grid?.time+lags[i]*3600000;
    return Number.isFinite(grid?.time)&&at<=now&&now-at<=1800000&&Math.abs(at-scans[0].time)<=600000;
  });
}

// Use only current and earlier weather features. The report model is a proxy,
// never a water-depth measurement. Keep its output internal to the scorecard.
export function missingRoadLevel(point,radar,x,now,model){
  if(!model||model.eligible_for_scorecard!==true)return null;
  // Metro currently has no simulation feed. Respect existing coverage, including
  // zero water. Loading and unrecognized states are not confirmed gaps.
  const sf=point.sfincs;
  if(sf!=null&&!['unavailable','stale'].includes(sf.status))return null;
  const profile=profiles[point.id];
  const {weights:w,calibration:cal,validation}=model;
  if(!profile||validation?.outcome!=='observed road hazard'||
      !Array.isArray(validation.pointIds)||!validation.pointIds.includes(point.id)||
      !['fresh county flood caution or closure','observed road hazard'].includes(model.target)||
      !Array.isArray(w)||w.length!==14||!w.every(Number.isFinite)||
      !Array.isArray(cal)||cal.length!==2||!cal.every(Number.isFinite)||cal[1]<=0||
      !aligned(radar,now))return null;
  const {watch,caution}=validation;
  if(!Number.isFinite(watch)||!Number.isFinite(caution)||!(0<watch&&watch<caution&&caution<1))return null;
  const {rain_1h_near:r,rain_3h_near:three,flash_crest_near:k,flash_crest_rise:rise,flash_ffg_near:ffg}=x;
  if(![r,three,k,rise,ffg,...profile.slice(1,4)].every(Number.isFinite)||
      r<0||three<r||k<0||ffg<0||rise>k)return null;
  const log=v=>Math.log1p(Math.max(0,v));
  const h=[1,log(r),log(three-r),log(10*k),log(10*rise),log(ffg)/3];
  const t=[1,...profile.slice(1,4).map(v=>Math.max(-3,Math.min(3,v)))];
  const sigmoid=z=>1/(1+Math.exp(-Math.max(-35,Math.min(35,z))));
  const node=(features,start)=>sigmoid(features.reduce((s,v,i)=>s+v*w[start+i],0));
  const gate=node(h,0);
  const raw=(1-gate)*node(t,6)+gate*node(t,10);
  const p=Math.max(1e-10,Math.min(1-1e-10,raw));
  const q=sigmoid(cal[0]+cal[1]*(Math.log(p)-Math.log1p(-p)));
  return q>=caution?'caution':q>=watch?'watch':null;
}
