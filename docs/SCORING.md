# Scorecard and 1-hour predictor: two angles, never mixed

Every route card shows two things side by side. They answer different questions, come from different code and never stand in for each other.

| | **Scorecard** | **1-hour predictor** |
| --- | --- | --- |
| What it is | A 1–5 risk **rating** for the road right now, at the latest check. Not a promise that it is passable. | A **percent chance** that the county reports a barricade point on this route Closed within the next 60 minutes. A probability, not a score and not a rating. |
| Label on the card | **Live risk** (1–5) | **Closure in 1 hour** (percent chance) |
| Markup | `data-angle="scorecard"` | `data-angle="one-hour-predictor"` |
| Code | `public/logic.js` (`riskScore`, `routeScore`, `rateRoutes`) | `public/closure-predictor.js` (model in `public/storm-model.js`) |
| Inputs | County closures and barricades, TransView, USGS gauges, county rain and stream sensors, weather alerts, HAND, SFINCS water over the road. | NOAA MRMS radar rain (last 1 h and 3 h), NOAA FLASH streamflow and rain over flash-flood guidance, the two nearest USGS gauges, the county list, terrain, accumulated weather and county reporting history. It does not use SFINCS, HAND or the scorecard. |
| Output | 1 to 5, or No data. | A percent, a percent range, Closed, Loading, or Unavailable with its reason. Missing inputs are never shown as 0%. |
| Changes routing, alerts or texts? | Yes. | Only the Metro drive planner checks the forecast separately to select detours. No change to standard routes, alerts or texts. |

## Rule for every agent and contributor

- Call the 1–5 rating the **scorecard**. Call the percent the **1-hour predictor** or the **percent chance of closure**. Never call the percent a score, a rating or a risk level, and never call the scorecard a prediction or a chance.
- Label every piece of code, markup, log line and doc that touches either one with which one it is (`SCORECARD` / `1-HOUR PREDICTOR` in comments, `data-angle` in markup).
- Neither one is a fallback, input or substitute for the other. There is no predicted 1–5 rating for the next hour.

## What the "Closure in 1 hour" tile can say

| Tile | When |
| --- | --- |
| **NN%**, Percent chance | Fresh NOAA files and at least one county barricade point on the route. It is the chance that at least one of the route's points is reported Closed within the hour. |
| **NN%** (or a range), Highest crossing | Fresh NOAA files, no county point on the route, but its mapped crossings could be run. A range means the caution input was unknown, so both values were run. |
| **Closed**, Official report | The county reports a closure on the route. No percent chance is shown over it. |
| **Loading**, Reading radar | The page hasn't read the NOAA files yet: the first seconds after opening, and briefly after a refresh once the last files pass 30 minutes. |
| **Unavailable**, Radar not loaded | The NOAA archive didn't answer or a file couldn't be read. |
| **Unavailable**, Radar too old | The newest files are more than 30 minutes old. |
| **Unavailable**, Nothing to predict | Fresh files, but no county point and no mapped crossing on the route inside the model's area. |

The tile refreshes with every check (every 5 minutes) and redraws itself when its radar passes 30 minutes old.

## Not the same as the SFINCS line

Under each route the card may also say "SFINCS forecast: …" or "Model prediction unavailable: …". That line is the SFINCS road flood forecast (`public/road-forecast.js`). It feeds the scorecard, not the 1-hour predictor. [SFINCS-ROUTE-PREDICTION.md](SFINCS-ROUTE-PREDICTION.md) covers it.

Details of the 1-hour predictor, its inputs, training and test results: [CLOSURE-PREDICTOR.md](CLOSURE-PREDICTOR.md).

## The tile's look stays as it is

The 1-hour predictor tile keeps its original look: the label "Closure in 1 hour", the value in bold, and a short note under it, beside the "Live risk" badge. Fix what it reads, never restyle or relabel it unless the owner asks. Never put "ML" in any text the public sees.
