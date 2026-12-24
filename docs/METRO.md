# Tucson Metro

Open [Metro](https://floodplain.duckdns.org/metro.html) directly or below the Routes area switch. This view imports no simulation, route, notification or navigation service. The normal routes and their settings are unchanged.

## Map inventory, December 24, 2026

- 367 county Flooding locations within 32.00–32.55 N and 111.35–110.55 W, joined by global ID and a 20 m position check to [county reports](https://services2.arcgis.com/UTBp78iglGpbqp1B/arcgis/rest/services/Road_Closures_viewPAG/FeatureServer/0).
- 128 active records in [City of Tucson Operation Splash](https://gis.tucsonaz.gov/arcgis/rest/services/PublicMaps/OpenData_Transportation/MapServer/12) at 126 distinct coordinates. Number-only entries use a nearby [street](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Transportation/MapServer/11). Inventory does not indicate live city closure status.
- Spatial joins use [neighborhoods](https://gis.tucsonaz.gov/public/rest/services/PublicMaps/NeighborhoodsPlans/MapServer/11), [wards](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Boundaries2/MapServer/3), municipal boundaries and [census place names](https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/Community/MapServer/14). County compass labels group the remainder. This is a selected inventory, not a complete road network.
- City coordinates and Mapzen terrain follow the existing 549 archive sites. Keep the first 526 county indices and 23 route indices fixed. A change to site order requires a new archive schema and a rebuilt hourly seed.

## Metro scorecard and 1-hour predictor

The same riskScore function handles 1–5. The Metro weather check uses the larger nearby radar signal in the last hour or three hours plus the learned next-hour rain estimate at RAIN.local watch and caution thresholds. A high storm branch weight (at least half) can trigger watch. These correlated inputs count once, capped at caution. County caution and weather caution together yield 4. An official closure yields 5. Missing weather alone cannot produce Low. City-only sites cannot reach 4 or 5 with weather alone.

The separate county closure percentage uses the frozen 1-hour model only for a matched county status. No percentage sets a rating. The historical county benchmark does not validate Metro ratings or city sites. Network work is per weather scan, independent of the number of pins. All scoring runs on the device.
