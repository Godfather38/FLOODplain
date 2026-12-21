# The two numbers on a route card

Every route card shows two things side by side. They come from different models and never stand in for each other.

| | **Live risk** (1–5 badge) | **Closure in 1 hour** (percent) |
| --- | --- | --- |
| Question it answers | How risky is this road right now, at the latest check? Not a promise that it is passable. | What is the chance the county reports a barricade point on this route Closed within the next 60 minutes? |
| Model | The rating rules in `public/logic.js`: closures, gauges, rain, wash flow, HAND and the SFINCS road forecast where it covers the route. | The one-hour closure predictor: boosted trees in `public/closure-tree-model.js`, scored by `public/closure-predictor.js`. |
| Inputs | County closures and barricades, TransView, USGS gauges, county rain and stream sensors, weather alerts, SFINCS water over the road. | NOAA MRMS radar rain (last 1 h and 3 h), NOAA FLASH streamflow and rain over flash-flood guidance, the two nearest USGS gauges, the county list, and the month. It does not use SFINCS, HAND or the 1–5 rating. |
| Shows | 1 to 5, or No data. | A percentage, Closed, Loading, or Unavailable with its reason. Missing inputs are never shown as 0%. |
| Changes routing, alerts or texts? | Yes. | No. |

There is no predicted 1–5 rating for the next hour. The tile is the closure percentage only.

## What the "Closure in 1 hour" tile can say

| Tile | When |
| --- | --- |
| **NN%**, ML estimate | Fresh NOAA files and at least one county barricade point on the route to score. The route figure is the chance at least one of its points closes. |
| **NN%** (or a range), Highest crossing score | Fresh NOAA files, no county point on the route, but its mapped crossings could be scored. A range means the caution input was unknown, so both values were scored. |
| **Closed**, Official report | The county reports a closure on the route. The model is not shown over it. |
| **Loading**, Reading NOAA radar | The page hasn't read the NOAA files yet: the first seconds after opening, and briefly after a refresh once the last files pass 30 minutes. |
| **Unavailable**, NOAA radar files did not load | The NOAA archive didn't answer or a file couldn't be read. |
| **Unavailable**, NOAA radar over 30 min old | The newest files are more than 30 minutes old. |
| **Unavailable**, Nothing on this route to score | Fresh files, but no county point and no mapped crossing on the route inside the model's area. |

The tile refreshes with every check (every 5 minutes) and redraws itself when its radar passes 30 minutes old.

## Not the same as the SFINCS line

Under each route the card may also say "SFINCS forecast: …" or "Model prediction unavailable: …". That line is the SFINCS road flood forecast (`public/road-forecast.js`), which feeds the 1–5 Live risk. It is unrelated to the closure percentage. [SFINCS-ROUTE-PREDICTION.md](SFINCS-ROUTE-PREDICTION.md) covers it.

Details of the closure model, its inputs, training and scores: [CLOSURE-PREDICTOR.md](CLOSURE-PREDICTOR.md).
