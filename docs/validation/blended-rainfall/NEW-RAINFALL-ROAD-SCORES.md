# Single new-rainfall road-score comparison

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](../../SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

Ran once in 53.1 seconds for rainfall processing, plus 0.1 seconds for scoring. No SFINCS run, tuning, production change, or canceled job restart.

The single changed input is rainfall. This uses the actual b847914 local_motion and extrapolate functions. It tests the radar component only, not the HRRR blend, county correction, or hydraulic output. Road thresholds and crossings are unchanged. Closure reports, weather warnings and flow readings are withheld.

Pairs below mean one hour before / event hour. A dash means unavailable, not dry.

| NOAA event | Location | Screenshot scores | New radar-rain scores | Gauge coverage before / at |
|---|---|---|---|---|
| 718272, Aug 2 2017 | Brawley | 5 / 5 | 5 / 5 | 3/3 / 3/3 |
| 718399, Aug 13 2017 | Sandario/Emigh | 1 / 5 | — / 3 | 0/3 / 3/3 |
| 981231, Aug 12 2021 | Kinney/Javelina | 2 / 5 | 5 / 5 | 3/3 / 3/3 |
| 982491, Aug 17 2021 | Brawley | 4 / 5 | 4 / 5 | 3/3 / 3/3 |
| 1053904, Aug 19 2022 | Ina/Sandario | 1 / 5 | 1 / 5 | 3/3 / 3/3 |

At the same caution-or-higher threshold (score >=3):
- Before: old 2 catches and 3 misses; new 3 catches, 1 miss and 1 unavailable, across the same five incidents.
- At event: old and new both 5 catches and 0 misses.

The new radar signal adds an advance catch for Kinney. Ina/Sandario remains a miss. Sandario/Emigh has no valid tracked gauge forecast at the earlier issue time. At the event it rates 3 rather than 5. Do not count the unavailable forecast as a dry prediction or silently remove it from the five-event denominator.

## Input construction

Used the exact prior event hours: 2017-08-02 22:00, 2017-08-13 10:00, 2021-08-12 08:00, 2021-08-17 08:00 and 2022-08-19 20:00 UTC. Earlier issues are one hour before these times. These are rounded event hours, not exact road closure timestamps.

For each issue, the last scan is four minutes old. All scan archive Last-Modified timestamps and all older hourly QPE timestamps were checked to be no later than the issue. Existing cached scans were reused; missing scans were downloaded. The newest hourly QPE is not used because it arrives after the exact issue hour.

Observed rainfall for the most recent hour is estimated from eight available rate scans at eight-minute spacing, with trapezoid integration between scans. The final four minutes use the actual local radar extrapolator. Older hours use the same MRMS RadarOnly_QPE_01H gauge-location samples from the original replay. No county measurements are fabricated.

At the earlier issue, twelve five-minute forecast bins cover the next 60 minutes. The extrapolator includes the four-minute scan age. Future 1/3/6-hour rolling totals end at the target event hour: forecast hour alone; forecast plus two known past hours; forecast plus five known past hours. Past and future intervals do not overlap. At the event issue, rolling totals contain only past observations and the four-minute estimated tail. Gauges without finite tracked predictions throughout the required forecast are unavailable. Match confidence is not a calibrated probability. No HRRR fallback is used in this component check.

## What this proves

The new local radar rain signal can change practical road-risk scores and adds one advance catch in this selected sample. It does not prove overall prediction accuracy, road water depth, the complete blended pipeline, false-positive rate, or reopening accuracy. The old earlier score describes then-current rainfall; the new earlier score estimates the coming event hour. The comparison measures the proposed forecast capability against the screenshot baseline, not two identically structured forecast systems. The old screenshot replay also lacked archive publication-delay checks, which this new pass applies.

Machine-readable scores, rolling rainfall buckets, per-gauge coverage and archive receipt timestamps are in quick-road-sanity/new-rainfall-result.json and new-rainfall-inputs.json. The one-off invocation is retained in .rainfall-runs/quick-road-sanity; no test framework was added.
