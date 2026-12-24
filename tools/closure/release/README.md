# One-hour closure benchmark · 47-coefficient V1

The [frozen model](../storm_model.json) caught **314 of 365 eligible county closure reports (86.0%)** across 247 sampled Arizona dates in 2025 and 2026. It missed 51. The same cutoff raised flags on 11,873 barricade-days. On 11,536 of those days the barricade had no qualifying closure. These are simulated flags, never notifications sent to drivers.

[Full results](v1_all.json) · [Autumn results and misses](v1_benchmark.json) · [Earlier cutoff](v1_reference.json) · [Follow-up protocol](V1-PROTOCOL.md) · [Scoring code](../benchmark_v1_all.py)

| Period | Hits / eligible | Recall | Flagged days | False days |
|---|---:|---:|---:|---:|
| Earlier 223 sampled dates | 255 / 297 | 85.9% | 10,000 | 9,726 |
| Latest 24 sampled dates | 59 / 68 | 86.8% | 1,873 | 1,810 |
| Pooled rerun | 314 / 365 | 86.0% | 11,873 | 11,536 |

The pooled run scored 2,833,834 point-hours. It reproduced 54 of 67 in 2025 and 260 of 298 in 2026. A hit requires a warning at the correct point in the hour before a county Closed entry. A point-day counts a barricade once on an Arizona date. A flag at the wrong time can avoid counting as a false day while still missing the report. A county decision can occur minutes after the prediction. This metric does not establish 60 minutes of advance notice or measure flood depth.

## What was locked

The weights, rain lookup table and calibration are unchanged. The primary probability cutoff of 0.0008185309980277522 came from ranking 10,000 flagged point-days on the earlier 223 dates. It was carried forward unchanged. The [previous 309/365 result](../STORM-1H.md) used a budget of exactly 10,000 across the full sample. The extra five hits here came with 1,873 more flagged days. No new model improvement is implied.

The original development-only threshold caught 263/365 with 4,771 false days. The separate development volume-matched rule caught 315/365 with 11,685 false days. County average precision was 2.85%, Brier score 0.00012665 and total predicted reports 350.7. Shifting issuance to 15 minutes past the hour, removing newly closed points and using county posting times gave 306/361. That check cannot recover actual publication delays.

The saved route list covers six routes and 25 points. With the existing probability aggregation rule and the V1 development route cutoff, the model caught 3 of 5 positive route-hours and flagged 55 false route-days. It expected 16.25 positive route-hours. The only autumn route case was missed at Trico Road south of Trico Marana Road, reported closed at 04:09 MST on November 2. These results do not support a public rollout.

## Coverage and separation

Of 427 flood-related Closed entries during 2025–26, 36 were at points absent at the start of the hour, 17 were already closed and 9 repeated a point-hour. The remaining 365 were eligible. The [audit](v1_all.json) reconciles each year. Sampling includes July–September plus dates with flood status changes and preceding days. It does not cover every hour of the year.

The other 443 eligible cases in 2021–24 were used to develop V1. Their previously computed leave-one-year-out rankings had 1.65% average precision. They remain separate from the test set. Earlier research examined both test seasons. This is a historical replication. The autumn slice is now used for V1 evaluation. It was excluded from the expanded model's comparison. No 2020 or forward test scores were computed.

## Where the model missed

The preserved autumn file contains 576 hours across five groups of dates. Only two groups had eligible closures. V1 caught 51/56 in the October 29–November 5 group and 8/12 in the December 1–4 group. Its separate replay matched all 297,462 probabilities in the original archive exactly.

New data were joined after scoring. The frozen model took none of these extra measurements as inputs.

| Autumn conditions | Hits where present | Hits where absent |
|---|---:|---:|
| HRRR point forecast at least 0.25 mm in the next hour | 47/47 | 12/21 |
| One of three nearest added rain gauges at least 1 mm in the lagged hour | 46/47 | 13/21 |
| HRRR moisture availability at least 50% | 28/30 | 31/38 |

The nine misses came from just four issue hours. These small, correlated groups cannot establish causality. HRRR used the 00 UTC cycle for each Arizona date. Added rain and flow observations have a 15-minute lag. Sources include [HRRR Zarr](https://hrrrzarr.s3.amazonaws.com/), [Pima County ALERT](https://alertmap.rfcd.pima.gov/), [USGS](https://api.waterdata.usgs.gov/) and the project's pinned MRMS archive. No historical SFINCS input was used.

## Reproduce

Use Python 3.12 from the repository root. The autumn replay uses the packaged inputs, project county records and original gauge files. Both runs cache four checksummed terrain tiles. The full run also requires the pinned MRMS samples.

```sh
git fetch --depth=1 origin 091b0c31aa62624c02bcf748858d8e1b118d3b2c
git archive FETCH_HEAD -- 'mrms-*.npz' | tar -x -C tools/closure/data
cd tools/closure
python -m pip install -r release/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4
python benchmark_v1.py
python benchmark_v1_all.py
```

The optional flag `--dev-oof v1_dev.npy` adds only the separate development diagnostic when the earlier fold cache exists. Neither scoring command trains, changes thresholds or writes production files. The archived input and model digests are checked before scoring.
