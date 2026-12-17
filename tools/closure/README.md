# Closure model test bench

Scores one-hour road closure models on storms they never saw, so a new idea can be judged
against the live model and against plain rules before it ships.

## Get the data

1. `closure-data.yml` runs `fetch_labels.py`: the county's full closure history (layer 0 and its
   history table) and USGS flow for the six gauges in `public/config.js`, saved in `data/`.
2. `closure-mrms.yml` samples NOAA MRMS radar rain and FLASH (CREST max unit streamflow,
   rain over flash flood guidance) at every barricade point, hourly, for every storm day since
   October 2020, and `closure-publish.yml` puts the result on the `closure-data` branch.
   Copy its `mrms-*.npz` files into `data/` (they are left out of this branch).

## Run

    pip install numpy scikit-learn
    python tools/closure/evaluate.py      # about 15 minutes, writes results.json

Seasons 2021 to 2024 build and choose (each held out in turn); 2025 and 2026 are locked and
scored once. The table has 7.8 million point-hours and 808 closure reports.

## What it found (locked 2025 and 2026 seasons, 365 closures)

Alarm level set so each model would have warned of half the closures in the build seasons.
"False point-days" are barricade points warned about on a day they never closed.

| Model | Closures warned within the hour | False point-days |
|---|---|---|
| Rain over the last 3 hours, as a threshold | 237 | 11,441 |
| FLASH CREST flow, as a threshold | 250 | 16,453 |
| Live gauge model (`closure-status-model.js`) | 184 | 21,772 |
| Boosted trees, all inputs | 194 | 4,786 |

The boosted trees warn about roughly as many closures as the live model with less than a
quarter of its false alarms. The live model's probabilities are far too high county-wide
(it was fit on 69 hand-picked rows), so its numbers should not be read as chances.

## When training goes wrong: checks, in order

1. **Count closures in each split.** With fewer than about 50 in the held-out part, any
   score is noise, and a model with more than two or three inputs will memorize the rest.
2. **Split by storm or season, never by row.** Hours of one storm are near copies. A random
   row split scores 0.91 ROC AUC here; the honest season split scores 0.87 on the same trees.
3. **Compare with the training rate and a one-line rain rule.** If a model can't beat both,
   it has learned nothing.
4. **Check calibration**, not only ranking: Brier skill below zero means the probabilities
   are worse than guessing the base rate, even when the ranking (AUC) looks good.
5. **Check the label.** County reports lag the water: 40% of closures are reported with no
   rain in the last hour, so "closed in exactly the next hour" is a noisy target.
