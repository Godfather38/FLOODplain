# Experimental radar rainfall outlook

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

This is the experimental radar rainfall outlook, not the one-hour ML closure predictor. The old projected 1–5 road-risk prototype combined target-hour SFINCS depth with projected rain; it is not the live route-card rating. The app shows the unchanged live 1–5 risk and a separate ML closure percentage. Rain alone cannot establish bridge inundation, passability, or reopening.

The scheduled radar publisher can update `radar-data/radar.json`; a missing or stale track is unknown, not a dry-road reading. This feed is not required by the trained closure percentage, which independently consumes MRMS and FLASH inputs.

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
