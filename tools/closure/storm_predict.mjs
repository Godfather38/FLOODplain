// Portable scorer for a prepared open-point row from storm_inputs.py.
// Deliberately not connected to live route cards, warnings or rating logic.
const required = [
  'hour','rain_1h_near','rain_prev_1h_near','rain_3h_near','rain_72h',
  'flash_crest_near','flash_crest_rise','flash_ffg_near','gauge_flow','gauge_rise',
  'rain_store','crest_store','area','area_prior','caution','fresh_caution',
  'recent_local','recent_county','closed_near','caution_near','prior_closed',
  'prior_caution','monsoon','height','relief','valley'
];
const nullable = new Set(required.slice(1,10).concat(['area','area_prior']));
const bin = (v,cuts) => cuts.filter(k=>v>k).length;
const log = x=> Math.log1p(Math.max(0,Number.isFinite(x)?x:0));
function calibrated(p,curve) {
  const x=curve.raw, y=curve.empirical;
  let j=x.findIndex(a=>a>=p);
  if(j===-1) j=x.length-1;
  let q=y[j];
  if(j>0 && p<x[j]) {
    const t=Math.log(p/x[j-1])/Math.log(x[j]/x[j-1]);
    q=Math.exp((1-t)*Math.log(y[j-1])+t*Math.log(y[j]));
  }
  return .999999*q+.000001*p;
}

export function predictStorm(model,row) {
  if(!model.calibration || model.weights.length!==47 || model.rainTableMm.length!==151)
    throw new Error('Expected the 47-coefficient storm model');
  for(const k of required) {
    if(!Number.isFinite(row[k]) && !(nullable.has(k) && row[k]===null))
      throw new Error('Missing or invalid field '+k);
  }
  if(row.hour%3600!==0 || ![0,1].includes(row.caution) || ![0,1].includes(row.monsoon))
    throw new Error('Expected an exact UTC hour in seconds and binary flags');
  const {rain_1h_near:r,rain_prev_1h_near:prev,rain_3h_near:r3,
         flash_crest_near:k,flash_crest_rise:d,area}=row;
  const bucket=[r,prev,area].includes(null)?150:
    25*bin(r,[.05,1,5,15,30])+5*bin(prev,[.05,1,5,15])+bin(area,[.05,.5,2,6]);
  const mm=model.rainTableMm[bucket];
  const hour=(row.hour/3600-7)%24;
  const h=[1,log(r),r3===null||r===null?0:log(r3-r),log(10*k),log(10*d),log(-10*d),
    log(row.flash_ffg_near)/3,(row.gauge_flow??0)/4,(row.gauge_rise??0)/4,
    log(row.rain_store)/2,log(10*row.crest_store)/2,log(row.rain_72h)/3,
    log(3*mm),log(area),log(row.area_prior),+[r,r3,k,d].includes(null),+(row.rain_72h===null)];
  const c=[1,row.caution,row.fresh_caution,log(3*row.recent_local),
    log(row.recent_county),log(row.closed_near),log(row.caution_near),log(row.prior_closed),
    log(row.prior_caution),row.monsoon,+(hour>=6&&hour<11),+(hour>=17&&hour<23),
    (row.height-800)/500,log(row.relief)/3,Math.asinh(row.valley/3)];
  const node=(arr,start)=>1/(1+Math.exp(-arr.reduce((sum,v,i)=>sum+model.weights[start+i]*v,0)));
  const g=node(h,0),low=node(c,17),high=node(c,32);
  const p=calibrated((1-g)*low+g*high,model.calibration);
  return {rainNext60Mm:mm,stormWeight:g,closureNext60:p};
}
