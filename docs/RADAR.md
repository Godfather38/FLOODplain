# Experimental radar rainfall outlook

Home, route and crossing screens show rain projected near the selected crossings. This is independent of SFINCS. It cannot change road ratings, closure status, push messages or route selection.

The scheduled Radar rainfall outlook workflow runs every five minutes on the default branch. It can run late. The workflow publishes radar.json on the dedicated radar-data branch. The browser polls on the existing refresh cycle and rejects scans older than 15 minutes or dated in the future. A missing track is unknown. A small amount of rain cannot establish that the road is open.

## Method

Use three NOAA MRMS PrecipRate scans eight minutes apart. Estimate one horizontal displacement per pair by matching square-root rain rates across the region. Reject weak, fast or inconsistent matches. Project the last scan forward at constant speed. Average nine grid cells near each crossing for each five-minute interval. The 12 bins are inches of rain in the hour starting at scan time, including elapsed minutes. Use the existing local 0.40 and 0.75 inch hourly thresholds. The displayed times are Arizona local time.

Storm growth, decay, new storms, different storm directions, runoff from upstream and road drainage are outside this method. A single regional motion estimate can miss local storms. Spatial averages can miss intense small cells. The precipitation amounts have not been calibrated locally.

## Run locally

Use Python 3.12 and Node 22 or later from the repository root.

    python -m pip install eccodes==2.50.1 numpy==2.5.5
    python tools/test_radar.py
    node --test test/radar.test.js
    python tools/radar.py
    python tools/radar.py --replay 20210817-071000
    python tools/replay_radar.py

Live data comes from https://mrms.ncep.noaa.gov/data/2D/PrecipRate/ and archived scans from https://mtarchive.geol.iastate.edu/. The replay uses only scans at or before the selected time. The last scan is the even minute at or just before one hour ahead of NOAA Storm Events onset. The delay test uses scans ten minutes older, so the rain forecast window also ends ten minutes earlier.

| NOAA event | Crossing or nearby proxy | Inches | With 10 min delay |
|---|---|---:|---:|
| 718272 | Brawley | 1.444 | 2.619 |
| 718399 | Sandario near Emigh | 1.567 | 1.657 |
| 981231 | Kinney near Javelina | 1.076 | 0.362 |
| 982491 | Brawley | 0.270 | 0.095 |
| 1053904 | Sandario near Ina | 1.730 | 0.368 |

Four of five incident windows exceeded 0.40 inches. Two did with the delay. On the same weekday one week before and after, four forecasts were below threshold and six had no track. Open roads were not verified. This sample mixes closures and reported flooding and cannot establish road prediction accuracy or false alarm rates.
