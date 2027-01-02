# 1-hour predictor: upstream half

Percent chance of closure in the next hour. Not the 1-5 scorecard. What it is and how it scored: [docs/CLOSURE-PREDICTOR.md](../../../docs/CLOSURE-PREDICTOR.md).

**Live:** `live.py` (numpy, Pillow) with `model.npz`, run by `.github/workflows/closure-upstream.yml`, which publishes `upstream.json` to the `closure-upstream` branch through `publish.sh`.

**Training,** run once in this order in a scratch folder that also holds the research checkout (`experiment/storm-release-1h`) and the NOAA benchmark. Paths inside are that folder's.

1. `plan.py`, `fetch.py`: NOAA radar and FLASH crops around Tucson for every sampled hour since 2021, from the public archive (`grib.py` unpacks them).
2. `dem.py`, `basin.c`: the land draining to each of the 675 sites.
3. `feats.py`, `design.py`: the inputs. `train.py`: the trees, each 2021-24 season held out in turn, then all four.
4. `devscore.py` picks on 2021-24. `freeze.py` writes `frozen.json`, committed before 2025-26 was scored (`results.json`).
5. `pack.py` writes `model.npz`. `test_live.py` checks that `live.py` gives the scored numbers on past storms.
