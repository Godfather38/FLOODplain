// ===================== 1-HOUR PREDICTOR (percent chance of closure) =====================
// Everything in this file is the 1-hour predictor. It outputs ONE thing: the percent chance that
// the county reports a barricade point Closed within the next 60 minutes. It is a probability,
// shown as a percent. It is NOT a score, NOT a rating and NOT part of the scorecard (the 1-5 live
// risk rating in logic.js). The two never feed each other. Rule for every agent: docs/SCORING.md.
// ==========================================================================================
import { CLOSURE_STATUS_MODEL as model } from './closure-status-model.js?v=dev';
import { CLOSURE_TREE_MODEL as trees } from './closure-tree-model.js?v=dev';
import { routeClosures, barricadesOnRoute } from './logic.js?v=dev';
import { CROP } from './storm-history.js?v=dev';
import { readChanges, weather, stormProbability } from './storm-live.js?v=dev';
import { latestWithLags, sample } from './mrms.js?v=dev';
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

// 1-hour predictor. The archived trees supply the sensor metadata and a regression
// test reference. All published percentages use the frozen storm model.
const RADAR_STALE_MS = 30 * 60000;

// Radar rain now, 1 h and 2 h earlier; FLASH crest now and 1 h earlier; FLASH rain/FFG now.
export async function loadClosureRadar(now = Date.now(), fetcher = fetch) {
  const crop = CROP, p = trees.products;
  const [rain, crest, ffg, history, changes] = await Promise.all([
    latestWithLags(p.rqpe1h, now, [HOUR, 2 * HOUR], crop, fetcher),
    latestWithLags(p.crest_usf, now, [HOUR], crop, fetcher),
    latestWithLags(p.qpe_ffg1h, now, [], crop, fetcher),
    weather(now,fetcher).catch(()=>null), readChanges(fetcher).catch(()=>null),
  ]);
  const fresh = (x) => x?.grids?.[0] && now - x.time <= RADAR_STALE_MS;
  if (![rain, crest, ffg].every(fresh)) return { status: 'unavailable', reason: 'Radar and FLASH files are missing or out of date.' };
  if(!history||!changes)return {status:'unavailable',reason:history?'County history missing':'Weather history missing'};
  return { status: 'ok', history, changes, time: Math.min(rain.time, crest.time, ffg.time), rain: rain.grids, crest: crest.grids, ffg: ffg.grids };
}

export const closureStatusClass = (s) => {
  const v = (s ?? '').trim().toLowerCase();
  return /^(closed|road closed)/.test(v) ? 2 : /^(proceed|road open with)/.test(v) ? 1 : 0;
};
const inBox = (c, [w, s, e, n]) => c.lon >= w && c.lon <= e && c.lat >= s && c.lat <= n;
const near3 = (grid, c) => (grid ? sample(grid, c.lat, c.lon).max3 : NaN);

// The model's inputs for one county point, in trees.features order. NaN means missing, as in
// training: the trees send it down the branch they learned for missing values.
export function closurePointFeatures(c, { radar, closures = [], closureFlows = {}, now }) {
  const [r0, r1, r2] = radar.rain, [c0, c1] = radar.crest;
  const rain1 = near3(r0, c);
  const crestNow = near3(c0, c);
  const pair = Object.entries(trees.gauges)
    .map(([site, [lat, lon]]) => [site, Math.hypot((c.lat - lat) * 111, (c.lon - lon) * 94)])
    .sort((a, b) => a[1] - b[1]).slice(0, 2).map(([site]) => closureFlows?.[site]).filter((f) => f && Number.isFinite(f.cfs) && Number.isFinite(f.rate));
  const own = closureStatusClass(c.status);
  let boxClosed = 0, boxCaution = 0;
  for (const o of closures) if (o !== c && o.statusKnown !== false && inBox(o, trees.box)) { const k = closureStatusClass(o.status); boxClosed += k === 2; boxCaution += k === 1; }
  const month = new Date(now - 7 * HOUR).getUTCMonth() + 1; // Arizona time, no daylight saving
  const x = {
    rain_1h_near: rain1, rain_3h_near: rain1 + near3(r1, c) + near3(r2, c),
    flash_crest_near: crestNow, flash_crest_rise: crestNow - near3(c1, c), flash_ffg_near: near3(radar.ffg[0], c),
    gauge_flow: pair.length ? Math.log1p(Math.max(...pair.map((f) => f.cfs))) : NaN,
    gauge_rise: pair.length ? Math.log1p(Math.max(0, ...pair.map((f) => f.rate))) : NaN,
    caution_now: c.modelCaution ?? (own === 1 ? 1 : 0), box_closed_now: boxClosed, box_caution_now: boxCaution,
    monsoon: month >= 6 && month <= 10 ? 1 : 0,
  };
  return trees.features.map((f) => x[f]);
}

// 1-hour predictor. Retain the previous tree walk for its frozen parity test only.
export function closureTreeProbability(x) {
  let z = trees.baseline;
  for (const tree of trees.trees) {
    let i = 0;
    while (tree[i].length === 5) {
      const [f, cut, nanLeft, left, right] = tree[i], v = x[f];
      i = Number.isNaN(v) ? (nanLeft ? left : right) : v <= cut ? left : right;
    }
    z += tree[i][0];
  }
  return 1 / (1 + Math.exp(-z));
}

function probability(c,config) {
  const values=closurePointFeatures(c,config);
  const x=Object.fromEntries(trees.features.map((name,i)=>[name,values[i]]));
  return stormProbability(c,config.radar,x,config.now);
}

// 1-HOUR PREDICTOR (percent chance), route level. The county points this route uses: on its road
// line (any status), or within the radius a crossing reads. Each gets its own percent chance; the
// route's percent chance is the chance that at least one closes (combineRoutePoints below).
// Neighbouring points close in the same storm, so treating them as separate counted one storm
// several times: it expected 16 closure hours on these routes in 2025-2026 and 5 were reported.
// The highest point counts in full and the others add 0.4 of what separate points would. That
// share was picked on 2021-2024 only: tools/closure/route_chance.py, docs/CLOSURE-PREDICTOR.md.
export const OTHER_POINTS_SHARE = 0.4;
export function combineRoutePoints(chances) {
  const top = Math.max(...chances);
  const others = chances.filter((_, i) => i !== chances.indexOf(top)).reduce((keep, p) => keep * (1 - p), 1);
  return 1 - (1 - top) * others ** OTHER_POINTS_SHARE;
}
export function routeClosureModel(feature, fps, data, { radiusM = 0, now = data?.now ?? Date.now() } = {}) {
  if (data?.closureRadar?.status !== 'ok' || !Number.isFinite(now) || now-data.closureRadar.time>RADAR_STALE_MS) return { status: 'unavailable', hour: null, points: [] };
  const closures = (data.closures ?? []).filter((c) => c.statusKnown !== false && Number.isFinite(c.lat) && Number.isFinite(c.lon));
  const id = feature?.properties?.id;
  const m = (a, b) => Math.hypot((a.lon - b.lon) * 94000, (a.lat - b.lat) * 110574);
  const own = new Set(barricadesOnRoute(feature, closures, { anyStatus: true }));
  for (const fp of fps ?? []) if (fp.routes?.includes(id)) for (const c of closures) if (m(fp, c) <= radiusM) own.add(c);
  const points = [...own].filter((c) => inBox(c, trees.box) && closureStatusClass(c.status) !== 2)
    .map((c) => ({ location: c.location, p: probability(c, { ...data, radar: data.closureRadar, closures, now }) }));
  if (!points.length || points.some(q=>!Number.isFinite(q.p))) return { status: 'unavailable', hour: null, points: [] };
  return { status: 'estimated', hour: combineRoutePoints(points.map((q) => q.p)), points: points.sort((a, b) => b.p - a.p) };
}

// 1-HOUR PREDICTOR (percent chance), crossing level: the percent chance of closure at a mapped
// crossing even when no county barricade is listed there. Both values of an unknown caution flag
// are run instead of assuming Open, so it can be a range (low to high percent chance).
// These are point-model outputs, not a locally validated road-closure probability.
export function crossingClosureModel(fp, data, { radiusM = 0, officialClosed = false } = {}) {
  if (officialClosed) return { status: 'closed' };
  const { closureRadar: radar, now } = data;
  if (radar?.status !== 'ok' || !Number.isFinite(now) || !inBox(fp, trees.box)
    || radar.time > now || now - radar.time > RADAR_STALE_MS
    || !Array.isArray(data.closures)) return { status: 'unavailable' };
  const closures = data.closures.filter(c => c.statusKnown !== false && Number.isFinite(c.lat) && Number.isFinite(c.lon));
  const known = closures.filter(c => Math.hypot((fp.lon - c.lon) * 94000, (fp.lat - c.lat) * 110574) <= radiusM);
  const reported = known.length ? [known.some(c => closureStatusClass(c.status) === 1) ? 1 : 0] : [0, 1];
  const config = { ...data, radar, closures, now };
  const chances = reported.map(modelCaution => probability({ ...fp, modelCaution },config));
  if (!chances.every(Number.isFinite)) return { status: 'unavailable' };
  return { status: 'estimated', location: fp.short ?? fp.name, id: fp.id,
    low: Math.min(...chances), high: Math.max(...chances), unlisted: !known.length };
}

// 1-HOUR PREDICTOR (percent chance) markup for one crossing. data-angle="one-hour-predictor".
export function crossingClosureHtml(chance, routeFallback = false) {
  const tag = (body) => '<p class="closure-estimate-line" data-angle="one-hour-predictor">' + body + '</p>';
  if (!chance || chance.status === 'unavailable') return tag('Crossing chance of closure (1 hour): unavailable');
  if (chance.status === 'closed') return tag('Official closure reported at this crossing.');
  const a = percent(chance.low), b = percent(chance.high);
  return '<div class="closure-estimate" data-angle="one-hour-predictor"><p class="closure-estimate-line">'
    + (routeFallback ? 'Highest crossing chance (' + esc(chance.location) + ', 1 hour): ' : 'Crossing chance of closure (1 hour): ')
    + (a === b ? a : a + ' to ' + b) + '</p>'
    + '<details class="closure-estimate-info"><summary>About this estimate</summary><p>'
    + 'Experimental percent chance of closure in the next hour, from radar and river readings at the mapped crossing. It is not the 1–5 scorecard rating. '
    + (chance.unlisted ? 'No matched county report; the model is run with both values of the caution input, so this is a range. ' : '')
    + 'Not validated as a closure probability here and not a road-clearance report.</p></details></div>';
}

export function routeClosureEstimate(route, data, now = Date.now()) {
  if (route?.points && routeClosures(route).length) return {status:'closed',hour:null,today:null};
  const m = route?.closureModel;
  return m?.status === 'estimated' ? {status:'estimated',hour:m.hour,today:null,points:m.points} : {status:'unavailable',hour:null,today:null};
}

const percent = (p) => (p < 0.01 ? 'under 1%' : (p * 100).toFixed(0) + '%');
// 1-HOUR PREDICTOR (percent chance) tile on every route card, labeled "Closure in 1 hour".
// data-angle="one-hour-predictor". Its look is the original tile's: keep it, and never put "ML"
// in its visible text. It shows the storm model's percent chance of closure in the next 60 minutes (fed by accumulated radar rain and FLASH, terrain, the two
// nearest USGS gauges and the county list). It sits next to the scorecard badge ("Live risk", 1–5)
// but is a different thing: a percent chance, never a score. Neither feeds the other, and the
// SFINCS road forecast feeds neither this tile nor its inputs. docs/SCORING.md.
//
// What it shows, in order:
//   Closed     an official county closure is on the route; no percent chance is shown over it.
//   NN%        the route's percent chance from the county barricade points it uses.
//   NN%        the highest mapped-crossing percent chance, labeled so, when no county point applies.
//   Loading    the page hasn't read NOAA's radar and FLASH files yet (first seconds, each refresh).
//   Unavailable, with the reason: the NOAA files didn't load, they are over 30 minutes old, or
//              there's no point on the route to predict. Missing inputs never read as 0%.
export function closurePercentTile(route, data, now = Date.now()) {
  const radar = data?.closureRadar;
  const estimate = routeClosureEstimate(route, data, now);
  const until = (radar?.time ?? NaN) + RADAR_STALE_MS;
  const fresh = radar?.status === 'ok' && Number.isFinite(until) && now <= until && now >= radar.time;
  const crossing = route?.crossingClosure;
  let value = 'Unavailable', note = 'Nothing to predict';
  if (estimate.status === 'closed') {
    value = 'Closed'; note = 'Official report';
  } else if (!radar) {
    value = 'Loading'; note = 'Reading radar';
  } else if (radar.status !== 'ok') {
    note = radar.reason?.includes('history') ? radar.reason : 'Radar not loaded';
  } else if (!fresh) {
    note = 'Radar too old';
  } else if (estimate.status === 'estimated') {
    value = percent(estimate.hour); note = 'Percent chance';
  } else if (crossing?.status === 'estimated') {
    const low = percent(crossing.low), high = percent(crossing.high);
    value = low === high ? low : low + ' to ' + high;
    note = 'Highest crossing';
  }
  // A shown percent chance expires with its radar: updateCheckAge() redraws the tile after `until`.
  const expiry = fresh && !['Unavailable', 'Closed', 'Loading'].includes(value) ? ' data-live-closure-until="' + until + '" data-closure-route="' + esc(route.id) + '"' : '';
  return '<span data-angle="one-hour-predictor"' + expiry + ' aria-label="Chance of closure in the next hour, ' + esc(value + ', ' + note)
    + '">Closure in 1 hour<strong>' + esc(value) + '</strong><small>' + esc(note) + '</small></span>';
}

// 1-HOUR PREDICTOR (percent chance) line and explainer on the route screen.
// data-angle="one-hour-predictor".
export function closureEstimateHtml(route, data, now = Date.now()) {
  const estimate = routeClosureEstimate(route,data,now);
  if (estimate.status === 'unavailable' && route?.crossingClosure?.status === 'estimated') {
    return crossingClosureHtml(route.crossingClosure, true);
  }
  const value = estimate.hour == null ? 'unavailable' : percent(estimate.hour);
  const line = estimate.status === 'closed'
    ? 'Official closure reported. No 1-hour percent chance shown.'
    : 'Chance of closure in 1 hour: '+value;
  const top = estimate.points?.[0];
  return '<div class="closure-estimate" data-angle="one-hour-predictor" data-closure-estimate="'+estimate.status+'">'
    + '<p class="closure-estimate-line">'+line+'</p>'
    + '<details class="closure-estimate-info"><summary>About this estimate</summary><p>'
    + 'Experimental percent chance that the county reports a barricade on this route Closed within the next hour. It is not the 1–5 scorecard rating. '
    + 'It uses radar rain, streamflow, terrain, the previous 72 hours of rain and county reporting history. '
    + 'In a historical replay it flagged 3 of 5 closure hours on these routes and expected about twice as many as were reported. A low percentage does not establish that a crossing is passable. '
    + 'Official closure reports remain separate.'
    + (top ? ' Highest point: '+esc(top.location)+', '+percent(top.p)+'.' : '')
    + (estimate.status === 'unavailable' ? ' Current radar files and a county barricade point on the route are needed; missing data is not 0%.' : '')
    + '</p></details></div>';
}
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
