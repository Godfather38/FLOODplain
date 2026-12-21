import { CLOSURE_STATUS_MODEL as model } from './closure-status-model.js?v=dev';
import { CLOSURE_TREE_MODEL as trees } from './closure-tree-model.js?v=dev';
import { routeClosures, barricadesOnRoute } from './logic.js?v=dev';
import { cropFor, latestWithLags, sample } from './mrms.js?v=dev';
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

// The one-hour model the app shows: boosted trees trained on 2021-2026 county reports
// (tools/closure/train_app_model.py), scored for each county barricade point the route uses.
// Its inputs are radar rain and FLASH from NOAA MRMS, the two nearest river gauges, and what
// the county lists right now. docs/CLOSURE-PREDICTOR.md has its held-out scores.
const RADAR_STALE_MS = 30 * 60000;

// Radar rain now, 1 h and 2 h earlier; FLASH crest now and 1 h earlier; FLASH rain/FFG now.
export async function loadClosureRadar(now = Date.now(), fetcher = fetch) {
  const crop = cropFor(trees.box), p = trees.products;
  const [rain, crest, ffg] = await Promise.all([
    latestWithLags(p.rqpe1h, now, [HOUR, 2 * HOUR], crop, fetcher),
    latestWithLags(p.crest_usf, now, [HOUR], crop, fetcher),
    latestWithLags(p.qpe_ffg1h, now, [], crop, fetcher),
  ]);
  const fresh = (x) => x?.grids?.[0] && now - x.time <= RADAR_STALE_MS;
  if (![rain, crest, ffg].every(fresh)) return { status: 'unavailable', reason: 'Radar and FLASH files are missing or out of date.' };
  return { status: 'ok', time: Math.min(rain.time, crest.time, ffg.time), rain: rain.grids, crest: crest.grids, ffg: ffg.grids };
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

// The county points this route uses: on its road line (any status), or within the radius a
// crossing reads. Each is scored; the route figure is the chance that at least one closes,
// treating them as separate, which overstates it when they close together.
export function routeClosureModel(feature, fps, data, { radiusM = 0, now = data?.now ?? Date.now() } = {}) {
  if (data?.closureRadar?.status !== 'ok') return { status: 'unavailable', hour: null, points: [] };
  const closures = (data.closures ?? []).filter((c) => c.statusKnown !== false && Number.isFinite(c.lat) && Number.isFinite(c.lon));
  const id = feature?.properties?.id;
  const m = (a, b) => Math.hypot((a.lon - b.lon) * 94000, (a.lat - b.lat) * 110574);
  const own = new Set(barricadesOnRoute(feature, closures, { anyStatus: true }));
  for (const fp of fps ?? []) if (fp.routes?.includes(id)) for (const c of closures) if (m(fp, c) <= radiusM) own.add(c);
  const points = [...own].filter((c) => inBox(c, trees.box) && closureStatusClass(c.status) !== 2)
    .map((c) => ({ location: c.location, p: closureTreeProbability(closurePointFeatures(c, { ...data, radar: data.closureRadar, closures, now })) }))
    .filter((q) => Number.isFinite(q.p));
  if (!points.length) return { status: 'unavailable', hour: null, points: [] };
  return { status: 'estimated', hour: 1 - points.reduce((keep, q) => keep * (1 - q.p), 1), points: points.sort((a, b) => b.p - a.p) };
}

// Score the physical crossing even when no county barricade is listed there.
// Evaluate both values of an unknown caution flag instead of assuming Open.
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
  const scores = reported.map(modelCaution => {
    const features = closurePointFeatures({ ...fp, modelCaution }, config);
    return [features[0], features[2], features[4]].some(Number.isFinite) ? closureTreeProbability(features) : NaN;
  });
  if (!scores.every(Number.isFinite)) return { status: 'unavailable' };
  return { status: 'estimated', location: fp.short ?? fp.name, id: fp.id,
    low: Math.min(...scores), high: Math.max(...scores), unlisted: !known.length };
}

export function crossingClosureHtml(score, routeFallback = false) {
  if (!score || score.status === 'unavailable') return '<p class="closure-estimate-line">Crossing closure model (1 hour): unavailable</p>';
  if (score.status === 'closed') return '<p class="closure-estimate-line">Official closure reported at this crossing.</p>';
  const a = percent(score.low), b = percent(score.high);
  return '<div class="closure-estimate"><p class="closure-estimate-line">'
    + (routeFallback ? 'Highest crossing score (' + esc(score.location) + ', 1 hour): ' : 'Crossing closure model (1 hour): ')
    + (a === b ? a : a + ' to ' + b) + '</p>'
    + '<details class="closure-estimate-info"><summary>About this estimate</summary><p>'
    + 'Experimental model score from radar and river readings at the mapped crossing. '
    + (score.unlisted ? 'No matched county report; the model checks both values of the caution input. ' : '')
    + 'Not validated as a closure probability here and not a road-clearance report.</p></details></div>';
}

export function routeClosureEstimate(route, data, now = Date.now()) {
  if (route?.points && routeClosures(route).length) return {status:'closed',hour:null,today:null};
  const m = route?.closureModel;
  return m?.status === 'estimated' ? {status:'estimated',hour:m.hour,today:null,points:m.points} : {status:'unavailable',hour:null,today:null};
}

const percent = (p) => (p < 0.01 ? 'under 1%' : (p * 100).toFixed(0) + '%');
// The "Closure in 1 hour" tile on every route card: the one-hour closure predictor's
// percentage. It is the trained ML model (closureTreeProbability, fed by NOAA MRMS radar rain and
// FLASH, the two nearest USGS gauges and the county list). It is not the 1–5 Live risk badge next
// to it and not the SFINCS road forecast; neither feeds it. docs/CLOSURE-PREDICTOR.md.
//
// What it shows, in order:
//   Closed     an official county closure is on the route; the model is not shown over it.
//   NN%        the route's ML estimate from the county barricade points it uses.
//   NN%        the highest mapped-crossing score, labeled so, when no county point applies.
//   Loading    the page hasn't read NOAA's radar and FLASH files yet (first seconds, each refresh).
//   Unavailable, with the reason: the NOAA files didn't load, they are over 30 minutes old, or
//              nothing on the route can be scored. Missing inputs never read as 0%.
export function closurePercentTile(route, data, now = Date.now()) {
  const radar = data?.closureRadar;
  const estimate = routeClosureEstimate(route, data, now);
  const until = (radar?.time ?? NaN) + RADAR_STALE_MS;
  const fresh = radar?.status === 'ok' && Number.isFinite(until) && now <= until && now >= radar.time;
  const crossing = route?.crossingClosure;
  let value = 'Unavailable', note = 'Nothing on this route to score';
  if (estimate.status === 'closed') {
    value = 'Closed'; note = 'Official report';
  } else if (!radar) {
    value = 'Loading'; note = 'Reading NOAA radar';
  } else if (radar.status !== 'ok') {
    note = 'NOAA radar files did not load';
  } else if (!fresh) {
    note = 'NOAA radar over 30 min old';
  } else if (estimate.status === 'estimated') {
    value = percent(estimate.hour); note = 'ML estimate';
  } else if (crossing?.status === 'estimated') {
    const low = percent(crossing.low), high = percent(crossing.high);
    value = low === high ? low : low + ' to ' + high;
    note = 'Highest crossing score';
  }
  // A shown percentage expires with its radar: updateCheckAge() redraws the tile after `until`.
  const expiry = fresh && !['Unavailable', 'Closed', 'Loading'].includes(value) ? ' data-live-closure-until="' + until + '" data-closure-route="' + esc(route.id) + '"' : '';
  return '<span' + expiry + ' aria-label="Closure in 1 hour, ' + esc(value + ', ' + note)
    + '">Closure in 1 hour<strong>' + esc(value) + '</strong><small>' + esc(note) + '</small></span>';
}

export function closureEstimateHtml(route, data, now = Date.now()) {
  const estimate = routeClosureEstimate(route,data,now);
  if (estimate.status === 'unavailable' && route?.crossingClosure?.status === 'estimated') {
    return crossingClosureHtml(route.crossingClosure, true);
  }
  const value = estimate.hour == null ? 'unavailable' : percent(estimate.hour);
  const line = estimate.status === 'closed'
    ? 'Official closure reported. Closure model: 1 hour unavailable.'
    : 'Chances of closure (model): 1 hour: '+value;
  const top = estimate.points?.[0];
  return '<div class="closure-estimate" data-closure-estimate="'+estimate.status+'">'
    + '<p class="closure-estimate-line">'+line+'</p>'
    + '<details class="closure-estimate-info"><summary>About this estimate</summary><p>'
    + 'Experimental estimate that the county reports a barricade on this route Closed within the next hour. '
    + 'It reads radar rain and NOAA FLASH near each county barricade point the route uses, the two nearest river gauges, and the county\'s current list. '
    + 'Tested on the 2025 and 2026 storm seasons, held out of training: closures are rare, so most came while the figure was still very low, and on these routes the higher figures ran above what happened. A rising figure is the signal more than the number itself. '
    + 'Official closure reports remain separate.'
    + (top ? ' Highest point: '+esc(top.location)+', '+percent(top.p)+'.' : '')
    + (estimate.status === 'unavailable' ? ' Current radar files and a county barricade point on the route are needed; missing data is not 0%.' : '')
    + '</p></details></div>';
}
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
