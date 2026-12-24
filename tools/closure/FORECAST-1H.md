# One-hour forecast inputs

This experiment keeps the target as a county Closed report in (t, t + 60 minutes] at a point open at t. The live risk scale, app, frozen HTML demo and production model are unchanged.

## What runs now

From the project root with Node 22 or later, pass a local snapshot of the live-model branch and the exact forecast issue hour in UTC. For example, this check used live-model commit 4df4aca773c466b472d2ab3d1c3213417ed434b7 at the first hour after issuance. The live branch can rotate, so preserve raw snapshots separately if running replays.

```sh
node --test tools/closure/forecast_inputs.test.mjs
node tools/closure/forecast_inputs.mjs /path/to/live-model 2026-12-24T05:00:00Z
```

- The reader checks run IDs, coarse file checksums, issue times and forecast coverage. For each route member it integrates HRRR over the exact next hour at the nearest in-domain grid cell. Missing coverage stays null. A forecast for the crossing alone can miss rain falling upstream.
- It screens the nearest same-route 100 m road cell within 100 m of each point for road and ground height and modeled water. Distance is an exploratory screen. A match requires review before use, particularly at bridges. Missing surfaces stay unknown.
- For each native route it reports peak road depth at t, +30 and +60 minutes separately. The maximum may move along the road between frames. A route peak cannot serve as a barricade depth.
- The snapshot yielded 8 routes with three complete samples. Of 25 distinct barricades in 33 route memberships, 16 were inside the rain grid and 3 passed the coarse road-cell proximity screen. None of those 3 had a valid coarse surface at +60 minutes. These numbers describe this snapshot only.

## Model design for a historical replay

1. Retrieve the newest HRRR run actually available at each issue time. Extract next-hour rain near the point and across its upstream contributing area, plus soil moisture at the start of the window. Record cycle, lead, publication or receipt time and missing flags. If a source has no availability record, use a documented conservative latency and test that assumption. Never substitute later observed precipitation. NOAA archive: https://registry.opendata.aws/noaa-hrrr-pds/
2. Use HAND, terrain, road and bridge elevations to describe water pathways. Join to gauges on the contributing channel where possible. Current flow, rise, prior rain and current water describe accumulated exposure. Model volumetric soil water separately from terrain and infiltration parameters. A soil saturation fraction requires a suitable saturated water content reference.
3. Keep both learned branches. Local storm runoff and lagged upstream or background conditions can both result in a report. A dry forecast must not zero a rising-wash prediction. Treat branch assignments as latent until independently validated.
4. Learn county reporting from historical status transitions. Use current point caution, time since caution, and recent nearby changes as of t. Avoid unadjusted site counts. In a stack, generate old-tree predictions on seasons excluded from the tree fit, then train a correction for genuinely new information. Do not multiply correlated probabilities. Nested season splits are needed when estimating development performance of the stack.
5. Backtest both models on common available rows, then evaluate the full sample with fallback to the baseline where inputs are missing. Record coverage, misses and false point-days by season. Limit route inputs to route evaluation. Retain a fresh prospective test before operational use.

The historical closure-data branch contains MRMS observations, not the archived as-issued SFINCS or HRRR forecasts required for that replay. The forecast adapter exports candidates, not trained probabilities.

## Prior rain experiment

With the data from [TINY-1H.md](TINY-1H.md), run `python tools/closure/wetness_probe.py`. This reuses the original season folds, sampling and likelihood. It adds log-scaled 72-hour rain ending at local midnight and a missing flag to the storm gate. The solver has more memory and a higher iteration cap to reach convergence. This daily observation is a wetness proxy, not measured soil saturation or forecast rainfall. Its archive timestamp may precede actual delivery, especially at midnight. This is exploratory reuse of the same test years.

| County metric | Original tiny | With prior rain |
|---|---:|---:|
| Timely hits of 365 reports | 238 | 244 |
| False warning point-days | 8,492 | 8,773 |
| Average precision | 1.820% | 1.692% |
| Hits in the highest-scoring 5,000 point-days | 186 | 192 |
| Hits in the highest-scoring 1,000 point-days | 61 | 57 |

At separately calibrated thresholds the model gained six hits for 281 more false point-days. In the retrospective budget comparison, the result depends on how many warnings are allowed. Keep the original baseline for now. See [the full results](wetness_probe.json).
