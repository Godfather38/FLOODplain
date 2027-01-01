# Tucson Metro

Open [Metro](https://floodplain.duckdns.org/metro.html) directly or below the Routes area switch. Metro runs without SFINCS. The normal routes and their settings are unchanged.

## Map inventory, December 24, 2026

- 367 county Flooding locations within 32.00–32.55 N and 111.35–110.55 W, joined by global ID and a 20 m position check to [county reports](https://services2.arcgis.com/UTBp78iglGpbqp1B/arcgis/rest/services/Road_Closures_viewPAG/FeatureServer/0).
- 128 active records in [City of Tucson Operation Splash](https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_Transportation/MapServer/12) at 126 distinct coordinates. Number-only entries use a nearby [street](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Transportation/MapServer/11). Inventory does not indicate live city closure status.
- Spatial joins use [neighborhoods](https://gis.tucsonaz.gov/public/rest/services/PublicMaps/NeighborhoodsPlans/MapServer/11), [wards](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries2/MapServer/3), municipal boundaries and [census place names](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Community/MapServer/14). County compass labels group the remainder. This is a selected inventory, not a complete road network.
- City coordinates and Mapzen terrain follow the existing 549 archive sites. Keep the first 526 county indices and 23 route indices fixed. A change to site order requires a new archive schema and a rebuilt hourly seed.

## City data and navigation

[TransView](https://maps.pagregion.com/transview/map.aspx) supplies regional traffic and a separate Tucson list. The collector posts to Map.aspx/GetData with theDataType RoadClosure or Incident and to Map.aspx/GetConstructionEvents. This public website interface can change. It currently requires no key. The city list filters for Tucson jurisdiction. Matching to a pin requires both street text and geometry within 60 m. Missing events do not establish that a road is open.

The [snapshot](https://raw.githubusercontent.com/Godfather38/FLOODplain/metro-traffic/city.json) runs on a 15-minute schedule and after radar jobs. Schedule delays are possible. The app drops snapshots older than 45 minutes. Regional traffic shows active work, restrictions and approximate crash locations. There are no live traffic speeds. Requesting a route sends endpoints to public OSRM. Google Maps directions are external. Metro checks OSRM alternatives using the rules below. External directions can change.

## Automatic detours

In **Plan a drive**, pick two locations, then tap **Find route**. Metro requests driving alternatives from [OSRM](https://project-osrm.org/) and checks every segment, including the gaps to the snapped start and destination. Map filters never limit these checks. The proximity window is 45 metres, so a parallel street, bridge or side road can trigger a detour.

A listed closure, active work closure, flood restriction or a live scorecard rating of 3 or higher rules out a candidate. Independently, the 1-hour predictor rules out a candidate when the lower available estimate reaches the frozen 0.3615% cutoff. This is an intentionally sensitive setting for a rare report. A forecast never declares a road closed or changes its 1–5 rating. City estimates remain experimental.

If no initial option passes, Metro can request up to two more paths via points on either side of the first conflict. It checks those paths the same way. If all fail, Metro withholds the directions link. Among remaining options, it prefers complete forecast coverage at nearby mapped crossings, then travel time with one minute per nearby traffic report capped at three. This preference is a heuristic. Travel times exclude traffic delays. Unmapped streets can flood and a drive can extend beyond the forecast hour.

Refreshing the data rechecks loaded alternatives locally. Tap **Find route** again for a new search. Maps receives a waypoint on the detour when possible. Maps may calculate a different path. Review the route before starting. Never drive through floodwater or around barricades.

## Local forecast check

**77% versus about 40%** of county closure reports flagged in the preceding hour at the same number of flags. This compares the frozen 1-hour predictor against the raw [NOAA FLASH CREST](https://www.nssl.noaa.gov/projects/flash/) nearby unit streamflow ranking on the 367 county pins in Metro. FLOODplain uses FLASH among its inputs. This does not test official NOAA warnings, city closures, water depths or detour performance.

Sample | Reports | FLOODplain | FLASH CREST, expected | Flags per method
---|---:|---:|---:|---:
2025 | 52 | 37 (71%) | 17.4 (33%) | 4,014
2026 | 234 | 183 (78%) | 97.8 (42%) | 12,277
Both years pooled | 286 | 220 (77%) | 115.0 (40%) | 16,291

The 2021–24 fit stayed fixed. No local retraining. We used 1,972,078 paired crossing-hours from the original 247 sampled dates in 2025–26, counting only existing points without an effective closure. A flag is one crossing in one hour. The outcome is a county Closed report in the following 60 minutes. Historical records and nominal radar times cannot establish actual advance notice. These seasons were also used during earlier development.

The predictor used its preset cutoff. FLASH got the same number of flags, highest values first, with fractional credit for ties. In the pooled comparison it caught 114 above the cutoff and had 416 slots left among 15,485 tied hours containing 36 reports. Even giving FLASH all 36 would yield 150. The two individual years rank FLASH separately. This hour-based comparison differs from the earlier 10,000 barricade-day countywide benchmark.

**False flags matter.** 16,071 of FLOODplain’s flags had no qualifying closure in the next hour. That means 1.35% of flags preceded a report. Consecutive hours can flag the same location many times. The 77% figure describes the share of reports caught, not the share of flags that proved correct.

[Recorded counts](../tools/metro/forecast_check.json) · [Replay code](../tools/metro/forecast_check.py). From the current repository root, run the following with the [research revision](https://github.com/Godfather38/FLOODplain/tree/f16bcd3ee4634dc62ef35889e0e04dfa1c009b4c/tools/closure) in a separate checkout. Use its county data, USGS files and terrain setup with the 2025 and 2026 daily, hourly and radar NPZs from the closure-data branch.

```sh
python tools/metro/forecast_check.py /path/to/research/tools/closure
```

## Metro scorecard and 1-hour predictor

Metro computes the two separately for each crossing. The **scorecard** (1–5 rating, `score` and `weather`) reads measured radar rain over the last 1 and 3 hours, the terrain road signal, county reports and TransView. The **1-hour predictor** (percent chance, `oneHour`) reads its own inputs. Its storm signal, next-hour rain and percent never reach the scorecard. Either can be missing without changing the other, except that Metro loads radar for both through the 1-hour predictor's loader, so a failed weather or county history read still leaves both without radar.

Metro uses the same 1–5 riskScore. The road signal and radar rain share a single vote capped at caution. Metro keeps county access restrictions independent of present flood risk. With complete low radar rain and road signals and no matching traffic event, a caution predating the previous seven full Arizona days or a full closure older than 30 days no longer raises the score by itself. These are display rules based on the county history window and stale-open convention. They do not establish that a crossing is dry. Closed roads stay red, marked closed and excluded from routes, with no new closure estimate. Dated cautions stay visible and excluded too. Missing weather, wet signals, fresh or undated notices and conditional closures retain their previous treatment. The separate one-hour percentage uses the frozen county model, with city scenarios for caution absent and present. Each ward shows the highest crossing estimate under each scenario. These are neither confidence limits nor a probability for the whole ward. Three city inventory pins fall outside the six ward polygons.

For 488 of 493 locations (124 of 126 city pins), we approximated road elevation using [USGS 3DEP](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer) terrain on a 1 m grid in a 256 m window in UTM 12N. We matched street centerlines within 45 m by name or 19 m by proximity. We used the lowest 5 m median within 18 m along the road, then compared it with the lower approach, the local fifth percentile and median terrain. Relative heights are capped at ±3 m. This estimates ground near a road. Bridge decks and water depths require other evidence. Five pins fall back to weather.

The logistic road model is a scorecard input with its own weights. It is not the 1-hour predictor. It uses those relative heights, hourly radar rain, previous-hour rain and FLASH CREST. A wet signal above the 40th or 75th percentile of training positives triggers watch or caution respectively. Training used 357 non-ward county points and 347 reported closure hours in 2021–24. City cases were reserved for evaluation. On a 2025–26 county check with 280 reports over 1,908,439 point-hours, average precision was 0.847% with height and 0.806% with weather alone. In the top 10,000 point-hours they caught 104 and 105 respectively. This is a different sample and budget from the county barricade-day study. We did not compare against a historical SFINCS run.

## Tucson replay

Ward | City pins | Road watch on closure hours | County cutoff on closure hours | Watch one day earlier | Road watch on broader flood hours | Watch one day earlier for floods
---|---:|---:|---:|---:|---:|---:
1 | 7 | 1/1 | 0/1 | 1/1 | 1/1 | 0/1
2 | 20 | — | — | — | 8/9 | 4/9
3 | 12 | 2/3 | 1/3 | 1/3 | 7/7 | 2/7
4 | 22 | 6/7 | 0/7 | 3/7 | 5/7 | 4/7
5 | 11 | 1/1 | 0/1 | 1/1 | 1/2 | 0/2
6 | 51 | 1/1 | 0/1 | 0/1 | 11/12 | 1/12
Total | 123 | 11/13 | 1/13 | 6/13 | 33/38 | 11/38

A flag anywhere in the affected ward counts once per hour. At 11 matched locations, including representative points on named stretches, the road watch caught 7 and the probability cutoff caught 1. The county cutoff uses the lower estimate and flagged 0/13 prior-day comparisons. The thresholds have different warning budgets. The previous day can also be stormy. These comparisons cannot estimate accuracy or false-alarm rates across normal operations.

We screened [Tucson NWS Local Storm Reports](https://mesonet.agron.iastate.edu/cgi-bin/request/gis/lsr.py?wfo=TWC&sts=2021-01-01T00:00Z&ets=2026-12-23T00:00Z&fmt=csv) and supplemented them with city reports quoted by [KGUN on Wilmot](https://www.kgun9.com/news/local-news/heavy-storm-water-closes-wilmot-road-south-of-i-10-to-sahuarita-road), [KOLD on Harrison](https://www.kold.com/2021/07/17/harrison-road-closed-after-flooding/) and [KGUN monsoon updates](https://www.kgun9.com/weather/monsoon/live-updates-active-monsoon-day-in-southern-arizona). These are selected public reports within wards. County-attributed reports were excluded, including the Houghton case in Ward 2. That ward has no qualifying closure hour. The broader 2025–26 flood sample includes rescues and overlaps the 2021–26 closure sample. Do not add those counts.

The replay samples the hourly grid preceding each report. Reports can be delayed and the replay assumes nominal grid availability, so actual warning time is unknown. It uses three radar rain grids, two CREST grids, current FLASH one-hour guidance ratio and midnight 72-hour rainfall. Older memory is reset and historical live gauge feeds are absent. To repeat from the repository root use Python with NumPy and Pillow and Node 22. Allow roughly 1 GB of downloads for the frozen cases in tools/metro/observations.json.

```sh
python tools/metro/crops.py /tmp/metro-crops
node tools/metro/replay.mjs /tmp/metro-crops
```
