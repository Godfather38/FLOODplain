# One-hour closure experiment

[Download the offline demo](https://github.com/Godfather38/FLOODplain/raw/refs/heads/experiment/tiny-closure-1h/tools/closure/tiny_demo.html) and open it in a browser. It is one self-contained file with two frozen research models and synthetic controls. Try **Runoff**, then **County caution**. Only the selected point's status changes. The small model goes from 0.845% to 3.375%, the trees from 1.352% to 3.000%. Neither example is a forecast.

**Keep the current app.** The small model is worth testing for high-priority review, where the number of warnings is limited. It missed 30 more county reports at the benchmark settings. No change to the app, its 1–5 risk score, routing, official status or alerts.

## What the model learns

The target is a new county Closed report in the next hour at an existing barricade that is not currently closed. The 11 inputs match the app's training columns. A logistic gate uses rainfall, FLASH runoff proxies, gauge readings and missingness flags to assign a storm weight g. Two logistic branches use current caution, other closures and cautions in the app box, and monsoon season. With 11 gate coefficients and 5 per branch the entire trainable state fits in 168 bytes at double precision.

    P(report) = (1 - g) × background probability + g × storm probability

This averages both possibilities exactly. It trains from closure labels alone. The branches are latent, with no measured road depth or causal interpretation. This tests a stripped-down probabilistic design using existing signals. No terrain solver, future rainfall feed, or Monte Carlo loop is required.

## Head-to-head results

Using 4,952,373 build point-hours (443 positives) from 2021–24, each model set its own cutoff at the median positive score from held-out build seasons. The cutoffs are for comparison only. The 2,833,834 test point-hours from 2025–26 never enter training or cutoff selection. These are the repository's existing evaluation years, so a future storm season would be stronger independent validation.

| County metric | Small model | App tree refit |
|---|---:|---:|
| Reports caught out of 365 | 238 | 268 |
| False warning point-days | 8,492 | 10,207 |
| Average precision | 1.820% | 1.214% |
| ROC AUC | 0.9661 | 0.9741 |
| Brier score, lower is better | 0.00012776 | 0.00012816 |
| Sum of predicted probabilities, 365 observed | 232 | 252 |
| Final fit plus batch scoring, seconds | 4.10 | 8.88 |

The small fit took 3.66 s and batch inference 0.44 s on an AMD EPYC CPU. Shared data preparation took 6.52 s. One run, one BLAS thread and up to four OpenMP threads. Timings exclude downloads and scoring metrics, and do not measure mobile latency. No GPU or paid API was used.

A false warning point-day is a barricade and Arizona date with a warning but no positive hour label on that date. Repeated warnings there count once. This follows evaluate.py and uses the forecast issue date. A hit always requires a warning in the correct hour.

### What if we allow fewer warnings?

Rank each barricade-day by peak score and apply the corresponding score cutoff to individual hours. Hits below are still within an hour of a report. This uses the test score distribution retrospectively and cannot set a live threshold. Include all ties.

| Target point-days | Small model days / hits | Tree days / hits |
|---|---:|---:|
| 1,000 | 1,000 / 61 | 1,000 / 39 |
| 5,000 | 5,000 / 186 | 5,010 / 177 |
| 10,000 | 10,002 / 255 | 10,001 / 264 |

On the app routes both refits caught just 1 of 5 positive route-hours at their separately learned route cutoffs. The sample is far too small for a route ranking. Both overestimated aggregate route reports while underestimating county reports. Hours share storms and 298 of 365 positives were in 2026. The archive samples monsoon and event-related days, not the whole calendar. It assumes inputs available at their timestamps. The route calculation inherits the app's independence approximation.

The existing README reports 254 county hits and 5 route hits for the trees. Its suite advances a shared random generator across different model fits. This paired experiment resets seed 7 for each model, matches sampled rows fold by fold, and reuses the same predictions for every metric. The shipped weights trained through 2026 would leak test outcomes, so both models here are refits. See [tiny_results.json](tiny_results.json) for seasonal, metro, route and timing details.

Before adding horizons, repeat across draws on development seasons, lock a warning budget using only those seasons, and validate calibration and missed reports on new storms. Do not set operational thresholds from the retrospective table.

## Reproduce from the repository root

Base main commit d2291bdf35e3f8b4703df9fbe8360e4654a96690. Work in a clean checkout of this experiment. The committed history and six USGS files are already present. Put the 21 archived MRMS files in the same data directory. Use an isolated Python environment with Python 3.12.

```sh
git fetch --depth=1 origin 091b0c31aa62624c02bcf748858d8e1b118d3b2c
git archive FETCH_HEAD -- 'mrms-*.npz' | tar -x -C tools/closure/data
cd tools/closure
python -m pip install numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0
python -m unittest test_tiny_1h
python check_demo.py  # optional, requires Node
python tiny_1h.py
```

The last command regenerates tiny_results.json. It leaves the HTML snapshot and the original results.json untouched. The HTML contains the 21 weights and the 178-tree held-out refit in train_app_model.export format. The demo uses complete inputs only. The Python model flags missing radar and gauges. The coefficients and probabilities may vary slightly by environment.
