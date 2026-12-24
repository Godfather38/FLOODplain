// NOAA MRMS grids (radar rain and FLASH flash-flood products) read straight from the public
// archive, s3://noaa-mrms-pds, which allows browser requests. Each file is one GRIB2 message on
// a 0.01 degree grid (about 1 km), packed as PNG (template 5.41). Only the rows around the box
// asked for are unpacked, so a 1 MB file costs a fraction of a second and little memory.
// tools/closure/mrms_points.py samples the same files for training; sample() here keeps the
// same two numbers it does: the point's own cell and the largest value one cell around it.
export const MRMS_BUCKET = 'https://noaa-mrms-pds.s3.amazonaws.com';
const MINUTE = 60000;

// GRIB2 signed numbers are sign and magnitude, not two's complement.
const signed = (v, bits) => (v & (1 << (bits - 1))) ? -(v & ((1 << (bits - 1)) - 1)) : v;
const u32 = (b, i) => ((b[i] << 24) >>> 0) + (b[i + 1] << 16) + (b[i + 2] << 8) + b[i + 3];
const s32 = (b, i) => { const v = u32(b, i); return v >= 0x80000000 ? -(v - 0x80000000) : v; };

export function gribSections(bytes) {
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== 'GRIB' || bytes[7] !== 2) throw new Error('not a GRIB2 file');
  const out = {};
  let i = 16;
  while (i + 5 <= bytes.length && String.fromCharCode(...bytes.subarray(i, i + 4)) !== '7777') {
    const len = u32(bytes, i), num = bytes[i + 4];
    if (!len) throw new Error('bad GRIB2 section length');
    out[num] = bytes.subarray(i, i + len);
    i += len;
  }
  return out;
}

export function gribGrid(sec3) {
  if (((sec3[12] << 8) | sec3[13]) !== 0) throw new Error('not a latitude/longitude grid');
  return {
    ni: u32(sec3, 30), nj: u32(sec3, 34),
    lat0: s32(sec3, 46) / 1e6, lon0: s32(sec3, 50) / 1e6,
    di: u32(sec3, 63) / 1e6, dj: u32(sec3, 67) / 1e6, scan: sec3[71],
  };
}

export function gribPacking(sec5) {
  const template = (sec5[9] << 8) | sec5[10];
  if (template !== 41) throw new Error(`GRIB2 packing ${template} is not PNG`);
  return {
    ref: new DataView(sec5.buffer, sec5.byteOffset + 11, 4).getFloat32(0),
    e: signed((sec5[15] << 8) | sec5[16], 16), d: signed((sec5[17] << 8) | sec5[18], 16), bits: sec5[19],
  };
}

// The PNG inside section 7: header and the zlib stream of its image rows.
function pngParts(png) {
  let i = 8, header = null;
  const idat = [];
  while (i + 8 <= png.length) {
    const len = u32(png, i), type = String.fromCharCode(...png.subarray(i + 4, i + 8));
    const body = png.subarray(i + 8, i + 8 + len);
    if (type === 'IHDR') header = { width: u32(body, 0), height: u32(body, 4), depth: body[8], color: body[9], interlace: body[12] };
    if (type === 'IDAT') idat.push(body);
    if (type === 'IEND') break;
    i += 12 + len;
  }
  if (!header || header.interlace) throw new Error('unsupported PNG');
  const channels = { 0: 1, 2: 3, 4: 2, 6: 4 }[header.color];
  if (!channels) throw new Error('unsupported PNG colour type');
  return { ...header, channels, idat };
}

async function* inflateRows(idat, rowBytes) {
  const stream = new Blob(idat).stream().pipeThrough(new DecompressionStream('deflate'));
  const reader = stream.getReader();
  const line = rowBytes + 1;
  let buf = new Uint8Array(0);
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (value) { const next = new Uint8Array(buf.length + value.length); next.set(buf); next.set(value, buf.length); buf = next; }
      let off = 0;
      while (buf.length - off >= line) { yield buf.subarray(off, off + line); off += line; }
      buf = buf.slice(off);
      if (done) return;
    }
  } finally { reader.cancel().catch(() => {}); }
}

const paeth = (a, b, c) => { const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); return pa <= pb && pa <= pc ? a : pb <= pc ? b : c; };

// Decode a GRIB2 MRMS message, keeping only rows [r0, r1] and columns [c0, c1] (inclusive).
export async function decodeCrop(bytes, { r0, r1, c0, c1 }) {
  const s = gribSections(bytes);
  const grid = gribGrid(s[3]), pack = gribPacking(s[5]);
  if (s[6] && s[6][5] !== 255) throw new Error('GRIB2 bitmaps are not supported');
  if (grid.scan !== 0) throw new Error('unexpected GRIB2 scanning mode');
  const rows = r1 - r0 + 1, cols = c1 - c0 + 1;
  const values = new Float32Array(rows * cols).fill(NaN);
  const scale = 2 ** pack.e, dec = 10 ** pack.d;
  if (pack.bits === 0) return { ...grid, r0, c0, rows, cols, values: values.fill(pack.ref / dec) };
  const png = pngParts(s[7].subarray(5));
  if (png.width !== grid.ni || png.height !== grid.nj) throw new Error('PNG size does not match the grid');
  const bitsPerPixel = png.depth * png.channels, bpp = Math.max(1, bitsPerPixel >> 3);
  const rowBytes = Math.ceil(png.width * bitsPerPixel / 8);
  let prev = new Uint8Array(rowBytes), cur = new Uint8Array(rowBytes), r = 0;
  for await (const line of inflateRows(png.idat, rowBytes)) {
    const f = line[0], raw = line.subarray(1);
    for (let k = 0; k < rowBytes; k++) {
      const a = k >= bpp ? cur[k - bpp] : 0, b = prev[k], c = k >= bpp ? prev[k - bpp] : 0;
      cur[k] = (raw[k] + (f === 0 ? 0 : f === 1 ? a : f === 2 ? b : f === 3 ? (a + b) >> 1 : paeth(a, b, c))) & 255;
    }
    if (r >= r0) {
      for (let j = c0; j <= c1; j++) {
        let x;
        if (bitsPerPixel >= 8) { x = 0; for (let k = 0; k < bpp; k++) x = x * 256 + cur[j * bpp + k]; }
        else { const bit = j * bitsPerPixel; x = (cur[bit >> 3] >> (8 - bitsPerPixel - (bit & 7))) & ((1 << bitsPerPixel) - 1); }
        values[(r - r0) * cols + (j - c0)] = (pack.ref + x * scale) / dec;
      }
    }
    if (++r > r1) break;
    [prev, cur] = [cur, prev];
  }
  if (r <= r1) throw new Error('GRIB2 image ended early');
  return { ...grid, r0, c0, rows, cols, values };
}

// Grid rows and columns covering a box [west, south, east, north], plus one cell all round.
export function cropFor(box, grid = { lat0: 54.995, lon0: 230.005, di: 0.01, dj: 0.01 }) {
  const row = (lat) => Math.round((grid.lat0 - lat) / grid.dj), col = (lon) => Math.round((((lon % 360) + 360) % 360 - grid.lon0) / grid.di);
  return { r0: row(box[3]) - 1, r1: row(box[1]) + 1, c0: col(box[0]) - 1, c1: col(box[2]) + 1 };
}

// The point's own cell and the most in the 3x3 cells around it. Negative values (-1, -3, -999)
// are MRMS no-data codes; values are rounded to 3 decimals as in training.
export function sample(crop, lat, lon) {
  const i = Math.round((crop.lat0 - lat) / crop.dj) - crop.r0, j = Math.round((((lon % 360) + 360) % 360 - crop.lon0) / crop.di) - crop.c0;
  const at = (a, b) => (a < 0 || b < 0 || a >= crop.rows || b >= crop.cols) ? NaN : crop.values[a * crop.cols + b];
  const clean = (v) => (Number.isFinite(v) && v >= 0 ? Math.round(v * 1000) / 1000 : NaN);
  let max = NaN;
  for (let a = i - 1; a <= i + 1; a++) for (let b = j - 1; b <= j + 1; b++) {
    const v = clean(at(a, b));
    if (Number.isFinite(v) && (Number.isNaN(max) || v > max)) max = v;
  }
  return { cell: clean(at(i, j)), max3: max };
}

const stampOf = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
const timeOf = (stamp) => Date.parse(`${stamp.slice(0, 4)}-${stamp.slice(4, 6)}-${stamp.slice(6, 8)}T${stamp.slice(9, 11)}:${stamp.slice(11, 13)}:${stamp.slice(13, 15)}Z`);

// Times of the product's files posted since `since`, oldest first.
export async function listFiles(product, since, fetcher = fetch) {
  const prefix = `CONUS/${product}/`;
  const after = `${prefix}${stampOf(since).slice(0, 8)}/MRMS_${product}_${stampOf(since)}`;
  const r = await fetcher(`${MRMS_BUCKET}/?list-type=2&max-keys=500&prefix=${encodeURIComponent(prefix)}&start-after=${encodeURIComponent(after)}`);
  if (!r.ok) throw new Error(`MRMS list ${r.status}`);
  const xml = await r.text();
  return [...xml.matchAll(/<Key>[^<]*_(\d{8}-\d{6})\.grib2\.gz<\/Key>/g)].map((m) => timeOf(m[1])).sort((a, b) => a - b);
}

export async function fetchCrop(product, time, crop, fetcher = fetch) {
  const s = stampOf(time);
  const r = await fetcher(`${MRMS_BUCKET}/CONUS/${product}/${s.slice(0, 8)}/MRMS_${product}_${s}.grib2.gz`);
  if (!r.ok) throw new Error(`MRMS file ${r.status}`);
  const bytes = new Uint8Array(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
  return { time, ...(await decodeCrop(bytes, crop)) };
}

// 1-hour predictor input (radar rain and FLASH files; not the 1–5 scorecard).
// The newest file at or before `now` that actually loads and, for each lag asked for, the file
// exactly that much older (the training rows used files at those exact offsets). NOAA's listing
// can name a file that isn't there yet or anymore, so if the newest one won't load the next
// older listed files are tried (a few, all still within the listing window). Missing lag files
// come back null.
const NEWEST_TRIES = 4;
export async function latestWithLags(product, now, lagsMs, crop, fetcher = fetch) {
  const longest = Math.max(0, ...lagsMs);
  const times = (await listFiles(product, now - longest - 60 * MINUTE, fetcher)).filter((t) => t <= now);
  // Start each scan together. Reuse identical hours when falling back to older scans.
  const reads=new Map();
  function load(t){
    if(!times.includes(t))return null;
    if(!reads.has(t))reads.set(t,fetchCrop(product,t,crop,fetcher).catch(()=>null));
    return reads.get(t);
  }
  for(const newest of times.slice(-NEWEST_TRIES).reverse()){
    const grids=await Promise.all([newest,...lagsMs.map(l=>newest-l)].map(load));
    if(grids[0])return {time:newest,grids};
  }
  return null;
}
