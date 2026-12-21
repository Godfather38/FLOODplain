# Live road risk and the one-hour closure predictor

These are two different outputs. Do not use one as a fallback for the other.

| Output | Meaning | Inputs | Display |
| --- | --- | --- | --- |
| Live road risk | What the app rates this road or route at the latest check. Not a promise that it is passable. | Water-depth evidence, including the existing SFINCS/HAND rules where applicable; county closure and barricade reports; weather, rainfall and river/gauge evidence. | The existing **1–5** rating. Keep the current rules, thresholds, source handling, route ranking and official-closure behavior unchanged. |
| One-hour closure predictor | Estimated chance that a road crossing is reported closed within the next 60 minutes. It is not a 1–5 score, water depth, a reopening estimate, or a safety clearance. | The lightweight trained model's own features: NOAA MRMS radar rain and FLASH, available river gauges, county barricade context and season. It does not need SFINCS or HAND to score. | **Percent chance of closure**. If only mapped crossing estimates are available, label the highest crossing score as such; do not pass it off as a calibrated route probability. Missing inputs mean unavailable, never 0%. Official closure reports remain official reports. |

There is **no predicted 1–5 rating** in the one-hour closure tile. We cannot forecast each live risk criterion for that time. SFINCS can still forecast water depth by hour, and radar can still project rain; those layers and the existing live rating remain separate. Historical documents may describe the old projected 1–5 experiment; that is not the current UI or the ML model.

Implementation: `public/closure-predictor.js` defines the lightweight ML output and `public/app.js` displays it next to, not in place of, the existing live risk score. Neither model percentage nor missing percentage changes routing, official status, alert thresholds or the live 1–5 rating.
