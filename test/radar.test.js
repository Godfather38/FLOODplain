import test from 'node:test';
import assert from 'node:assert/strict';
import { radarText } from '../public/radar.js';
import { RAIN, FAILURE_POINTS } from '../public/config.js';

const time = Date.parse('2021-08-17T07:10:00Z');
const point = FAILURE_POINTS.find(p => p.id === 'brawley-dip');
const data = { version: 1, status: 'tracked', scan: new Date(time).toISOString(),
  points: { [point.id]: Array(12).fill(.08) } };
const show = (d, t = time) => radarText(d, [point], RAIN.local, t);

test('hourly rainfall and local time appear without a closure verdict', () => {
  assert.match(show(data), /Very heavy rain possible near Brawley Wash dip, 0.96 in.*12:10 AM to 1:10 AM/);
  assert.doesNotMatch(show(data), /closed|safe|open/i);
});
test('stale, missing, wrong version and future scans fail closed', () => {
  for (const d of [null, {}, {...data, version: 2}, {...data, scan: 'bad'}])
    assert.match(show(d), /unavailable/);
  for (const t of [time - 1, time + 900001]) assert.match(show(data, t), /unavailable/);
});
test('requires all 12 valid bins for this crossing', () => {
  for (const v of [[], Array(12).fill(null), Array(12).fill(-1), Array(12).fill(Infinity)])
    assert.match(show({...data, points: {[point.id]: v}}), /unavailable/);
  assert.match(radarText(data, [FAILURE_POINTS[1]], RAIN.local, time), /unavailable/);
  assert.match(show({...data, status: 'no-track'}), /No reliable/);
});
