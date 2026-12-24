# One-hour county closure challenger

**At 10,000 warned barricade-days the challenger caught 309 of 365 reports, compared with 264 for the app trees.** This is an offline experiment on the same 2025–26 benchmark used in earlier development. The live app, warnings, and 1–5 rating have not changed. No historical SFINCS runs are required.

[Model](storm_model.json) · [JavaScript scorer](storm_predict.mjs) · [Metrics](storm_results.json) · [Python training](storm_1h.py) · [Feature preparation](storm_inputs.py)

## What improved

A hit requires a warning in the hour immediately preceding a county Closed report at an open or caution point. A point-day is one barricade on one Arizona date, however many times it gets a warning. A false point-day has no positive issue hour on that date. A late warning does not count as a hit even if the day is excluded from false days.

| Retrospective budget | FLASH CREST | App tree refit | Challenger |
|---|---:|---:|---:|
| 1,000 point-days | 39.0 | 39 | 98 |
| 5,000 point-days | 136.5 | 177 | 260 |
| 10,000 point-days | 194.0 | 264 | 309 |

This ranking diagnostic finds a cutoff using the test score distribution, with fractional credit for ties at the boundary. It cannot set a live warning threshold. At 10,000, recall rose from 72.3% to 84.7%, a gain of 12.3 percentage points before rounding. Including all boundary ties, the challenger caught 54 reports the trees missed and lost 9 that the trees caught. Resampling 20 seven-day blocks containing reports, with thresholds fixed, yields an approximate 95% interval of +21 to +70 hits. That sensitivity check does not model future storms or uncertainty in the cutoffs.

| Decision rule fixed from 2021–24 | Hits | False point-days |
|---|---:|---:|
| FLASH at its own median positive score | 250 | 16,453 |
| Trees at their own median positive score | 268 | 10,207 |
| Challenger at its own median positive score | 263 | 4,771 |
| Challenger at the same probability cutoff as the trees | 310 | 10,490 |

The shared cutoff is 0.097407% in the research benchmark. It is not an operational alert setting. At their separate cutoffs the challenger misses five more reports but reduces false point-days by 53%. The original repository table reports 254 versus 250 for the trees and FLASH. This paired comparison follows [the tiny model experiment](TINY-1H.md), resetting the sampling seed per model and using identical rows. Shipped weights saw both test years, so the app algorithm is retrained on 2021–24.

| County metric | Trees | Challenger |
|---|---:|---:|
| Average precision | 1.214% | 2.847% |
| ROC AUC | 0.9741 | 0.9871 |
| Brier score, lower is better | 0.00012816 | 0.00012665 |
| Sum of probabilities, 365 observed | 252 | 351 |

The uncalibrated sum was 594. After seeing that overconfidence we fit the correction on 2021–24 out-of-fold predictions only. Future independent validation is needed. The model overestimates 2025 (92 expected, 67 observed) and underestimates 2026 (258 expected, 298 observed). On the app's actual routes, 3 of 5 positive route-hours were caught versus 1 of 5 for the refit, with separate route thresholds. Five events cannot establish route performance. The independence-based route aggregation still overpredicts (16.25 expected vs 5 observed).

## How it works

- **Rain forecast.** The learned radar nowcast estimates the next hour's nearby MRMS accumulation in mm using current rain, previous rain, and distance-weighted regional rain. The 151-state table is trained on consecutive hours only. Each training season gets rain estimates from the other training seasons. No future observed rainfall is supplied as a closure feature. This version uses neither HRRR nor a hydraulic replay.
- **Storm exposure.** Seventeen gate coefficients combine forecast and recent rain with FLASH flow, guidance, gauge flow and rise, and decaying stores for rain and CREST. Stores reset at archive gaps. Local-midnight 72-hour rain is a proxy for prior wetness. It does not directly measure soil saturation.
- **County response.** Two 15-coefficient branches use caution age, local and county report bursts, nearby statuses, time, season, terrain and previous closure/caution days. The branches represent lower and higher storm signals, not measured depth. Report features wait until both effective and entry times. Prior counts exclude the most recent seven full days. Counts update as earlier reports become known during testing. Validation-year counts are removed from later training seasons.
- **Probability.** The gate blends the two response probabilities. An eight-bin monotone curve maps raw scores to observed frequencies on development folds. Very high outputs are compressed near 3.8% at a point. The model has 47 fitted coefficients in addition to its rain table and calibration curve. The app trees are an independent comparator.
- **Terrain.** Four [Mapzen Skadi tiles](https://www.mapzen.com/blog/terrain-tile-service/) from Amazon's public terrain archive supply approximate elevation, relief and relative valley position. [Source credits and licensing](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). These are coarse landscape predictors, not surveyed road heights. Raw tiles are not redistributed.

## Run

Use [the existing data instructions](TINY-1H.md#reproduce-from-the-repository-root) to put the 21 MRMS archives into tools/closure/data and install the same Python packages. From tools/closure run the following.

```sh
python -m unittest test_storm test_tiny_1h
python storm_bench.py
python storm_replay.py 2026-09-14T19:00 > hour.json
```

The tests use Node and the committed model. The benchmark or replay downloads about 36 MiB of checksummed terrain once into data/skadi. The benchmark writes storm_model.json and storm_results.json. The replay uses the saved weights, accepts an Arizona hour, and returns open points ranked by probability. The example was chosen to exercise a busy hour and is not an independent evaluation.

To score the first prepared example in Node, run this from the same directory after replay.

```sh
node --input-type=module <<'JS'
import fs from 'node:fs';
import {predictStorm} from './storm_predict.mjs';
const read = name => JSON.parse(fs.readFileSync(name, 'utf8'));
console.log(predictStorm(read('storm_model.json'), read('hour.json')[0].inputs));
JS
```

The scorer consumes the prepared inputs only. Gauge fields already contain log1p transforms. The replay's reportWithinHour field is an outcome for evaluation only. A production feed must provide the broader spatial radar and county context, accumulation history and freshness checks, which the existing limited app box does not supply.

All results use the repository's sampled calendar and event-time label convention. Radar and gauges are assumed available at their timestamps. Actual publication delays can reduce lead time. The archive includes storm-related dates and July–September, not all hours year-round. These findings support shadow testing only.
