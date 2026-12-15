import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { makeGas } from './gas-mock.js';
import { USGS_SITES, RAIN_GAUGES } from '../public/config.js';

// The `?feed=health` state that .github/workflows/service-check.yml fails on.
// It answers "is each source answering?"; record-level gaps are the expected-input check's job.
const out = join(mkdtempSync(join(tmpdir(), 'legacy-health-')), 'bundle.gs');
execFileSync(process.execPath, ['tools/build_gas.mjs'], { env: { ...process.env, GAS_OUT: out } });
const SRC = readFileSync(out, 'utf8'), now = Date.parse('2026-11-05T10:30:00Z');
const incomplete = JSON.parse(readFileSync(new URL('./fixtures/county-incomplete-2026-11-05.json', import.meta.url)));
function healthy() {
  return {
    usgs: Object.fromEntries(Object.keys(USGS_SITES).map((id) => [id, { features: [{ properties: { parameter_code: '00060', value: 0, time: new Date(now).toISOString() } }] }])),
    rain: { data: Object.keys(RAIN_GAUGES).map((site) => ({ site, last_rpt: '2026-11-05T03:00:00', rain: Array(9).fill(0) })) },
    stream: { data: [{ site: '6443', last_rpt: '2026-11-05T03:00:00', flow: 0 }] },
    closures: { features: [] }, nws: { features: [] }, tvClosures: { d: [] }, tvWork: { d: {} },
  };
}
function serviceWith(closures, code = 200) {
  const clock = { now };
  const gas = makeGas(clock, SRC, (reqs) => reqs.map(({ url }) => {
    const raw = healthy();
    const site = /USGS-(\d+)/.exec(url)?.[1];
    const county = url.includes('arcgis');
    const body = site ? raw.usgs[site] : county ? closures
      : url.includes('currain') ? raw.rain : url.includes('currentstream') ? raw.stream
      : url.includes('weather.gov') ? raw.nws : url.includes('GetConstructionEvents') ? raw.tvWork : raw.tvClosures;
    return { getResponseCode: () => (county ? code : 200), getContentText: () => JSON.stringify(body) };
  }));
  gas.api.computeVerdict_('avra');
  return { gas, county: JSON.parse(gas.props.get('health')).county };
}

test('a county list with one record missing its Status is answering, not down', () => {
  const { gas, county } = serviceWith(structuredClone(incomplete));
  assert.equal(county.downSince, undefined);
  assert.equal(county.lastOk, now);
  // The gap is still reported where it belongs: texts say the county data is incomplete.
  assert.match(gas.api.computeVerdict_('avra').text, /County data is incomplete/);
});

test('an unanswered or malformed county feed is still down', () => {
  for (const [body, code] of [[{ features: [] }, 503], [{ error: { code: 400 } }, 200], [{ notFeatures: true }, 200]]) {
    const { county } = serviceWith(body, code);
    assert.equal(county.downSince, now);
  }
});
