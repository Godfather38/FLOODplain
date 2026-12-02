import test from 'node:test';
import assert from 'node:assert/strict';
import { riverGaugeEvidence } from '../public/river-gauge-evidence.js';
import { FAILURE_POINTS, USGS_SITES, STALE_MS } from '../public/config.js';

const trico = FAILURE_POINTS.find(fp => fp.id === 'sc-trico-marana');
const now = Date.parse('2026-12-02T07:43:00Z');
const observed = Date.parse('2026-12-02T06:45:00Z');
const resolve = rows => riverGaugeEvidence(rows, trico.river, USGS_SITES, now, STALE_MS);

test('shows measurements, station names and Arizona time independently of any model', () => {
  const r = resolve([{siteId: trico.river[0], cfs: 14.3, time: observed}, {siteId: trico.river[1], cfs: 57.5, time: observed}]);
  assert.match(r.why, /Trico Rd: 14\.3 cfs at Dec 1, 11:45 PM AZ/);
  assert.match(r.why, /Cortaro Rd: 57\.5 cfs/);
  assert.match(r.detail, /not water depth or road clearance/);
  assert.doesNotMatch(r.why + r.detail, /forecast|expired|Missing/);
});
test('zero is a measurement; one invalid station does not hide the other', () => {
  const r = resolve([{siteId: trico.river[0], cfs: 0, time: observed}, {siteId: trico.river[1], cfs: 37, time: now+1}]);
  assert.match(r.why, /Trico Rd: 0 cfs/);
  assert.doesNotMatch(r.why, /Cortaro|37 cfs/);
  assert.match(r.detail, /Missing or stale:.*Cortaro/);
});
test('missing, expired and invalid readings do not look like measured zero', () => {
  assert.match(resolve(undefined).why, /No recent valid USGS/);
  const r = resolve([{siteId: trico.river[0], cfs: 14.3, time: now-STALE_MS-1}, {siteId: trico.river[1], cfs: -1, time: observed}]);
  assert.match(r.why, /No recent valid USGS/);
  assert.match(r.detail, /Trico Rd.*Cortaro/);
});
