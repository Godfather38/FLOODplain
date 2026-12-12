import { FAILURE_POINTS, RAIN } from './config.js?v=dev';
import { riskScore, routeScore, routeClosures, worst } from './logic.js?v=dev';
import { levelFor, LIVE_MAX_AGE_MS, roadForecastPoint } from './road-forecast.js?v=dev';

const feed = 'https://raw.githubusercontent.com/Godfather38/FLOODplain/radar-data/radar.json';
const HOUR = 3600000;

// Integrate exactly [now, now + 60 minutes] across scan-relative 5-minute bins.
export function rainAhead(data, id, now) {
  const offset = (now - Date.parse(data?.scan)) / 300000;
  const bins = data?.points?.[id];
  if (data?.version !== 2 || data.status !== 'tracked' || !(offset >= 0 && offset <= 3)
      || !Array.isArray(bins) || bins.length !== 15) return null;
  let total = 0;
  for (const [i, value] of bins.entries()) {
    if (!Number.isFinite(value) || value < 0 || value > 4) return null;
    total += value * Math.max(0, Math.min(i+1, offset+12) - Math.max(i, offset));
  }
  return Math.round(total * 1e6) / 1e6;
}

// Interpolate the route's maximum road depth between adjacent valid frames only.
export function depthAhead(sf, now) {
  const age = now - Date.parse(sf?.issuedAt);
  if (sf?.status !== 'current' || !(age >= -300000 && age <= LIVE_MAX_AGE_MS)
      || !Array.isArray(sf.hours)) return null;
  const target = now + HOUR;
  const index = sf.hours.findIndex(h => Number.isFinite(h?.time) && h.time >= target);
  const a = sf.hours[index - 1], b = sf.hours[index];
  const valid = h => Number.isFinite(h?.over) && h.over >= 0;
  if (!valid(b)) return null;
  if (b.time === target) return b.over;
  if (!valid(a) || !(a.time < target && b.time - a.time <= HOUR)) return null;
  return a.over + (b.over-a.over) * (target-a.time) / (b.time-a.time);
}

export function projectedScore(route, now, radar = snapshot) {
  if (routeClosures(route).length) return {score: null, source: 'Official closure in effect; no reopening forecast'};
  const depth = depthAhead(route.sfincs, now);
  let coverage = 0;
  // Retain live warnings. Remove the whole-run peak before scoring the target hour.
  const points = route.points.filter(p => !p.checks.some(c => c.src === 'sfincs')).map(p => {
    const fp = FAILURE_POINTS.find(f => f.id === p.id);
    const rules = fp?.rain?.local ? RAIN.local : fp?.rain?.road ? RAIN.road : null;
    if (!rules || ['bridge', 'river'].includes(fp.kind)) return p;
    // The same rainfall must not contribute once through SFINCS and again here.
    if (depth != null && route.sfincs?.rainfallForcing?.radarIncluded === true) return p;
    const inches = rainAhead(radar, p.id, now);
    if (inches == null) return p;
    coverage++;
    let level = ['danger', 'caution', 'watch'].find(l => inches >= rules[l]?.h1) || 'ok';
    if (level === 'danger' && fp.kind !== 'dip') level = 'caution';
    const src = fp.rain.local ? 'rain-local' : 'rain-road';
    // A gauge and its radar projection count as one rain signal.
    const checks = p.checks.filter(c => c.src !== src);
    const live = p.checks.find(c => c.src === src);
    checks.push({src, level: worst([level, live?.level || 'ok'])});
    return {...p, checks, level: worst([p.level, level])};
  });
  if (depth != null) points.push(roadForecastPoint(route.id, {
    maxOver: depth, level: levelFor(depth), time: now + HOUR
  }));
  if (!coverage && depth == null) return {score: null, source: 'No fresh forecast'};
  const level = worst(points.map(p => p.level));
  const score = Math.min(5, Math.max(routeScore({points, level}) ?? 1,
    ...points.map(p => (riskScore(p) ?? 1) + (p.handAdd ?? 0))));
  // Rain alone cannot establish a low road risk without model coverage.
  if (depth == null && score < 2) return {score: null, source: 'No road model'};
  return {score, source: depth == null ? 'Rain only' : coverage ? 'Rain + model' : 'Model only'};
}

let snapshot;
let busy = false;

export async function refreshRadar(redraw) {
  if (busy) return;
  busy = true;
  try {
    const r = await fetch(feed, {cache: 'no-store', signal: AbortSignal.timeout(10000)});
    if (r.ok) snapshot = await r.json();
  } catch {
    // The previous result can only display until its original expiry.
  } finally {
    busy = false;
    redraw();
  }
}
