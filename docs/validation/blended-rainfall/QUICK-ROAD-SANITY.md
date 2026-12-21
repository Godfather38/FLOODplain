# Requested quick road-risk replay

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](../../SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

Ran once using the original session 6b1d9608-baf0-83ea-925a-56e315abb1bb first-turn commands as the reference. Recovered the scoring operation from test.mjs/compare.mjs/before.mjs; remote temporary scripts were not present locally. Used c1348bb35d3820b4486b37d6d4c2f30ed7768c57 public/logic.js and config.js. Those two files have no diff against b847914. MRMS RadarOnly_QPE_01H was sampled at the same nine ALERT fixture gauge locations; 1/3/6-hour sums and thresholds are unchanged. Reused cached archives where present; downloaded only missing fixtures. Closures, warnings and flows were withheld. No SFINCS run was started.

Scores are out of five; each pair is one hour before / event hour.

| NOAA event | Road | Original rules | b847914 unchanged rules | New end-to-end |
|---|---|---|---|---|
| 718272, Aug 2 2017 | Brawley | 5 / 5 | 5 / 5 | Unavailable |
| 718399, Aug 13 2017 | Sandario/Emigh | 1 / 5 | 1 / 5 | Unavailable |
| 981231, Aug 12 2021 | Kinney/Javelina | 2 / 5 | 2 / 5 | Unavailable |
| 982491, Aug 17 2021 | Brawley | 4 / 5 | 4 / 5 | Unavailable |
| 1053904, Aug 19 2022 | Ina/Sandario | 1 / 5 | 1 / 5 | Unavailable |

This reproduces the earlier rainfall-rule sanity check: 2/5 at caution or higher before the event, 5/5 at the event hour. The windows use the last full UTC hour at or before the reported event start, exactly as before; they are not exact closure timestamps. Archive publication delays were not reconstructed by this old quick check. These are historical rain-based risk scores, not a validated forecast or road-depth accuracy estimate. Unchanged-rule improvement is zero; new pipeline improvement is unknown.

Completed new coarse A/B/C outputs exist for events 982491 and 1053904 but have zero mapped road cells within 200 m of the requested locations. This is missing coverage, not a dry-road prediction. No completed new end-to-end result exists for the other three events. No false-positive rate or reopening accuracy is established.

## Canceled long batch

Stopped replay controller processes 30860, 28424, 41012 and 3336 (sessions 74225 and 4562) before stopping containers ecc0975543a1 and da6144f59f65. Verification returned no replay_rainfall_experiment.py processes and no running Docker containers. Only A directories existed; B/C had not started. Existing source, live results, cached inputs and partial native outputs were preserved. The historical batch is canceled and must not be resumed without a new request.
