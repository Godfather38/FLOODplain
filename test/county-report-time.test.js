// County ALERT report times: scorecard rain and wash checks, and the owner input alerts.
// Values are from FLOODplain's own copies of the county feed, Nov 2026 to Jan 2027.
import test from 'node:test';
import assert from 'node:assert/strict';
import { countyReportTime, checkRain } from '../public/logic.js';
import { alertSnapshot } from '../public/engine.js';
import * as cfg from '../public/config.js';
import { expectedInputHealth_ } from '../worker/generated/input-health.js';

const at = (s) => Date.parse(`${s}-07:00`); // Arizona
const MUSEUM = '6500';
const county = (last, extra = {}) => ({ data: Object.keys(cfg.RAIN_GAUGES).map((site) => ({
  site, source: 'pima', name: cfg.RAIN_GAUGES[site], latitude: '32.3', longitude: '-111.2', last_rpt: last, rain: Array(9).fill(0), ...extra[site],
})) });
const quiet = (last) => ({ last_rpt: last, rain: Array(9).fill(-999) });
const rainReason = (rain, now, id = MUSEUM) => expectedInputHealth_({ usgs: {}, rain, stream: null }, now).find((r) => r.id === `rain:${id}`).reason;

test('a 12:00 AM county report sent as 5:00 PM the same day is read as 12:00 AM', () => {
  const now = at('2026-12-28T00:29:00');
  assert.equal(countyReportTime('2026-12-28T17:00:00', now), '2026-12-28T00:00:00-07:00');
  assert.equal(countyReportTime('2026-12-27T17:00:00', now), '2026-12-27T17:00:00-07:00'); // a real 5:00 PM report
  // Any other future time is still sent on as is, so it is still refused.
  for (const s of ['2026-12-28T18:00:00', '2026-12-28T17:00:01', '2026-12-29T17:00:00']) assert.equal(countyReportTime(s, now), `${s}-07:00`);
  assert.equal(countyReportTime(null, now), null);
});

test('rain checks still have readings in the hour after midnight', () => {
  const now = at('2026-12-28T00:29:00');
  const snap = alertSnapshot(county('2026-12-28T17:00:00').data, [], now);
  for (const p of cfg.FAILURE_POINTS) for (const [rule, ids] of Object.entries(p.rain ?? {})) {
    assert.equal(checkRain(snap, ids, cfg.RAIN[rule], cfg.RAIN_GAUGES, now, cfg.STALE_MS).level, 'ok', `${p.id} ${rule}`);
  }
  assert.equal(rainReason(county('2026-12-28T17:00:00'), now), '');
  assert.equal(rainReason(county('2026-12-28T18:00:00'), now), 'Missing or invalid observation time');
});

test('owner input alert: a gauge the county emptied after 12 quiet hours waits for the 24-hour limit', () => {
  // Jan 1, 2027: last report 6:00 PM, emptied by the county after 6:00 AM, back at 9:00 AM.
  assert.equal(rainReason(county('2027-01-01T08:00:00', { [MUSEUM]: quiet('2026-12-31T18:00:00') }), at('2027-01-01T08:20:00')), '');
  // Dec 25 to 26: quiet 39 hours, which is a real outage.
  assert.equal(rainReason(county('2026-12-26T13:00:00', { [MUSEUM]: quiet('2026-12-25T05:00:00') }), at('2026-12-26T13:16:00')), 'No report from this gauge in over 24 hours');
  // Dec 27: last report 12:00 AM, still stamped 5:00 PM when the county emptied it.
  const dec27 = county('2026-12-27T13:00:00', { [MUSEUM]: quiet('2026-12-27T17:00:00') });
  assert.equal(rainReason(dec27, at('2026-12-27T13:59:00')), '');
  assert.equal(rainReason(dec27, at('2026-12-27T18:30:00')), '');
  // Empty totals beside a recent report are still a broken reading.
  assert.equal(rainReason(county('2027-01-01T08:00:00', { [MUSEUM]: quiet('2027-01-01T08:00:00') }), at('2027-01-01T08:20:00')), 'Missing or malformed reading');
});

test('owner input alert: quiet gauges are reported right away when a crossing has no other rain gauge', () => {
  const q = quiet('2026-12-31T18:00:00');
  const rain = county('2027-01-01T08:00:00', { 6500: q, 6490: q, 6520: q });
  assert.match(rainReason(rain, at('2027-01-01T08:20:00')), /over 12 hours, and a crossing has no other/);
});
