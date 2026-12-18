// Which county barricade points each app route uses, by the same rule the app applies to the
// closure model (public/closure-predictor.js routeClosureModel). evaluate.py reads this to score
// the model per route, the way a driver sees it.
//     node tools/closure/route_points.mjs > tools/closure/data/route-points.json
import fs from 'node:fs';
import { barricadesOnRoute } from '../../public/logic.js';
import { FAILURE_POINTS, CLOSURE_RADIUS_M } from '../../public/config.js';
import { CLOSURE_TREE_MODEL as model } from '../../public/closure-tree-model.js';

const here = new URL('.', import.meta.url);
const routes = JSON.parse(fs.readFileSync(new URL('../../public/data/routes.geojson', here))).features;
const points = JSON.parse(fs.readFileSync(new URL('data/closures.json', here))).filter((c) => Number.isFinite(c.lat) && Number.isFinite(c.lon));
const [w, s, e, n] = model.box;
const inBox = (c) => c.lon >= w && c.lon <= e && c.lat >= s && c.lat <= n;
const m = (a, b) => Math.hypot((a.lon - b.lon) * 94000, (a.lat - b.lat) * 110574);
const out = {};
for (const f of routes) {
  const id = f.properties.id;
  const own = new Set(barricadesOnRoute(f, points, { anyStatus: true }));
  for (const fp of FAILURE_POINTS) if (fp.routes?.includes(id)) for (const c of points) if (m(fp, c) <= CLOSURE_RADIUS_M) own.add(c);
  const ids = [...own].filter(inBox).map((c) => c.id);
  if (ids.length) out[id] = ids;
}
process.stdout.write(JSON.stringify(out, null, 1) + '\n');
