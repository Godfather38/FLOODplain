// What's new, newest first. Add a line whenever something people can notice changes.
// An item is a sentence, or { text, list } for a sentence with a short list under it.
// CHANGELOG.md in the repo is built from this list: run `node tools/build_changelog.mjs`.
export const UPDATES = [
  ['January 1, 2027', [
    'The 1-hour closure predictor now looks upstream. It adds the rain that fell on the land draining to each crossing, when that water should arrive, where the storm is heading and any National Weather Service flash flood warning.',
    { text: 'How many of 286 Metro closure reports in the 2025 and 2026 storms did each flag in the hour before, at the same number of flagged barricade-days as the warnings?', list: [
      'New predictor: 220.',
      'National Weather Service flash flood warnings: 131.',
    ] },
    'At about 3,000 flagged barricade-days, the new predictor flagged 208 and the one before it 193. On the routes here it did no better than before: 6 of 10. It learned from 2021 to 2024 only, but earlier versions were tested on these same storms, so the 2027 monsoon is the real test.',
    'If the upstream half is more than 30 minutes old, the percent falls back to the earlier predictor. The 1–5 rating, texts and alerts are unchanged.',
  ]],
  ['December 24, 2026', [
    'Metro now looks for a detour around reported closures, road cautions and crossings flagged by the 1-hour predictor. Pick two points and tap Find route. Check the route again in Google Maps because it can change.',
    'Across 367 county crossings on the Metro map, FLOODplain flagged 220 of 286 closure reports (77%) in the preceding hour. Raw NOAA FLASH CREST flagged about 115 (40%) at the same 16,291 crossing-hour flags in the 2025–26 replay. Only 1.35% of our flags preceded a report. City estimates and detours were outside this comparison.',
    'Tucson Metro now shows experimental 1-hour estimates for all six wards, a terrain-based road watch, TransView traffic reports and route previews. Explore 493 flood locations without a flood simulation.',
    'In a small Tucson replay, the road watch flagged 11 of 13 reported closure hours somewhere in the affected ward and 6 of 13 comparison hours a day earlier. At matched locations it flagged 7 of 11. The original county probability cutoff flagged 1 of the 13 closure hours. Ward 2 had flood reports but no qualifying closure case.',
    'The 1-hour closure predictor now remembers earlier rain and streamflow between visits. It uses terrain, 72-hour rainfall and county reporting history alongside live radar and river readings.',
    { text: 'How many of 365 Pima County closure reports did each method flag in the preceding hour? We replayed 2025 and 2026 with the same warning budget for each method. One flagged barricade on one Arizona date counts once.', list: [
      '1,000 flagged barricade-days — new model 98, previous model 39, FLASH CREST about 39.',
      '5,000 flagged barricade-days — new model 260, previous model 177, FLASH CREST 136.5 after splitting ties.',
      '10,000 flagged barricade-days — new model 309, previous model 264, FLASH CREST about 194.',
    ] },
    'At 10,000, that meant 45 more reports caught and 44.6% fewer misses than the previous model. On 9,667 of those flagged days the location had no qualifying closure. We refit the previous model on the same training years and split credit for ties. These were historical comparisons. No alerts were sent.',
    'Local evidence is limited. In a separate test on the routes here, the predictor caught 3 of 5 closure hours and tended to overestimate the chance of closure. Official closures take priority. The 1–5 road rating and alerts are unchanged.',
  ]],
  ['December 18, 2026', [
    'New: a 1-hour closure model. Route cards now show a 1-hour closure chance from a new model, trained on radar rain.',
    { text: 'Tested on 365 real closures from the 2025 and 2026 storms, which it never saw in training:', list: [
      'New model: caught 254 (70%), and 1 in 35 warnings was followed by a closure.',
      'NOAA\'s FLASH: caught 250 (68%), 1 in 64.',
      'Old gauge model: caught 184 (50%), 1 in 82.',
    ] },
    'So it catches as many as NOAA\'s system with about half the false alarms, and fewer than half the old gauge model\'s. A rising number tells you more than a big one, and "About this estimate" on the card explains why.',
    'How it works: for each county barricade point the route uses, it reads radar rain and NOAA FLASH, the two nearest river gauges and the county\'s current list. An official closure still shows as a closure, not as a chance.',
    'I\'m not a hydrologist. I just got tired of guessing whether Trico was open.',
  ]],
  ['December 14, 2026', [
    'Fixed: the alert service\'s health check no longer calls the county feed down when one county record is incomplete. Incomplete records are still flagged, and texts still say "County data is incomplete".',
  ]],
  ['December 12, 2026', [
    'New: "In 1 hour" next to each route\'s current number. It uses the next hour of the radar rain outlook and the SFINCS road forecast, and says which it used: Rain only, Model only, or Rain + model.',
    'A reported closure keeps a route at 5 in the 1-hour column, because there is no forecast of when it reopens.',
    'Map: an Observed radar (latest) switch in Map layers shows the newest radar rain over the live 2D map. It shows rain, not flood depth, and hides itself when the radar is out of date.',
    'Map: numbered crossing pins stay available in every area, and the extra northern-area and dry-road labels are gone, so the map is less cluttered.',
    'Route cards got a first 1-hour closure estimate, built on river gauges. The December 18 model replaced it.',
  ]],
  ['December 2, 2026', [
    'Bridges: route cards show the measured flow at the USGS river gauges for each bridge, labeled as river flow, not water depth at the bridge.',
    'Bridges: where the live SFINCS run has a checked water level at a bridge, the card shows it. Older saved runs are never shown as current.',
    'Sources lists every USGS gauge with its latest reading.',
    'Phone map: the panel at the bottom can be dragged up and down and snaps to set heights, and the map buttons no longer crowd each other.',
  ]],
  ['November 12, 2026', [
    'Map, Live: the Live scenario now shows the live all-route model, three model areas with 6.25 m cells on the roads, covering every route instead of only the strip along the Santa Cruz. If no model area has a run from the last 3 hours, the 100 m river run shows instead and the run note says why.',
    'Flood simulator, storyline: the Crossings tab on the Map lists when modeled water reaches each road and crossing in the run you loaded, how deep it gets and when it clears. Tap one to jump to that moment and place.',
    'Flood simulator, playback: a line under the readouts says what is under water as the run plays, and a speed button switches between 1×, 2×, 4× and half speed.',
    'Flood simulator, water: on the saved and what-if runs the water is drawn with soft edges when zoomed out. Zoom in and the model\'s own 100 m squares show again.',
  ]],
  ['November 11, 2026', [
    'New: hour by hour. The best-route card and every route screen show the SFINCS forecast of water over that road for each coming hour. River gauges, rain gauges and closures are live readings with no forecast, so they are not in the strip.',
    'New: a tab bar on every screen with Routes, Map, Closures, Alerts and More. On a phone it sits at the bottom.',
    'The home screen starts with the rating. The check time and any feed problems sit right under it, and the long list at the bottom moved to the More tab.',
    'A new look across the app. Risk colors and wording are unchanged.',
    'Share: the best-route card has a button that sends the current rating, in the same words as the text alerts, to anyone you pick.',
    'The Map tab\'s route list gives distances in miles.',
  ]],
  ['November 6, 2026', [
    'Closures with set hours show them, for example "daily 7:00 PM to 5:00 AM AZ (overnight)", and the app says when a closure\'s timing isn\'t confirmed.',
    'When every route has a reported closure, texts say so and point you to the app for the timing.',
    'Route forecasts use the newest all-route SFINCS run, say which routes it covers, and fall back to the coarser river run where it doesn\'t.',
    'Fixed: links between routes in different areas, and a road with no height data is no longer treated like a dry one.',
    'Fixed: modeled water counts in route scores again, and the map\'s road-height comparisons are back.',
    'The alert service holds up better when two checks run at once, and names the county records that came in incomplete.',
  ]],
  ['November 5, 2026', [
    'Back: SFINCS road flood forecast on every route. The hourly SFINCS run is compared with the lidar road surface along the whole route, not only the listed crossings. When it shows water over a road during the forecast hours, that route\'s number goes up and the route screen says where, how deep and when. It can raise a number but never lower one.',
    'The Map tab lists every route with water over the road at the hour shown, for the live run and the saved runs.',
    'Texts and push alerts use the SFINCS road forecast too, so they give the same number as the app.',
  ]],
  ['November 3, 2026', [
    'New: the Map tab works like a maps app. Full-screen map with search, Layers, zoom and fit buttons, the model run\'s time along the bottom, and routes in a side panel (a sheet at the bottom on a phone).',
    'Map layers: 2D or 3D; street map, OpenStreetMap, satellite or terrain; SFINCS, HAND or combined water.',
    'The all-route SFINCS run shows on the map in 2D and 3D, covering Avra Valley, Brawley Wash, Picture Rocks and Gates Pass.',
    'Flood simulator: a Scenarios list (live, saved runs, and 100-year and 1,000-year storms), a Crossings list of water over each road hour by hour, live readouts, and a timeline you can drag.',
    'Graphics: Low, Medium, High or Ultra, picked from your device, or set it yourself in Map layers.',
    'Phone map: the time bar folds to one row, and a button hides most or all of the controls so the map fills the screen.',
    '3D loads in the background while the 2D map keeps working, with a progress card and a Stay in 2D button.',
    'Error reports: when the app hits an error or freezes, it sends a short report with no location or personal details. Privacy & terms explains it.',
  ]],
  ['November 2, 2026', [
    'Modeled water is marked with one note you can dismiss, shown once per visit, plus the wording already on screen.',
  ]],
  ['November 1, 2026', [
    'New: accessible colors on every map icon, visible Back and Refresh labels, a 3-step guide, heights in feet, and coverage and gauge tracking for every location on a route.',
    'New: Road closures list, one-tap driver reports, instant closure alerts you can turn on, and the app now opens with the last check when there is no signal.',
    'Fixed: road closures now show at the top of the screen and on the map, and a closed route no longer offers directions.',
    'New: closures and utility work from TransView are checked against each route line. County barricades count only on the part of a road the route uses.',
    'Changed: a county closure anywhere along a route now counts, not only near a listed crossing. Proceed with Caution alone is now a 2, and distant gauges no longer raise it; a live sign at the road brings it back to a 3 or more. Where we know the road height, the flood model is compared with the road itself.',
    'New: I-10 underpasses at Marana, Orange Grove, Grant and Speedway. Each gets the usual 1 to 5 number from nearby rain gauges, county closures and flood alerts. We have not found a public water sensor in any of them.',
    'New: the HAND flood model. Where NOAA\'s stream data matches a crossing, you can see how high forecast flow is estimated to reach, with a map of the estimated area. It\'s an estimate, not a reading.',
    'HAND adds to the number your other sources gave: 1 point on the Santa Cruz, half a point on washes, so you may see a number like 1.5. It never lowers a number, and it doesn\'t change a crossing where a river gauge is reporting.',
    'Texts and push alerts don\'t use HAND yet, so they can show a different number than the app.',
    'Saved routes: keep your favorites on this phone.',
    'The app now shows when it last checked, and it recovers better when one gauge or source stops answering.',
    'What\'s new: this page.',
  ]],
  ['October 31, 2026', [
    'Text alerts are in beta and reach phones on Verizon\'s towers. Everyone else can join the waitlist or use free push alerts.',
    'Fixed gaps in county closure coverage and stuck data feeds.',
    'Picture Rocks routes, custom alert times and days, the Help fill the gaps form, and the FLOODplain name.',
  ]],
];

// Each item as { text, list }, so a plain sentence and a sentence with a list read the same way.
export const updateItems = (items) => items.map((t) => (typeof t === 'string' ? { text: t } : t));
