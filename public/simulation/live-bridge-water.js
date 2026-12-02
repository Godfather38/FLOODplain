// Display-only native SFINCS bridge point evidence. This is deliberately not
// a source for route scores, alerts, or the whole-road forecast.
import { LIVE_MAX_AGE_MS, WET_M } from '../road-forecast.js?v=dev';

const REPO = 'Godfather38/FLOODplain';
const REF = 'refs/heads/live-all-route-web';
const REF_URL = `https://api.github.com/repos/${REPO}/git/ref/heads/live-all-route-web`;
const SCHEMA = 'floodplain-all-route-web/v1';
const QUANTITY = 'Exact native values at each route point: zs = water surface NAVD88 m, depth = native volume / full cell area (m), per frame time; null = no value.';
const sourceAt = commit => `https://raw.githubusercontent.com/${REPO}/${commit}/`;
const isCommit = value => typeof value === 'string' && /^[a-f0-9]{40}$/.test(value);
const timestamp = value => typeof value === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(value) ? Date.parse(value) : NaN;
const samePoint = (lon, lat, coords) => Array.isArray(coords) && coords.length === 2 &&
  Number.isFinite(lon) && Number.isFinite(lat) && lon === coords[0] && lat === coords[1];
const unavailable = reason => ({ status: 'unavailable', reason });

async function readJson(url, cap, fetchImpl) {
  const r = await fetchImpl(url, { cache: 'no-store', signal: AbortSignal.timeout(8000) });
  if (!r.ok || !r.body || Number(r.headers.get('content-length')) > cap) throw new Error('Bridge publication did not answer');
  const reader = r.body.getReader(), decode = new TextDecoder();
  let count = 0, json = '';
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      if ((count += value.byteLength) > cap) throw new Error('Bridge publication exceeds size limit');
      json += decode.decode(value, { stream: true });
    }
  } finally {
    if (count > cap) await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
  return JSON.parse(json + decode.decode());
}

export async function loadLiveBridgePublication(fetchImpl = fetch) {
  // One commit pins both files. A builtAt query on the mutable branch is not a
  // content binding; do not compare a package and points by branch URL.
  const ref = await readJson(REF_URL, 32_768, fetchImpl);
  const commit = ref?.object?.sha;
  if (ref?.ref !== REF || ref?.object?.type !== 'commit' || !isCommit(commit)) throw new Error('Cannot pin live bridge publication');
  const base = sourceAt(commit);
  const [manifest, points] = await Promise.all([
    readJson(base + 'package.json', 1_310_720, fetchImpl),
    readJson(base + 'route-points.json', 1_310_720, fetchImpl),
  ]);
  return { commit, manifest, points };
}

export function liveBridgeWater(publication, fp, road, now) {
  const { commit, manifest, points } = publication ?? {};
  if (!isCommit(commit) || manifest?.schema !== SCHEMA || manifest?.live !== true || points?.meaning !== QUANTITY)
    return unavailable('No verified native water-surface forecast.');
  const rawRoad = road?.roadwayEstimate;
  if (!rawRoad || !Number.isFinite(rawRoad.elevationM) || rawRoad.verticalDatum !== 'NAVD88' ||
      road.location?.type !== 'Point' || !samePoint(fp.lon, fp.lat, road.location.coordinates))
    return unavailable('No matching roadway elevation in NAVD88 for this point.');
  const built = timestamp(manifest.builtAt);
  if (!Number.isFinite(built) || built > now || now - built > LIVE_MAX_AGE_MS)
    return unavailable('The latest bridge publication is out of date.');
  const candidates = (Array.isArray(manifest.cases) ? manifest.cases : []).flatMap(c => {
    if (!Array.isArray(c?.routes) || !Array.isArray(c.routePoints) || !Array.isArray(fp.routes)) return [];
    return c.routePoints.filter(p => p?.id === fp.id).map(point => ({ info: c, point }));
  }).filter(({info,point}) => Array.isArray(point.routes) && fp.routes.some(r => info.routes.includes(r) && point.routes.includes(r)));
  if (candidates.length !== 1) return unavailable('No unique native model point for this crossing.');
  const { info, point } = candidates[0];
  if (!samePoint(point.lon, point.lat, road.location.coordinates) || !Number.isInteger(point.slot) || point.slot < 0 ||
      !Number.isInteger(point.nativeCell) || point.nativeCell < 0 || !Number.isInteger(info.nativeCells) || point.nativeCell >= info.nativeCells)
    return unavailable('The model point does not match this bridge.');
  const issued = timestamp(info.issuedAt), from = timestamp(info.validFrom), to = timestamp(info.validTo);
  if (info.status !== 'complete' || typeof info.runId !== 'string' || !/^[a-z0-9][a-z0-9._-]{0,160}$/i.test(info.runId) ||
      !/^[a-f0-9]{64}$/.test(info.sourceManifestSha256 ?? '') || !Number.isFinite(issued) ||
      issued > built || now - issued > LIVE_MAX_AGE_MS || !(from <= now && now <= to) || !(issued <= to))
    return unavailable('No fresh run covers the current time.');
  const sameCase = points.cases?.[info.key], sample = sameCase?.points?.[fp.id];
  const times = sameCase?.times, depths = sample?.depth, surfaces = sample?.zs;
  if (!Array.isArray(times) || !Array.isArray(depths) || !Array.isArray(surfaces) ||
      !Array.isArray(info.frames) || !times.length || times.length !== info.frames.length ||
      depths.length !== times.length || surfaces.length !== times.length || sample.slot !== point.slot ||
      (sameCase.runId != null && sameCase.runId !== info.runId) ||
      times.some((t, i) => t !== info.frames[i]?.time)) return unavailable('Model publication files do not agree.');
  const stamps = times.map(timestamp);
  if (stamps[0] !== from || stamps.at(-1) !== to ||
      stamps.some((t, i) => !Number.isFinite(t) || (i > 0 && (t <= stamps[i-1] || t - stamps[i-1] > 3600e3))))
    return unavailable('Bridge model frames do not cover the published period.');
  let peak = null;
  for (let i = 0; i < stamps.length; i++) {
    if (stamps[i] < now) continue;
    const depth = depths[i], surface = surfaces[i];
    if (!Number.isFinite(depth) || depth < 0 || (depth >= WET_M && !Number.isFinite(surface)))
      return unavailable('A remaining bridge model sample is missing; no complete comparison.');
    if (depth >= WET_M && (!peak || surface > peak.waterM)) peak = { waterM: surface, time: times[i] };
  }
  const base = sourceAt(commit);
  const provenance = { case: info.key, runId: info.runId, cell: point.nativeCell, issuedAt: info.issuedAt,
    validFrom: info.validFrom, validTo: info.validTo, manifestUrl: base + 'package.json', pointsUrl: base + 'route-points.json' };
  // A dry native cell may have a null or numeric 'zs' (terrain, not water).
  if (!peak) return { status: 'dry', ...provenance };
  return { status: 'estimated', ...provenance, ...peak, roadM: rawRoad.elevationM,
    differenceM: rawRoad.elevationM - peak.waterM, datum: 'NAVD88' };
}
