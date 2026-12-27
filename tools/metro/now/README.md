# Metro current flood notice experiment

Research only. This directory has no application imports, deployment steps or live scoring changes. The +1 hour closure predictor remains frozen. The default target is an active county flood caution or closure issued or updated in the previous three hours. A missing notice means no known fresh report. It cannot establish dry pavement.

## Start a private run

Use a fresh checkout of this experimental commit and an isolated environment with Python 3.10+, NumPy and a CUDA-compatible CuPy build on a Linux RTX 2060 SUPER host. Use the existing shared GPU procedure. Finish independent worker reviews before fitting. Do not upload logs, raw labels or model files to the repository.

Run from tools/metro/now. Use Node 22 to read the reference tables from the existing public app files in the checkout. The tables are created locally and ignored by Git. To avoid Node and downloads, the first line also accepts --bundle followed by the path to the original MetroNow-2060S.zip. Only the two local reference tables and three data partitions are read from the archive. Run the code from this revision.

```bash
python3 stage.py &&
python3 -m unittest -v &&
bash launch.sh
```

The launcher requires 1 GiB free disk, 3 GiB available RAM and 2 GiB free VRAM. Defer on busy or hot hardware. The job runs 400 optimization steps at 4,096 examples per step, with a 384 MiB CuPy pool plus CUDA overhead. Limit the training process to 180 seconds with 10 seconds of shutdown grace, idle I/O priority and CPU niceness 15. CUDA fitting and calibration require the specified GPU. Leave other services running. Never use a fallback training device.

Return results/candidate.json, results/heldout.json and logs/metro.* privately. Preserve exit status, command, device, process and memory evidence. A failed attempt can leave an output directory. Inspect the log first and preserve previous artifacts. Avoid rerunning a scored test or tuning on it.

## Data and checks

The frozen input manifest is inputs/manifest.json, SHA-256 c0f8b790d8c5fcf38f81de2479fb7502e4639446da53db2a5fa6db787d6f833d. The public inventory and reference road weights were exported from FLOODplain revision 5f394c6189602f7b4eb18eec6b5326888c279574. Weather archives come from closure-data revision 091b0c31aa62624c02bcf748858d8e1b118d3b2c. Staging checks the raw inputs, builds local partitions and verifies either exact NPZ bytes or, for different ZIP compression, the full ordered array content including names, shapes and dtypes. The label audit reconstructs bulletin intervals independently when downloading the raw data.

Use 364 county pins with terrain profiles. The six weather features include an intercept plus recent rain, prior rain, runoff, rising runoff and guidance ratio. The gate mixes two branches using an intercept and three relative terrain measurements. County reports are excluded from inputs. Each snapshot assumes a 15-minute publication lag for scans through time t and requires continuous hourly history. The true historical delivery time is unknown. A notice becomes eligible at the later of its recorded event and creation times. Reopens override an active state. Older active notices are excluded. Coverage is seasonal. Terrain and inventory are current versions.

A storm group joins active weather hours separated by at most 12 hours and includes a six-hour tail. Activation requires hourly rain of at least 2.54 mm or a CREST rise of at least 0.1 to at least 0.5 at any included pin. Group zero is background. These are operational weather groups. Multiple crossing-hours can represent one incident.

| Split | Years | Groups | Groups with notices | Rows | Positive rows |
| --- | --- | ---: | ---: | ---: | ---: |
| Train | 2021–24 | 225 | 69 | 3,197,625 | 2,210 |
| Calibration | 2025 | 50 | 9 | 821,721 | 349 |
| Test | 2026 | 52 | 18 | 1,044,135 | 1,510 |

Fit a 14-parameter model on training only and calibrate its log odds on 2025. Freeze the candidate before evaluating 2026. The input archive has been inspected for data integrity and used for earlier project work. Compare against raw nearby FLASH CREST and the existing terrain road model on the same rows at 0.1% and 1% budgets. Split score ties uniformly in expectation. The test budgets are 1,044 and 10,441 flags. Report recall, precision, expected hits, Brier score, log loss, calibration bins and contributions by group. A retrospective budget does not determine a live threshold. Use python3 experiment.py --baselines for validation-only reference metrics.

## Independent observations

Use bash launch.sh /private/path/observations.csv only after an independent review of sampling, road elevation reference, missingness and hazard definitions. This classifies observed danger. It does not regress depth. Require CSV columns record_id, point_id, observed_unix_s, source_kind, verified_at_road, water_over_pavement_m and danger_observed. Use unique direct field_survey or road_sensor records, verified_at_road equal to 1, finite nonnegative depth, binary independently recorded danger and UTC timestamps within five minutes of issue. This optional join is restricted to the same eligible county rows, including their stale-notice exclusion. Audit omitted observations before interpreting results. Counts in the groups field describe the full source archive. Use group_counts for the evaluated subset. No city observations or representative road-depth labels are supplied. No candidate automatically qualifies for ratings or routing.
