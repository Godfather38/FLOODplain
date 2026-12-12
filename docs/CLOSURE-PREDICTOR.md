# One-hour closure model on route cards

The home recommendation and route detail cards display the selected 0.140-Brier pilot using the app's existing USGS readings. No extra API request or training occurs. Its exact saved weights are in public/closure-status-model.js.

The raw-series feature adapter matches training: the most recent valid flow and its change from a reading at least one hour earlier, with the original two-hour tolerances. The existing app trend uses a different regression; it is intentionally not reused as the model feature. Missing rise, future readings, or stale observations do not become zero.

The percentage is explicitly a model estimate. Details identify its experimental reported-status target and explain that it is not a calibrated whole-route probability. It does not predict any new closure throughout a day. Today therefore displays unavailable. The screenshot's 10% and 50% are not hardcoded.

County or regional official closure checks suppress the estimate and retain the existing closure report. Model output does not alter route ratings, navigation, official status, SFINCS, HAND, texts or alerts.

Selected pilot: 46 training records and 23 later held-out records; Brier 0.13999087597280133 versus training-rate baseline 0.25; 6/9 Closed reports detected and 0/14 Open reports falsely flagged at 0.5. The sample is report-selected and historical publication latency is unrecorded. These are development results, not an operational calibration claim.

Focused verification uses the existing node:test runner: saved held-out score parity, future/stale/missing data, and official-closure precedence.
