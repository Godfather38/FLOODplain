# Experimental rainfall inputs for SFINCS

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

**Latest status:** the user canceled the long native historical batch. Both native
A solvers and queued B/C controllers were stopped; preserve their partial outputs.
Do not resume the pending acceptance steps below. The requested single quick
replay is complete: see [quick results](validation/blended-rainfall/QUICK-ROAD-SANITY.md).
Earlier pending-work descriptions below are historical context.

Branch: `experiment/blended-sfincs-rainfall`, based on radar-outlook commit
`530827e86b116740ccfd3593c28b9714cc996d2b`. Production is unchanged.

## Implemented path

`tools/live/run_rainfall_cycle.py` uses the existing coarse or all-route preparer,
collects rainfall, applies the shared writer to a separate case, runs the existing
pinned SFINCS engine, and uses the existing exporter. It does not publish.

- HRRR supplies fallback coverage and the longer forecast. Historical hourly
  accumulations are divided into five-minute intervals without adding rainfall.
- MRMS hourly RadarOnly QPE replaces overlapping historical HRRR, with higher
  priority than recent radar-rate interpolation. Missing coverage uses HRRR.
- MRMS cells are projected to UTM 12N and intersected with the existing rainfall
  cells. Area-weighted means retain coverage and missing values. The model mesh,
  road heights, subgrid, infiltration parameters, and NWM boundary files remain unchanged.
- Pima ALERT's own Arizona creation timestamp anchors its rolling hourly totals.
  Maintenance, missing, stale, and out-of-domain readings are excluded. At least
  three eligible wet gauges are needed for the bounded median bias factor.
  Deterministically withheld gauges never fit that factor. Matching time windows
  are split before adjustment; existing gauge-corrected products are not adjusted again.
  County data remains provisional. A factor of one with no eligible fit is not a
  successful calibration claim.
- Independent local template matches estimate storm motion. Consecutive matches
  must agree. Diagnostics include speed, direction, match confidence and
  motion-adjusted growth/weakening. Match confidence is not a calibrated probability.
- Five-minute forecasts follow the spatial motion field. Radar weight decreases
  with actual scan lead and match quality; the default handoff is 60 minutes.
  Alternatives of 120 and 180 minutes are configurable, not validated replacements.
  The full regional MRMS crop includes approaching storms outside the model.
- The existing all-route run check can trigger on approaching radar rain even
  when HRRR is dry. This branch installs no production schedule.
- The same precipitation writer supports coarse and native high-resolution cases.
  It preserves spatial metadata, writes an explicit terminal time, uses block
  rainfall, and checks interval totals after NetCDF serialization.
- This implementation originally retained the experimental projected score. Current production keeps the live 1–5 rating; the one-hour tile now contains the separate ML closure percentage. A model result marked
  `rainfallForcing.radarIncluded` does not receive a second projected-radar
  contribution. Closures retain precedence. Modeled recession never confirms reopening.

## Run the existing workflow with fusion

Use a new output directory. The original prepared cases are never overwritten.

```powershell
python tools/live/run_rainfall_cycle.py --case-archive PATH/TO/case.tar.gz --work PATH/TO/new-run --engine PATH/TO/engine
python tools/live/run_rainfall_cycle.py --case northern --data-root PATH/TO/existing-assets --work PATH/TO/new-native-run --engine PATH/TO/engine
```

The installed local container used for acceptance is
`floodplain-local-sfincs-20261206`. The executable is the existing engine,
source commit `f3647fc0289bb15cb2512d60686cef74cb853c78`.
Runtime Python dependencies are the existing NumPy, SciPy, xarray, netCDF4,
h5py, pyproj, Shapely and ecCodes environment. The optional optical-flow comparison
used pysteps 1.18.1 and OpenCV 4.10.0.84 in an isolated dependency directory.

## Acceptance evidence

Artifacts are in `docs/validation/blended-rainfall/`.

- The saved wet coarse case completed 63 simulated hours. Baseline solver time:
  18.510 seconds. Five-minute integration: 23.641 seconds wall time, 757 frames.
  Maximum integrated-rainfall discrepancy was 0.000222 mm per cell.
  Protected input hashes matched.
- The forcing cadence changed the saved-case final water surface by up to
  0.240234 m (mean absolute difference 0.001409 m). This is a material result;
  rainfall conservation alone does not establish better flood prediction.
- The native northern case completed a two-hour wet integration with 528,201
  cells in 33.239 solver seconds. This short run does not establish full cold-start latency.
- Five historical radar cases were processed from archived MRMS. On common,
  tracked verification pixels, storm-mean 30-minute rain-rate MAE was
  2.1235 mm/hour for the old regional tracker, 2.0446 for local motion, and
  2.0508 for pysteps Lucas–Kanade. These are exploratory rainfall comparisons,
  not held-out road-accuracy percentages.
- Real A/B/C coarse hindcasts completed for NOAA events 982491 and 1053904.
  Original HRRR, MRMS and NWM archive files were checked against the replay cutoff.
  Google Cloud retained the 2021/2022 operational NWM files; the primary S3 paths
  returned 404. This was not replaced with a retrospective flow simulation.
- The coarse road table has no mapped cells within 200 m of these two reported
  impact locations. No coarse detection score is claimed. Their owning northern
  and Picture Rocks native A/B/C runs are the pending acceptance work.
- NOAA narratives establish reported-positive event windows, not exact closure
  or reopening times. Verified open-road controls are still absent.

A: original HRRR historical/forecast forcing and original meteo cadence.
B: observed MRMS history with HRRR gaps.
C: B plus local radar/HRRR forecast blending.
Historical county snapshots were not fabricated from today's county feed.

## Restart and timing limits

The inspected pinned solver does not preserve cumulative rainfall and infiltration
for the current legacy Curve Number / `cna` method in its restart files.
`experimental_case.restart_check` rejects that incomplete state. It also requires
a completed continuous/split equivalence check, matching model hashes, exact time,
restart type and restart checksum before allowing a supported state.

Consequently these cases still use their original warm-up. A water-only restart
has not been enabled. The installed runtime has two CPU cores and about 3.8 GiB
available to Docker, despite the host's six-core Ryzen and roughly 31 GiB RAM.
The pinned solver is CPU-built; the RTX 5070 Ti was not assumed to accelerate it.
Full native historical cold starts are substantially slower than the short
compatibility run. No sustainable 5–15 minute native update claim is made.

The initial normal live acceptance completed in 236.701 seconds, including
202.888 seconds of preparation, with 46 MRMS hours and 13 screened county gauges.
The initial radar listing had a scan gap. Sequence discovery now accepts equally
spaced 8-, 6-, 4- or 2-minute triplets. Reusing the prepared HRRR/NWM case, the
repaired apply/solver/export pass completed in 36.842 seconds with 289 frames.
All three loaded MRMS frames were dry; 13 county gauges passed screening, but
none qualified for a wet bias fit. This verifies current ingestion and execution,
not a wet gauge-calibrated forecast. The original fallback evidence is retained.

## Remaining acceptance requirements

Finish the active native A/B/C runs and their lidar-road comparison. Establish verified negative road windows and
closure/reopening times before calculating precision, false-positive rates,
15/30/60/120-minute warning accuracy, recession or reopening error. Both requested 2017 dates returned empty listings in the checked Google operational
NWM archive, and primary S3 requests returned 404. Historical county observations
remain unavailable. The Kinney Gates registry requires
`all-route-ready-v3/gates-full-native-case-v3/manifest.json`, which is absent from
the available local assets and fetched branch trees. The older supported Gates
case is not silently substituted for that model. Its existing candidate road
reference now maps to 80 lidar stations, but the narrative lacks an exact closure point.

Do not replace production on the current evidence. No production deployment,
paid compute, credentials, terrain changes, or new UI panels were made.

## Sources

- [SFINCS input and restart documentation](https://github.com/Deltares/SFINCS/blob/main/docs/input.rst)
- [NWM operational and retrospective archive distinction](https://wrf-hydro.readthedocs.io/en/stable/appendices.html)
- [pysteps optical-flow example](https://colab.research.google.com/github/pySTEPS/pysteps/blob/main/examples/my_first_nowcast.ipynb)
- NOAA event CSV URLs and source narratives are recorded in `noaa-events.json`.


## Comparison status (acceptance still running)

| Measure | Existing A | Improved C | Percentage-point improvement | Sample size |
|---|---|---|---|---|
| Historical road detection | Pending native solver outputs | Pending native solver outputs | Unknown | 2 native events running; Kinney asset blocked; 2 archive-blocked |
| Precision / false positives | Unknown | Unknown | Unknown | 0 verified open-road windows |
| Exact warning lead / reopening | Unknown | Unknown | Unknown | 0 exact closure/reopening timelines |
| Exploratory 30-min rainfall MAE | 2.1235 mm/h regional tracker | 2.0446 mm/h local tracker | Not a percentage metric | 5 storm cases |

The radar row compares tracking methods, not A/C flood accuracy. The accepted
normal live run was dry, so wet county correction remains unvalidated.
