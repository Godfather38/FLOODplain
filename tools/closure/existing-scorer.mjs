
 // Shared numerical closure features; forecasts are never allowed to clear an official or modeled warning.
export const HOUR=3600000;
export const sigmoid=x=>1/(1+Math.exp(-Math.max(-30,Math.min(30,x))));
export function gaugeFeatures(flows, includeStage=false) {
  const fresh=(flows??[]).filter(f=>f?.fresh&&Number.isFinite(f.cfs)&&f.cfs>=0);
  if(!fresh.length)return null;
  const validRise=fresh.filter(x=>Number.isFinite(x.rate));
  if(!validRise.length)return null;
  const values=[Math.log1p(Math.max(...fresh.map(x=>x.cfs))),Math.log1p(Math.max(0,...validRise.map(x=>x.rate)))];
  if(includeStage){
    const stage=fresh.filter(x=>Number.isFinite(x.stageRate));if(!stage.length)return null;
    values.push(Math.log1p(Math.max(0,...stage.map(x=>x.stageRate))));
  }
  return values;
}
export function learnedScore(model,features){
 if(!model||!features||features.length!==model.coef?.length)return null;
 const logit=model.intercept+features.reduce((s,v,i)=>s+((v-model.mean[i])/model.scale[i])*model.coef[i],0);
 return Number.isFinite(logit)?sigmoid(logit):null;
}

