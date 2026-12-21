# Experimental radar rainfall outlook

The route list, saved routes, details and map show Current and In 1 hour. Current preserves the existing rating, which already includes the highest SFINCS depth over the full run. In 1 hour uses the route depth at the target time, interpolated between adjacent model frames up to one hour apart. It replaces the whole-run peak for this calculation only. It carries current warnings and closures forward. It cannot establish reopening.

The projected score uses the existing 1–5 scale. It combines projected local rainfall at dips and low roads with the SFINCS road forecast. Rain alone cannot establish bridge inundation. Model only means no radar contribution, Rain only means no usable target-hour model. A question mark means the projection is unavailable. Rain alone cannot give a low score. Route selection, current scores, notifications and the solver are unchanged.

The scheduled Radar rainfall outlook workflow runs every five minutes on the default branch. It can run late. The workflow publishes radar.json on the dedicated radar-data branch. The browser polls on the existing refresh cycle and rejects scans older than 15 minutes or dated in the future. A missing track is unknown. A small amount of rain cannot establish that the road is open.

## Method

Use three NOAA MRMS PrecipRate scans eight minutes apart. Estimate one horizontal displacement per pair by matching square-root rain rates across the region. Reject weak, fast or inconsistent matches. Project the last scan forward at constant speed. Average nine grid cells near each crossing for each five-minute interval. Fifteen five-minute bins cover 75 minutes from scan time. Integrate the next 60 minutes from display time, prorating partial intervals. Apply each crossing’s hourly rain thresholds. The displayed times are Arizona local time.

Storm growth, decay, new storms, different storm directions, runoff from upstream and road drainage are outside this method. A single regional motion estimate can miss local storms. Spatial averages can miss intense small cells. The precipitation amounts have not been calibrated locally.

## Run locally

Use Python 3.12 and Node 22 or later from the repository root.

    python -m pip install eccodes==2.50.1 numpy==2.5.5
    python tools/test_radar.py
    node --test test/radar.test.js
    python tools/radar.py
    python tools/radar.py --replay 20210817-071000
    python tools/replay_radar.py

Live data comes from https://mrms.ncep.noaa.gov/data/2D/PrecipRate/ and archived scans from https://mtarchive.geol.iastate.edu/. The replay uses only scans at or before the selected time. The last scan is the even minute at or just before one hour ahead of NOAA Storm Events onset. The delay test uses scans ten minutes older, with the same target window.

| NOAA event | Crossing or nearby proxy | Inches | With 10 min delay |
|---|---|---:|---:|
| 718272 | Brawley | 1.444 | 2.564 |
| 718399 | Sandario near Emigh | 1.567 | 2.085 |
| 981231 | Kinney near Javelina | 1.076 | 0.348 |
| 982491 | Brawley | 0.270 | 0.106 |
| 1053904 | Sandario near Ina | 1.730 | 0.384 |

Four of five incident windows exceeded 0.40 inches. Two did with the delay. On the same weekday one week before and after, four forecasts were below threshold and six had no track. Open roads were not verified. This sample mixes closures and reported flooding and cannot establish road prediction accuracy or false alarm rates.
