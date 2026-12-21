import test from 'node:test';
import assert from 'node:assert/strict';
import zlib from 'node:zlib';
import { gribGrid, gribPacking, decodeCrop, cropFor, sample, latestWithLags } from '../public/mrms.js';

const u32 = (v) => [(v >>> 24) & 255, (v >>> 16) & 255, (v >>> 8) & 255, v & 255];
const s32 = (v) => (v < 0 ? u32((-v | 0x80000000) >>> 0) : u32(v));
const section = (num, body) => Uint8Array.from([...u32(body.length + 5), num, ...body]);
function chunk(type, body) {
  return [...u32(body.length), ...Buffer.from(type), ...body, 0, 0, 0, 0];
}
// A small GRIB2 message on the MRMS grid layout, 16-bit grey PNG, value = (R + X*2^E) / 10^D.
function grib({ ni, nj, lat0, lon0, step, raw, ref = 0, e = 0, d = 1 }) {
  const rows = [];
  for (let r = 0; r < nj; r++) { rows.push(r % 2 ? 2 : 0); for (let c = 0; c < ni; c++) { const v = raw[r * ni + c]; rows.push(v >> 8, v & 255); } }
  // Row filter 2 (up) on odd rows: store differences from the row above.
  const line = 1 + ni * 2;
  for (let r = nj - 1; r >= 1; r--) if (r % 2) for (let k = 1; k < line; k++) rows[r * line + k] = (rows[r * line + k] - rows[(r - 1) * line + k] + 256) & 255;
  const png = [137, 80, 78, 71, 13, 10, 26, 10, ...chunk('IHDR', [...u32(ni), ...u32(nj), 16, 0, 0, 0, 0]),
    ...chunk('IDAT', [...zlib.deflateSync(Buffer.from(rows))]), ...chunk('IEND', [])];
  const sec3 = new Array(67).fill(0);
  [...u32(ni)].forEach((b, i) => { sec3[25 + i] = b; }); [...u32(nj)].forEach((b, i) => { sec3[29 + i] = b; });
  s32(Math.round(lat0 * 1e6)).forEach((b, i) => { sec3[41 + i] = b; }); s32(Math.round(lon0 * 1e6)).forEach((b, i) => { sec3[45 + i] = b; });
  u32(Math.round(step * 1e6)).forEach((b, i) => { sec3[58 + i] = b; }); u32(Math.round(step * 1e6)).forEach((b, i) => { sec3[62 + i] = b; });
  const ref32 = new Uint8Array(new Float32Array([ref]).buffer).reverse();
  const sec5 = [0, 0, 0, 0, 0, 41, ...ref32, e >> 8, e & 255, d >> 8, d & 255, 16, 0];
  const body = [...section(3, sec3), ...section(5, sec5), ...section(6, [255]), ...section(7, png)];
  const total = 16 + body.length + 4;
  return Uint8Array.from([...Buffer.from('GRIB'), 0, 0, 0, 2, 0, 0, 0, 0, ...u32(total), ...body, ...Buffer.from('7777')]);
}

test('decodes a PNG-packed GRIB2 crop with signed corners and row filters', async () => {
  const ni = 6, nj = 5, raw = Array.from({ length: ni * nj }, (_, i) => i * 37);
  const bytes = grib({ ni, nj, lat0: 32.5, lon0: 248.7, step: 0.01, raw });
  assert.equal(gribGrid(bytes.subarray(16 + 0 + 0, 16 + 72)).ni, ni);
  const crop = await decodeCrop(bytes, { r0: 1, r1: 3, c0: 2, c1: 4 });
  assert.equal(crop.rows, 3); assert.equal(crop.cols, 3);
  for (let r = 1; r <= 3; r++) for (let c = 2; c <= 4; c++) assert.ok(Math.abs(crop.values[(r - 1) * 3 + (c - 2)] - raw[r * ni + c] / 10) < 1e-4);
  assert.equal(gribPacking(bytes.subarray(88, 88 + 20)).bits, 16);
});

test('sample keeps the cell and the most within one cell, and drops no-data codes', async () => {
  const crop = { lat0: 32.5, lon0: 248.7, di: 0.01, dj: 0.01, r0: 0, c0: 0, rows: 3, cols: 3, values: Float32Array.from([1, 2, 3, 4, 5, -999, 7, 8, -1]) };
  assert.deepEqual(sample(crop, 32.49, -111.29), { cell: 5, max3: 8 });
  assert.deepEqual(sample({ ...crop, values: new Float32Array(9).fill(-3) }, 32.49, -111.29).max3, NaN);
  const c = cropFor([-111.31426, 32.224, -110.97614, 32.46369]);
  assert.ok(c.r0 < c.r1 && c.c0 < c.c1 && c.r0 > 2000 && c.c0 > 1800);
});

test('latest file and the files exactly 1 h and 2 h before it, from the bucket listing', async () => {
  const t0 = Date.UTC(2026, 7, 15, 2, 0, 0);
  const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
  const times = [t0 - 2 * 3600000, t0 - 3600000, t0 - 60000, t0, t0 + 120000];
  const bytes = zlib.gzipSync(grib({ ni: 3, nj: 3, lat0: 32.5, lon0: 248.7, step: 0.01, raw: [1, 2, 3, 4, 5, 6, 7, 8, 9] }));
  const fetcher = async (url) => url.includes('list-type=2')
    ? new Response(times.map((t) => `<Key>CONUS/P/x/MRMS_P_${stamp(t)}.grib2.gz</Key>`).join(''))
    : new Response(new Blob([bytes]).stream());
  const got = await latestWithLags('P', t0 + 60000, [3600000, 2 * 3600000], { r0: 0, r1: 2, c0: 0, c1: 2 }, fetcher);
  assert.equal(got.time, t0);
  assert.equal(got.grids.length, 3);
  assert.ok(got.grids.every(Boolean));
  assert.equal(got.grids[2].values[4], 0.5);
});

test('1-hour predictor input: a listed newest file that 404s falls back to the next older file', async () => {
  const t0 = Date.UTC(2026, 7, 15, 2, 0, 0);
  const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
  const times = [t0 - 3600000 - 120000, t0 - 3600000, t0 - 120000, t0];
  const bytes = zlib.gzipSync(grib({ ni: 3, nj: 3, lat0: 32.5, lon0: 248.7, step: 0.01, raw: [1, 2, 3, 4, 5, 6, 7, 8, 9] }));
  const fetcher = async (url) => url.includes('list-type=2')
    ? new Response(times.map((t) => `<Key>CONUS/P/x/MRMS_P_${stamp(t)}.grib2.gz</Key>`).join(''))
    : url.includes(stamp(t0)) ? new Response('', { status: 404 }) : new Response(new Blob([bytes]).stream());
  const got = await latestWithLags('P', t0, [3600000], { r0: 0, r1: 2, c0: 0, c1: 2 }, fetcher);
  assert.equal(got.time, t0 - 120000);
  assert.ok(got.grids.every(Boolean));
});
