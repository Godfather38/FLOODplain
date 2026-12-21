# 1-hour predictor: percent chance of closure in the next hour

> **Two angles, never mixed:** the **scorecard** is the 1–5 risk rating; the **1-hour predictor** is this percent chance of closure. The percent is not a score or a rating. [SCORING.md](SCORING.md) has the rule for agents and every state the tile can show.

The **Chance of closure, next hour** tile on each route card is the percent chance that the county reports one of the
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
is the chance at least one of the rest is reported Closed within the hour, treating the points as
separate (it overstates when they close together). A route without a matched county point uses the highest available mapped-crossing percent chance, labeled separately. Missing inputs mean unavailable, never 0%. An official closure still replaces the figure.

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
