import { CLOSURE_STATUS_MODEL as model } from './closure-status-model.js?v=dev';
import { routeClosures } from './logic.js?v=dev';
const HOUR = 3600000;
// Same route-level gauge context used in the saved pilot. These are regional
// observations, not measurements of water over each road or an event census.
export const CLOSURE_ROUTE_GAUGES = Object.freeze({
  avra: ['09487000', '09486500'], trico: ['09486520', '09486500'],
  'silverbell-north': ['09486520', '09486500'], 'silverbell-south': ['09486500', '09486520'],
  'pr-ina': ['09486500', '09486350'], 'pr-twinpeaks': ['09486500', '09486520'],
  'pr-avra': ['09487000', '09486500'], 'pr-gates': ['09482500', '09486055'],
});

// Match training exactly: last valid flow, then last flow at least one hour
// earlier, both with the same two-hour tolerance. Do not use the app's separate
// regression-based trend, and never replace absent rise with zero.
export function closureGaugeInputs(sites, series, issueTime) {
  if (!Number.isFinite(issueTime)) return {};
  return Object.fromEntries(sites.map((site, i) => {
    const q = (series[i]?.['00060'] ?? []).filter(p => Number.isFinite(p.t) && p.t <= issueTime && Number.isFinite(p.v) && p.v >= 0).sort((a,b) => a.t-b.t);
    const latest = q.at(-1);
    const previous = latest && q.findLast(p => p.t <= latest.t-HOUR && latest.t-p.t <= 2*HOUR);
    return [site, latest && previous && issueTime-latest.t <= 2*HOUR ? {
      cfs: latest.v, rate: (latest.v-previous.v)/((latest.t-previous.t)/HOUR),
      time: latest.t, previousTime: previous.t, collectedAt: issueTime,
    } : null];
  }));
}

export function closureProbability(inputs, now) {
  const flows = (inputs ?? []).filter(f => f && [f.cfs,f.rate,f.time,f.previousTime,f.collectedAt,now].every(Number.isFinite) && f.cfs >= 0 && f.time <= now && f.collectedAt <= now && now-f.time <= 2*HOUR && f.previousTime <= f.time-HOUR && f.time-f.previousTime <= 2*HOUR);
  if (!flows.length) return null;
  const x = [Math.log1p(Math.max(...flows.map(f=>f.cfs))), Math.log1p(Math.max(0,...flows.map(f=>f.rate)))];
  const logit = model.intercept + x.reduce((sum,v,i)=>sum+(v-model.mean[i])/model.scale[i]*model.coef[i],0);
  return 1/(1+Math.exp(-Math.max(-30,Math.min(30,logit))));
}

export function routeClosureEstimate(route, data, now = Date.now()) {
  if (route?.points && routeClosures(route).length) return {status:'closed',hour:null,today:null};
  const sites = CLOSURE_ROUTE_GAUGES[route?.id];
  const hour = sites ? closureProbability(sites.map(id=>data?.closureFlows?.[id]),now) : null;
  return {status:hour == null ? 'unavailable' : 'estimated',hour,today:null};
}

export function closureEstimateHtml(route, data, now = Date.now()) {
  const estimate = routeClosureEstimate(route,data,now);
  const value = estimate.hour == null ? 'unavailable' : (estimate.hour*100).toFixed(0)+'%';
  const line = estimate.status === 'closed'
    ? 'Official closure reported. Closure model: 1 hour unavailable, today unavailable.'
    : 'Chances of closure (model): 1 hour: '+value+', today: unavailable';
  return '<div class="closure-estimate" data-closure-estimate="'+estimate.status+'">'
    + '<p class="closure-estimate-line">'+line+'</p>'
    + '<details class="closure-estimate-info"><summary>About this estimate</summary><p>'
    + 'Experimental estimate of reported road status one hour ahead, using this route’s river gauges. '
    + 'It is not a calibrated chance of any closure along the whole route. Official closure reports remain separate. '
    + 'Today is unavailable because the model was trained only for one hour.'
    + (estimate.status === 'unavailable' ? ' Fresh flow and an earlier reading are needed; missing data is not 0%.' : '')
    + '</p></details></div>';
}
