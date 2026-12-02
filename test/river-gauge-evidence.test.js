import test from 'node:test';
import assert from 'node:assert/strict';
import { crossingGaugeIds, gaugeObservations, riverGaugeEvidence } from '../public/river-gauge-evidence.js';
import { FAILURE_POINTS, USGS_SITES, STALE_MS } from '../public/config.js';

const point = id => FAILURE_POINTS.find(fp => fp.id === id);
const trico = point('sc-trico-marana');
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
test('zero is a measurement; an invalid station gets its own missing row', () => {
  const r = resolve([{siteId: trico.river[0], cfs: 0, time: observed}, {siteId: trico.river[1], cfs: 37, time: now+1}]);
  assert.match(r.why, /Trico Rd: 0 cfs/);
  assert.match(r.why, /Cortaro Rd: No valid reading available/);
  assert.doesNotMatch(r.why, /37 cfs/);
});
test('stale, missing and negative readings do not look current', () => {
  const r = resolve([{siteId: trico.river[0], cfs: 14.3, time: now-STALE_MS-1}, {siteId: trico.river[1], cfs: -1, time: observed}]);
  assert.match(r.why, /Trico Rd: Stale, last valid: 14\.3 cfs/);
  assert.match(r.why, /Cortaro Rd: No valid reading available/);
  assert.deepEqual(r.rows.map(row => row.status), ['stale', 'missing']);
});
test('Brawley uses its linked wash gauge; full inventory includes all six and excludes non-discharge parameters', () => {
  const ids = Object.keys(USGS_SITES);
  assert.equal(ids.length, 6);
  assert.deepEqual(crossingGaugeIds(point('brawley-dip')), ['09487000']);
  assert.deepEqual(crossingGaugeIds(trico), ['09486520', '09486500']);
  const captured = gaugeObservations(ids, ids.map((_, i) => ({
    '00060': [{t: now+1000, v: 999}, {t: observed, v: i}, {t: observed-1000, v: 7}],
    '00065': [{t: observed, v: 999}],
  })), now);
  assert.deepEqual(captured.map(r => r.cfs), [0,1,2,3,4,5]);
  assert.deepEqual(riverGaugeEvidence(captured, ids, USGS_SITES, now, STALE_MS).rows.map(r => r.id), ids);
});
