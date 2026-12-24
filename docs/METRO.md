# Tucson Metro

Open [Metro](https://floodplain.duckdns.org/metro.html) directly or below the Routes area switch. Metro runs without SFINCS. The normal routes and their settings are unchanged.

## Map inventory, December 24, 2026

- 367 county Flooding locations within 32.00–32.55 N and 111.35–110.55 W, joined by global ID and a 20 m position check to [county reports](https://services2.arcgis.com/UTBp78iglGpbqp1B/arcgis/rest/services/Road_Closures_viewPAG/FeatureServer/0).
- 128 active records in [City of Tucson Operation Splash](https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_Transportation/MapServer/12) at 126 distinct coordinates. Number-only entries use a nearby [street](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Transportation/MapServer/11). Inventory does not indicate live city closure status.
- Spatial joins use [neighborhoods](https://gis.tucsonaz.gov/public/rest/services/PublicMaps/NeighborhoodsPlans/MapServer/11), [wards](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries2/MapServer/3), municipal boundaries and [census place names](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Community/MapServer/14). County compass labels group the remainder. This is a selected inventory, not a complete road network.
- City coordinates and Mapzen terrain follow the existing 549 archive sites. Keep the first 526 county indices and 23 route indices fixed. A change to site order requires a new archive schema and a rebuilt hourly seed.

## City data and navigation

[TransView](https://maps.pagregion.com/transview/map.aspx) supplies regional traffic and a separate Tucson list. The collector posts to Map.aspx/GetData with theDataType RoadClosure or Incident and to Map.aspx/GetConstructionEvents. This public website interface can change. It currently requires no key. The city list filters for Tucson jurisdiction. Matching to a pin requires both street text and geometry within 60 m. Missing events do not establish that a road is open.

The [snapshot](https://raw.githubusercontent.com/Godfather38/FLOODplain/metro-traffic/city.json) runs on a 15-minute schedule and after radar jobs. Schedule delays are possible. The app drops snapshots older than 45 minutes. Regional traffic shows active work, restrictions and approximate crash locations. There are no live traffic speeds. Requesting a route sends endpoints to public OSRM. Google Maps directions are external. Neither route automatically avoids flood hazards.

## Metro scorecard and 1-hour predictor

Metro uses the same 1–5 riskScore. The road signal, radar and AI weather checks share a single vote capped at caution. Matched closure reports take precedence. The separate one-hour percentage uses the frozen county model, with city scenarios for caution absent and present. Each ward shows the highest crossing estimate under each scenario. These are neither confidence limits nor a probability for the whole ward. Three city inventory pins fall outside the six ward polygons.

For 488 of 493 locations (124 of 126 city pins), we approximated road elevation using [USGS 3DEP](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer) terrain on a 1 m grid in a 256 m window in UTM 12N. We matched street centerlines within 45 m by name or 19 m by proximity. We used the lowest 5 m median within 18 m along the road, then compared it with the lower approach, the local fifth percentile and median terrain. Relative heights are capped at ±3 m. This estimates ground near a road. Bridge decks and water depths require other evidence. Five pins fall back to weather.

The logistic road model uses those relative heights, hourly radar rain, previous-hour rain and FLASH CREST. A wet signal above the 40th or 75th percentile of training positives triggers watch or caution respectively. Training used 357 non-ward county points and 347 reported closure hours in 2021–24. City cases were reserved for evaluation. On a 2025–26 county check with 280 reports over 1,908,439 point-hours, average precision was 0.847% with height and 0.806% with weather alone. In the top 10,000 point-hours they caught 104 and 105 respectively. This is a different sample and budget from the county barricade-day study. We did not compare against a historical SFINCS run.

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
