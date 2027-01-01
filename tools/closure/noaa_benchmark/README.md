# NOAA scoreboard for the 1-hour predictor

The **1-hour predictor** is a percent chance that the county closes a crossing in the next hour. It is not the 1 to 5 **scorecard**, and nothing here reads or changes the scorecard.

This scores ten NOAA tools, the National Weather Service's own flash flood warnings and the live 1-hour predictor on the same county closures, crossings and hours. Full tables: [RESULTS.md](RESULTS.md). Everything in numbers: [results.json](results.json).

## Result, January 1, 2027

All of Metro, 2025 and 2026: 286 closures at 367 barricades, from 22 separate storms. Every tool's alarm level was set on 2021 to 2024, to flag as many barricade-days as the NWS warnings did.

| Tool | Closures caught | False-alarm days |
|---|---:|---:|
| Live 1-hour predictor | 206 (72%) | 3,125 |
| NWS flash flood warnings | 131 (46%) | 3,322 |
| Best FLASH product (SAC-SMA) | 99 (35%) | 1,723 |
| FLASH CREST | 95 (33%) | 2,828 |
| All NOAA tools blended by us | 91 (32%) | 1,736 |

- **Head to head:** given the same number of flagged barricade-days, the live predictor caught 76 more closures than the warnings (95% range 10 to 153) and 60 more than the blend (19 to 109). It was ahead of every NOAA tool at this alarm level.
- **Where it isn't ahead:** the first closures, when the county hadn't posted anything in the 6 hours before. The live predictor caught 30 of 69 and the warnings 28 of 69. Much of its lead comes from reading the county's other reports, which NOAA's tools don't do.
- **The app's own routes:** 10 closures from 4 storms. The live predictor caught 6, HRRR rain 4 and the NWS warnings 0. Given the same number of flagged days with hindsight, the National Water Model also caught 6. That's too few to call.

## What counts

- **The call:** made at 6 minutes past each hour T, for the next 60 minutes. NOAA's own file times show radar posted about 3 minutes after T, FLASH about 5 minutes after, HRRR cycle T-1 by about T, and National Water Model cycle T-2 about 15 minutes before T. Files from 2021 were re-uploaded later, so their delay is taken from 2023 to 2026.
- **Caught:** flagged at the last call before the closure. The last call is 0 to 60 minutes ahead. Lead time in the tables runs back through unbroken flagged hours.
- **False-alarm day:** a barricade flagged on an Arizona day when the county never closed it.
- **NOAA's best setting:** each tool was read at its own cell, in a wider box, across barricades within 5 and 10 km, and as the highest of the last 1, 3, 6 or 12 hours. The reading that did best on 2021 to 2024 was kept. A first run with 1, 2 and 3 hours gave the same conclusion. The published thresholds are in `results.json` too: on closures they flag almost nothing (CREST at 4.25 caught 0 of 286).
- **Uncertainty:** whole 7-day blocks are redrawn 10,000 times, because closures in one storm aren't separate evidence. There are 18 such blocks.

## What it can't show

- **Not unseen storms.** 2025 and 2026 were already used to compare several models. [FORWARD-TEST.md](FORWARD-TEST.md) has a cleaner test.
- **City streets.** 126 of Metro's 493 pins are City of Tucson sites with no closure log, so nothing here covers them. Silverbell to Sanders north and Picture Rocks to Ina have no county barricade either.
- **Only sampled days:** July to September, plus days around a county flooding report. 78 closures were logged at points that were added that same hour and are left out, because no tool could have been asked about them.
- **Closures, not water.** The truth is when the county posted a closure.

## NOAA products left out

- **No usable archive:** FLASH's experimental probability products aren't in NOAA's public radar archive.
- **Too late for the call:** gauge-corrected MRMS rain, which posts about 15 minutes after the hour.
- **Not the same question:** flood watches and daily rain outlooks cover whole zones for many hours. Flood advisories are polygons like the warnings and weren't collected, so a stricter test could add them.

## Score a model

Save `predictions/<name>.npz` with

- `ids`: the 526 county points, in `data/points.npz` order
- `hours`: the 18,528 sampled hours T, in `data/truth.npz` order (unix seconds, UTC)
- `p`: `[hours, points]`, the chance of a county closure in the 60 minutes after T + 6 minutes

then run `python3 score.py` (numpy only, about 3 minutes). Use only what was posted by the call. 2021 to 2024 values must come from fits that left that season out; they only set the alarm level. 2025 and 2026 values must come from one model frozen on 2021 to 2024.

**A new model beats NOAA here** if, in Metro at the NWS warning volume, the low end of its 95% range stays above zero against every row. The live predictor already does, so a new model also has to beat the live one.

## Rebuild the data

Not in git: about 15 MB of samples and one 22 MB file per model. From the repo root, with the `mrms-*.npz` files of the `closure-data` branch in `$WORK/data`:

```sh
cd tools/closure/noaa_benchmark/fetch
gcc -O3 -shared -fPIC -o unpng.so unpng.c
export WORK=/tmp/noaa REPO=$(git rev-parse --show-toplevel); mkdir -p $WORK/out
python fetch_mrms.py FLASH_QPE_ARIMAX_00.00,FLASH_QPE_FFGMAX_00.00,FLASH_HP_MAXUNITSTREAMFLOW_00.00,FLASH_SAC_MAXUNITSTREAMFLOW_00.00 $WORK/out
python hrrr.py; python nwm_sites.py; python nwm.py
python live_model.py <tools/closure of f16bcd3, with its data> $WORK/out/live_model.npz
cd ..; mkdir -p data predictions; python prepare.py $WORK $REPO
python truth.py $REPO/tools/closure/data data/hours.npy; python score.py
```

It reads NOAA's public archives (about 50,000 MRMS files) and takes about an hour. `fetch/nws_warnings.csv` holds the Tucson office's flash flood warnings as first issued, from [Iowa State's archive](https://mesonet.agron.iastate.edu/request/gis/watchwarn.phtml). Published scores of each tool: [SOURCES.md](SOURCES.md).
