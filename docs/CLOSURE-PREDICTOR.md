# 1-hour predictor: upstream half · January 1, 2027

The **1-hour predictor** is the percent chance of a county Closed report in the next hour. It is not the 1–5 **scorecard**, and nothing here changes the scorecard, texts or alerts.

The percent is now an even blend of two halves: [the 47-coefficient model](../public/storm-model.js) the phone works out, described below and unchanged, and an upstream half worked out by [live.py](../tools/closure/upstream/live.py) about every ten minutes. If the upstream half is missing or over 30 minutes old, the 47-coefficient model stands alone.

## Why

Over 2021–26 the 47-coefficient model mostly missed the first report of a storm, and closures after rain had stopped at the crossing. It sees rain at the crossing, not on the land that drains to it.

## What the upstream half reads

- Radar rain over each crossing's own drainage area (30 m terrain, flow routed downhill), and when that water arrives at 1 and 2.5 m/s.
- The last hour of rain in 15-minute steps, carried forward an hour by the storm's own movement.
- National Weather Service flash flood warnings in force, and FLASH's hydrophobic and rain-rarity products.
- County reports of the last 24 hours nearby, and how often each place closed per day of heavy rain.

It is a set of boosted trees trained on 2021–24 county records: closures, plus cautions as a second label. The approach follows [Morales and others, NHESS 2026](https://nhess.copernicus.org/articles/26/3943/2026/), who forecast hourly flood emergency calls with boosted trees and beat the official warnings where calls are frequent. Tree settings are from [Pillosu and others, 2026](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-1591/). They were not tuned here.

## Result

Scored with the NOAA benchmark: 286 Metro closures at 367 barricades, 2025–26. The blend was picked on 2021–24 with each season held out, frozen, then run once.

| Alarm level set on 2021–24 to the volume of Weather Service warnings | Caught | False-alarm days |
|---|---:|---:|
| With the upstream half | 208 | 2,775 |
| 47 coefficients alone | 206 | 3,125 |
| Weather Service flash flood warnings | 131 | 3,322 |
| Best FLASH product (SAC-SMA) | 99 | 1,723 |

At the same number of flagged barricade-days: 220 against the warnings' 131 (95% range of the gain over storm weeks, 28 to 160), and 208 against 193 for the 47 coefficients alone (2 to 31). Giving the 47 coefficients the same six extra minutes of county reports does not close that gap.

**Limits**

- These storms were used to judge earlier versions, and the 47-coefficient model's misses on them were looked at before this was designed. The clean test is the 2027 monsoon.
- It is no better at the first report of a storm: 27 of 69, against 30 for the 47 coefficients and 28 for the warnings.
- On the app's own routes it caught 6 of 10, the same as before. Ten closures are too few to tell versions apart.
- The gain needs fresh numbers. In the same replay, an hour-old upstream half did no better than the 47 coefficients alone.
- The replay scored county barricades. Percents at mapped crossings and city pins are still experimental.

The Metro detour cutoff is unchanged. At that cutoff the blend flagged 12,789 Metro barricade-hours in 2025–26 instead of 16,272, and caught 222 closures instead of 217.

# 1-hour predictor · December 24, 2026

The route and crossing percentages now use [the frozen 47-coefficient model](../public/storm-model.js). It estimates a county Closed report in the next hour. The independent 1–5 scorecard, routing, notifications and SFINCS calculations are unchanged. A county closure overrides the percentage. An unavailable estimate gives no assurance of road conditions.

## Same warning budget

We replayed 2,833,834 eligible point-hours across 247 sampled dates in 2025–26. The models learned from 2021–24. The previous predictor was refit to keep test years out of training. FLASH CREST is the raw local streamflow ranking. It is one product, not an evaluation of the whole NOAA warning system.

| Flagged barricade-days | New predictor | Previous trees | FLASH CREST |
|---:|---:|---:|---:|
| 1,000 | 98 | 39 | 39.0 |
| 5,000 | 260 | 177 | 136.5 |
| 10,000 | 309 | 264 | 194.0 |

Each column counts hits among 365 eligible reports. One barricade on one Arizona date counts once toward the budget. A hit requires a flag in the immediately preceding issue hour. The replay allocates fractional credit at tied cutoffs. Selecting a fixed number of days after seeing the distribution is a ranking exercise. The app displays probabilities and never turns this budget into a warning threshold.

At 10,000, misses fell from 101 to 56 (44.6%). Of those 10,000 flagged days, 9,667 had no eligible closure at that location. Other flagged days can still miss the correct hour. These seasons were used in earlier research. The sample includes July through September plus dates around county changes. It cannot estimate year-round alert volume. The separate local route check flagged 3 of 5 positive route-hours with 55 false route-days and predicted about 16 positive route-hours. Nearby closures coincide, so combining points as independent overstated the route percentage. See the next section for the rule that replaced it.

## Route percent: one storm is counted once

The 1-hour predictor gives each barricade point its own percent chance. A route's percent is the chance that at least one of its points closes. Until this change the points were combined as if they closed separately, but neighbours close together in the same storm, so the route percent ran high. Now the highest point counts in full and the other points add 0.4 of what separate points would (`combineRoutePoints` in `public/closure-predictor.js`). The point model is unchanged, and so are the crossing percents and the Metro detour cutoff.

The 0.4 was picked on 2021–24 only, from held-out seasons, then checked on 2025–26:

| Locked 2025–26 seasons | Closure hours reported | Expected, old rule | Expected, new rule |
|---|---:|---:|---:|
| The app's six routes with county points | 5 | 16.2 | 10.1 |
| Every group of 6 nearest points | 339 | 557 | 373 |
| Every group of 8 nearest points | 427 | 722 | 458 |
| Every group of 10 nearest points | 503 | 893 | 549 |

The log likelihood improved in all four rows, and its 95% range over resampled weeks stays above zero in each. The Brier score improved on the routes (0.000160 against 0.000166) and was 0.3 to 0.5% worse on the nearest-point groups, because in the heaviest hours the old, higher percents were closer. With a cutoff set on 2021–24, both rules flag the same 3 of 5 route closure hours. So this corrects the size of the route percent and does not find more closures. Five route closures is still a small sample, and the percent still runs about twice too high there.

Repeat it with `python tools/closure/route_chance.py <research checkout>/tools/closure`. Results: [route_chance.json](../tools/closure/route_chance.json).

## The expanded model was tested and is not shipped

`experiment/storm-release-1h` holds a frozen 65-weight version that adds HRRR rain, soil moisture, 30 county rain gauges and 9 more river gauges. Its locked comparison had no saved result, so it was rerun from the frozen `release/model.json` on January 1, 2027, with no refitting. It does not beat the live 47-weight model:

| January 8, 2025 to October 7, 2026, 297 closures | Live 47 weights | Expanded 65 weights |
|---|---:|---:|
| Caught at 1,000 flagged barricade-days | 94 | 82 |
| Caught at 5,000 | 223 | 209 |
| Caught at 10,000 | 255 | 256 |
| Average precision | 3.17% | 3.80% |
| Brier score, lower is better | 0.0001151 | 0.0001151 |

At 10,000 the difference is 1 closure, with a 95% range of −7 to +10 over resampled weeks. Averaging the two models caught 257 there, also within noise. Every closure season on record has now been used for choosing or checking, so more inputs or retuning on 2021–26 can't show a real gain. The next fair test is closures reported after December 24, 2026, when the live weights were frozen.

[Benchmark details and code](https://github.com/Godfather38/FLOODplain/blob/f16bcd3ee4634dc62ef35889e0e04dfa1c009b4c/tools/closure/STORM-1H.md) · [Recorded results](https://github.com/Godfather38/FLOODplain/blob/f16bcd3ee4634dc62ef35889e0e04dfa1c009b4c/tools/closure/storm_results.json)

## Persistent weather history

- The [archive job](../.github/workflows/closure-weather.yml) updates the dedicated closure-weather branch hourly and on radar or map job completion. The seed covers 97 consecutive hours ending 2026-12-24 20 UTC at 526 county sites and 23 mapped crossings. Hourly NOAA MRMS radar rain and FLASH CREST each update a running total as current value plus 0.84 times the previous total. The last six checkpoints carry the earlier history forward. The 72-hour rainfall product is sampled separately at Arizona midnight.
- The [browser](../public/storm-live.js) caches measurements locally, loads newer shared history when needed and can fill up to 12 missing hours directly from NOAA. It interpolates the older totals between hourly boundaries and adds the two newest scans at one-hour spacing. At exact hours this matches the training recurrence. A missing midnight file can be marked unknown for two hours. Missing archive coverage, stale radar or missing county history makes the estimate unavailable.
- Archived county records are extended through the public ArcGIS change log. A report becomes usable only after both entry and effective time. Prior counts omit the newest seven full days. Historical site terrain uses [Mapzen Skadi tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Terrain describes the surrounding landscape, not surveyed road height. Mapped crossings without a matched county point have no prior counts of their own. Their caution range is exploratory.
- The model is frozen. No automatic learning, online threshold tuning or official warning actions occur. Previous tree weights remain for the regression tests. To verify a checkpoint, run `node tools/storm-history.mjs history.json` on a local copy. A failed download leaves the original checkpoint intact.

## Previous release notes through December 18

The remaining sections document the earlier predictor and its historical tests.

### Earlier tree predictor

> **Two angles, never mixed:** the **scorecard** is the 1–5 risk rating; the **1-hour predictor** is this percent chance of closure. The percent is not a score or a rating. [SCORING.md](SCORING.md) has the rule for agents and every state the tile can show.

The **Closure in 1 hour** tile on each route card is the percent chance that the county reports one of the
route's barricade points Closed within the next 60 minutes. Since December 17, 2026 it comes from
boosted trees (`public/closure-tree-model.js`, 171 trees, 57 KB) trained on every county barricade
report from 2021 through 2026, and computed in the browser by `public/closure-predictor.js`. The earlier
gauge-only logistic model (`closure-status-model.js`, fit on 69 hand-picked reports) is kept for
reference and is not shown.

It does not read SFINCS, HAND or the scorecard, and it never changes routing, the rating, texts
or alerts. Until the NOAA files have loaded the tile reads **Loading**; when it can't compute a percent it
reads **Unavailable** with the reason, never 0%.

## What it reads

For each county barricade point the route uses (on the route's own road, any status, or within
the radius a crossing reads), inside the box the app queries:

- Radar-only rain, last hour and last three hours, most in the 3x3 km around the point
  (NOAA MRMS `RadarOnly_QPE_01H`, posted about 3 minutes after each 2-minute step).
- NOAA FLASH CREST max unit streamflow now and its change over the hour, and FLASH rain over
  flash flood guidance (`FLASH_CREST_MAXUNITSTREAMFLOW`, `FLASH_QPE_FFG01H`).
- The two nearest USGS gauges: highest flow and highest rise of the pair (same rules as before).
- The county list: is this point at Proceed with Caution, and how many other points in the box
  are Closed or at Caution.
- Monsoon months (June to October).

The browser reads the MRMS files straight from NOAA's public archive (`public/mrms.js` unpacks
the PNG-packed GRIB2 rows for the box only). Points already Closed are left out; the route figure
is the chance at least one of the rest is reported Closed within the hour, with
neighbouring points sharing most of one storm's chance (see the route percent section above). A route without a matched county point uses the highest available mapped-crossing percent chance, labeled separately. Missing inputs mean unavailable, never 0%. An official closure still replaces the figure.

## Mapped crossing coverage

Every configured crossing gets a percent chance at its existing coordinates using the same model and fresh
radar. A current nearby county notice supplies the caution input when it exists. If there is no
matched notice, both caution inputs are evaluated and the spread is displayed; it is not assumed
that the crossing is open. Unknown or stale radar and an unavailable county list still result in
no percent chance. Current official closures take precedence. On routes with no matched county barricade,
the route screen shows the highest of its individual crossing percent chances, not a new
route-wide probability. Existing county-based route percent chances keep their original calculation.

Percent chances at unlisted crossings are experimental; the historical results below do not validate that
extension. This output does not change ratings, routing, alerts, official closures, or SFINCS.

## How it tested (tools/closure, locked 2025 and 2026 seasons)

Trained on 2021 to 2024, tested once on 2025 and 2026 (365 closures within the hour). Alarm level
set to catch half the closures in the build seasons:

| Model | Closures caught | Warned point-days with a closure |
|---|---|---|
| Boosted trees, app inputs (this model) | 254 (70%) | 1 in 35 |
| FLASH CREST flow alone | 250 (68%) | 1 in 64 |
| Earlier gauge-only model | 184 (50%) | 1 in 82 |
| Rain over 3 hours alone | 231 (63%) | 1 in 40 |

Ranking skill (ROC AUC) 0.974 county-wide, 0.962 in the metro box.

## Limits

- Only 5 closure-hours fell on the app's own routes in 2025 and 2026 (4 route-days), too few to
  rank models route by route. The model caught all 5; so did FLASH alone, with fewer alarm days.
- Closures are rare, so most came while the percent chance was under 1%. On the routes, percent
  chances of 1 to 5% were followed by a closure about 0.5% of the time, and above 5% (30
  route-hours) never were. The percent overstates; a rise matters more than its size.
- Training assumes each file and gauge reading is in hand at its own timestamp. Live, the newest
  radar file at the time of the check is used, which is close to but not the same lag.
- County statuses in training are flood events only; the live list may include other closures.
- The percent chance does not change the scorecard, navigation, official status, SFINCS, HAND, texts
  or alerts.

Retrain: `python tools/closure/train_app_model.py` (after the data steps in tools/closure/README.md).
Tests: `test/closure-predictor.test.js` (tree walk matches scikit-learn, inputs, route figure,
official-closure precedence, unavailable never 0%) and `test/mrms.test.js` (GRIB2 decoding).
