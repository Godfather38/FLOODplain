# NOAA scoreboard for the 1-hour predictor

Chance the county closes a crossing in the next hour. This is not the 1 to 5 scorecard.

## All of Metro

286 closures at 367 barricades in 2025 and 2026, from 22 separate storms.

**Alarm level: NWS warning volume** (4,302 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 206 of 286 | 3,125 | 12,557 | 133 min | 30 of 69 |
| National Weather Service flash flood warnings | 131 of 286 | 3,322 | 11,888 | 123 min | 28 of 69 |
| NOAA FLASH, SAC-SMA water model | 99 of 286 | 1,723 | 10,184 | 138 min | 10 of 69 |
| NOAA FLASH, CREST water model | 95 of 286 | 2,828 | 15,089 | 135 min | 14 of 69 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 91 of 286 | 2,001 | 9,702 | 141 min | 28 of 69 |
| All NOAA tools blended by us (NOAA does not publish this) | 91 of 286 | 1,736 | 7,512 | 129 min | 19 of 69 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 76 of 286 | 1,481 | 12,497 | 103 min | 16 of 69 |
| NOAA radar rain, last 3 hours | 75 of 286 | 1,846 | 13,825 | 163 min | 16 of 69 |
| NOAA FLASH, hydrophobic model | 72 of 286 | 1,975 | 9,910 | 138 min | 15 of 69 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 63 of 286 | 1,470 | 6,639 | 143 min | 19 of 69 |
| NOAA HRRR forecast rain, next hour | 45 of 286 | 2,608 | 18,429 | 62 min | 5 of 69 |
| NOAA radar rain, last hour | 43 of 286 | 1,276 | 8,382 | 165 min | 12 of 69 |
| NOAA National Water Model, flow in 1 hour | 1 of 286 | 335 | 2,200 | 210 min | 0 of 69 |

**Alarm level: half that** (2,151 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 158 of 286 | 1,842 | 6,371 | 97 min | 15 of 69 |
| NOAA FLASH, SAC-SMA water model | 73 of 286 | 1,015 | 6,127 | 151 min | 8 of 69 |
| NOAA FLASH, CREST water model | 60 of 286 | 1,296 | 5,869 | 132 min | 1 of 69 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 43 of 286 | 996 | 4,465 | 163 min | 9 of 69 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 35 of 286 | 673 | 2,948 | 167 min | 9 of 69 |
| NOAA radar rain, last 3 hours | 32 of 286 | 774 | 5,665 | 163 min | 5 of 69 |
| NOAA HRRR forecast rain, next hour | 27 of 286 | 1,135 | 8,365 | 62 min | 3 of 69 |
| All NOAA tools blended by us (NOAA does not publish this) | 26 of 286 | 617 | 2,452 | 80 min | 7 of 69 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 22 of 286 | 667 | 5,542 | 116 min | 3 of 69 |
| NOAA radar rain, last hour | 20 of 286 | 631 | 4,137 | 180 min | 3 of 69 |
| NOAA FLASH, hydrophobic model | 19 of 286 | 759 | 3,553 | 79 min | 3 of 69 |
| NOAA National Water Model, flow in 1 hour | 0 of 286 | 44 | 307 |  | 0 of 69 |

**Alarm level: double that** (8,604 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 241 of 286 | 5,453 | 25,369 | 173 min | 45 of 69 |
| All NOAA tools blended by us (NOAA does not publish this) | 179 of 286 | 4,536 | 21,597 | 144 min | 36 of 69 |
| NOAA FLASH, CREST water model | 154 of 286 | 5,939 | 41,011 | 160 min | 26 of 69 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 151 of 286 | 4,650 | 25,029 | 162 min | 32 of 69 |
| NOAA radar rain, last 3 hours | 149 of 286 | 4,511 | 35,692 | 180 min | 24 of 69 |
| National Weather Service flash flood warnings | 146 of 286 | 4,040 | 21,841 | 128 min | 30 of 69 |
| NOAA FLASH, hydrophobic model | 140 of 286 | 4,395 | 25,344 | 152 min | 25 of 69 |
| NOAA FLASH, SAC-SMA water model | 136 of 286 | 3,523 | 21,844 | 163 min | 23 of 69 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 129 of 286 | 3,763 | 31,743 | 144 min | 30 of 69 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 113 of 286 | 3,389 | 15,590 | 165 min | 27 of 69 |
| NOAA radar rain, last hour | 105 of 286 | 3,317 | 22,148 | 174 min | 23 of 69 |
| NOAA HRRR forecast rain, next hour | 96 of 286 | 5,934 | 43,756 | 191 min | 24 of 69 |
| NOAA National Water Model, flow in 1 hour | 19 of 286 | 867 | 7,134 | 116 min | 0 of 69 |

**live model (47 weights) against each tool, NWS warning volume**

| Tool | Extra closures, same flagged days | 95% range | Extra closures, same flagged hours | 95% range |
|---|---:|---:|---:|---:|
| NOAA FLASH, CREST water model | +99 | 47 to 159 | +122 | 61 to 189 |
| NOAA FLASH, SAC-SMA water model | +76 | 25 to 142 | +99 | 40 to 174 |
| NOAA FLASH, hydrophobic model | +86 | 33 to 148 | +117 | 51 to 190 |
| NOAA FLASH, 1 h rain vs flash flood guidance | +98 | 21 to 186 | +109 | 24 to 208 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | +91 | 14 to 181 | +96 | 18 to 187 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | +82 | 13 to 164 | +130 | 49 to 226 |
| NOAA radar rain, last hour | +102 | 21 to 195 | +134 | 45 to 234 |
| NOAA radar rain, last 3 hours | +84 | 25 to 153 | +133 | 52 to 225 |
| NOAA HRRR forecast rain, next hour | +147 | 60 to 247 | +176 | 78 to 287 |
| NOAA National Water Model, flow in 1 hour | +168 | 78 to 266 | +186 | 86 to 296 |
| National Weather Service flash flood warnings | +76 | 10 to 153 | +64 | 2 to 134 |
| All NOAA tools blended by us (NOAA does not publish this) | +60 | 19 to 109 | +70 | 22 to 128 |

## The app's own routes

10 closures at 25 barricades in 2025 and 2026, from 4 separate storms.

**Alarm level: NWS warning volume** (4,302 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 6 of 10 | 175 | 588 | 154 min | 0 of 3 |
| NOAA HRRR forecast rain, next hour | 4 of 10 | 171 | 1,279 | 33 min | 0 of 3 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 2 of 10 | 112 | 925 | 34 min | 0 of 3 |
| NOAA FLASH, CREST water model | 0 of 10 | 54 | 285 |  | 0 of 3 |
| NOAA FLASH, SAC-SMA water model | 0 of 10 | 82 | 507 |  | 0 of 3 |
| NOAA FLASH, hydrophobic model | 0 of 10 | 89 | 443 |  | 0 of 3 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 0 of 10 | 71 | 307 |  | 0 of 3 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 0 of 10 | 95 | 492 |  | 0 of 3 |
| NOAA radar rain, last hour | 0 of 10 | 45 | 324 |  | 0 of 3 |
| NOAA radar rain, last 3 hours | 0 of 10 | 80 | 637 |  | 0 of 3 |
| NOAA National Water Model, flow in 1 hour | 0 of 10 | 7 | 32 |  | 0 of 3 |
| National Weather Service flash flood warnings | 0 of 10 | 185 | 723 |  | 0 of 3 |
| All NOAA tools blended by us (NOAA does not publish this) | 0 of 10 | 114 | 523 |  | 0 of 3 |

**Alarm level: half that** (2,151 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 5 of 10 | 99 | 263 | 9 min | 0 of 3 |
| NOAA HRRR forecast rain, next hour | 4 of 10 | 78 | 621 | 33 min | 0 of 3 |
| NOAA FLASH, CREST water model | 0 of 10 | 19 | 88 |  | 0 of 3 |
| NOAA FLASH, SAC-SMA water model | 0 of 10 | 40 | 293 |  | 0 of 3 |
| NOAA FLASH, hydrophobic model | 0 of 10 | 42 | 179 |  | 0 of 3 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 0 of 10 | 20 | 120 |  | 0 of 3 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 0 of 10 | 46 | 244 |  | 0 of 3 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 0 of 10 | 49 | 381 |  | 0 of 3 |
| NOAA radar rain, last hour | 0 of 10 | 19 | 132 |  | 0 of 3 |
| NOAA radar rain, last 3 hours | 0 of 10 | 38 | 283 |  | 0 of 3 |
| NOAA National Water Model, flow in 1 hour | 0 of 10 | 0 | 0 |  | 0 of 3 |
| All NOAA tools blended by us (NOAA does not publish this) | 0 of 10 | 36 | 159 |  | 0 of 3 |

**Alarm level: double that** (8,604 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 7 of 10 | 265 | 2,138 | 54 min | 0 of 3 |
| live model (47 weights) | 7 of 10 | 323 | 1,309 | 313 min | 0 of 3 |
| NOAA HRRR forecast rain, next hour | 4 of 10 | 363 | 2,780 | 154 min | 0 of 3 |
| NOAA FLASH, SAC-SMA water model | 3 of 10 | 165 | 1,022 | 54 min | 1 of 3 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 3 of 10 | 303 | 1,487 | 13 min | 0 of 3 |
| All NOAA tools blended by us (NOAA does not publish this) | 3 of 10 | 310 | 1,506 | 53 min | 0 of 3 |
| NOAA National Water Model, flow in 1 hour | 2 of 10 | 17 | 151 | 54 min | 0 of 3 |
| National Weather Service flash flood warnings | 2 of 10 | 240 | 1,287 | 54 min | 0 of 3 |
| NOAA FLASH, CREST water model | 0 of 10 | 126 | 838 |  | 0 of 3 |
| NOAA FLASH, hydrophobic model | 0 of 10 | 199 | 1,217 |  | 0 of 3 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 0 of 10 | 218 | 905 |  | 0 of 3 |
| NOAA radar rain, last hour | 0 of 10 | 181 | 1,170 |  | 0 of 3 |
| NOAA radar rain, last 3 hours | 0 of 10 | 252 | 2,027 |  | 0 of 3 |

**live model (47 weights) against each tool, NWS warning volume**

| Tool | Extra closures, same flagged days | 95% range | Extra closures, same flagged hours | 95% range |
|---|---:|---:|---:|---:|
| NOAA FLASH, CREST water model | +5 | -0 to 11 | +6 | 0 to 12 |
| NOAA FLASH, SAC-SMA water model | +3 | -2 to 9 | +6 | -0 to 11 |
| NOAA FLASH, hydrophobic model | +6 | 0 to 12 | +6 | 0 to 12 |
| NOAA FLASH, 1 h rain vs flash flood guidance | +6 | 0 to 12 | +6 | 0 to 12 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | +5 | 0 to 10 | +6 | 0 to 12 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | +2 | -3 to 9 | +5 | 0 to 10 |
| NOAA radar rain, last hour | +6 | 0 to 12 | +6 | 0 to 12 |
| NOAA radar rain, last 3 hours | +6 | 0 to 12 | +6 | 0 to 12 |
| NOAA HRRR forecast rain, next hour | +2 | -3 to 9 | +2 | -3 to 9 |
| NOAA National Water Model, flow in 1 hour | +0 | -3 to 3 | +0 | -3 to 3 |
| National Weather Service flash flood warnings | +6 | 0 to 12 | +6 | 0 to 12 |
| All NOAA tools blended by us (NOAA does not publish this) | +5 | 0 to 10 | +6 | 0 to 12 |

## Whole county

365 closures at 526 barricades in 2025 and 2026, from 25 separate storms.

**Alarm level: NWS warning volume** (4,302 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 238 of 365 | 3,811 | 14,551 | 112 min | 39 of 96 |
| National Weather Service flash flood warnings | 165 of 365 | 4,536 | 16,403 | 116 min | 33 of 96 |
| All NOAA tools blended by us (NOAA does not publish this) | 115 of 365 | 2,604 | 11,525 | 90 min | 35 of 96 |
| NOAA FLASH, SAC-SMA water model | 112 of 365 | 2,521 | 14,344 | 129 min | 10 of 96 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 111 of 365 | 2,438 | 12,145 | 135 min | 45 of 96 |
| NOAA FLASH, CREST water model | 98 of 365 | 3,224 | 16,982 | 131 min | 16 of 96 |
| NOAA radar rain, last 3 hours | 91 of 365 | 2,745 | 20,020 | 141 min | 28 of 96 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 87 of 365 | 1,749 | 14,478 | 98 min | 27 of 96 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 85 of 365 | 1,826 | 8,518 | 124 min | 36 of 96 |
| NOAA FLASH, hydrophobic model | 84 of 365 | 2,581 | 13,180 | 116 min | 27 of 96 |
| NOAA radar rain, last hour | 55 of 365 | 1,601 | 10,418 | 134 min | 24 of 96 |
| NOAA HRRR forecast rain, next hour | 54 of 365 | 3,994 | 27,824 | 56 min | 10 of 96 |
| NOAA National Water Model, flow in 1 hour | 1 of 365 | 411 | 2,814 | 210 min | 0 of 96 |

**Alarm level: half that** (2,151 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 175 of 365 | 2,207 | 7,261 | 89 min | 19 of 96 |
| NOAA FLASH, SAC-SMA water model | 85 of 365 | 1,502 | 8,596 | 138 min | 8 of 96 |
| NOAA FLASH, CREST water model | 63 of 365 | 1,450 | 6,525 | 110 min | 3 of 96 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 53 of 365 | 1,183 | 5,483 | 103 min | 19 of 96 |
| NOAA radar rain, last 3 hours | 44 of 365 | 1,094 | 7,788 | 100 min | 17 of 96 |
| All NOAA tools blended by us (NOAA does not publish this) | 37 of 365 | 934 | 3,840 | 64 min | 13 of 96 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 35 of 365 | 792 | 3,518 | 167 min | 9 of 96 |
| NOAA HRRR forecast rain, next hour | 33 of 365 | 1,874 | 13,119 | 54 min | 7 of 96 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 22 of 365 | 735 | 6,011 | 116 min | 3 of 96 |
| NOAA FLASH, hydrophobic model | 21 of 365 | 1,009 | 4,873 | 78 min | 5 of 96 |
| NOAA radar rain, last hour | 20 of 365 | 771 | 4,983 | 180 min | 3 of 96 |
| NOAA National Water Model, flow in 1 hour | 0 of 365 | 65 | 436 |  | 0 of 96 |

**Alarm level: double that** (8,604 flagged Metro barricade-days in 2021 to 2024)

| Tool | Caught | False-alarm days | Hours flagged | Median lead | First closures caught |
|---|---:|---:|---:|---:|---:|
| live model (47 weights) | 288 of 365 | 6,863 | 30,055 | 144 min | 62 of 96 |
| All NOAA tools blended by us (NOAA does not publish this) | 236 of 365 | 6,509 | 31,826 | 137 min | 62 of 96 |
| National Weather Service flash flood warnings | 195 of 365 | 5,418 | 29,844 | 128 min | 40 of 96 |
| NOAA radar rain, last 3 hours | 191 of 365 | 6,551 | 50,595 | 159 min | 44 of 96 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | 186 of 365 | 6,253 | 33,673 | 142 min | 53 of 96 |
| NOAA FLASH, CREST water model | 172 of 365 | 7,353 | 49,270 | 142 min | 36 of 96 |
| NOAA FLASH, SAC-SMA water model | 171 of 365 | 4,882 | 29,741 | 144 min | 44 of 96 |
| NOAA FLASH, hydrophobic model | 166 of 365 | 6,043 | 34,516 | 136 min | 44 of 96 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | 152 of 365 | 4,654 | 38,927 | 142 min | 47 of 96 |
| NOAA FLASH, 1 h rain vs flash flood guidance | 148 of 365 | 4,408 | 20,907 | 144 min | 48 of 96 |
| NOAA radar rain, last hour | 139 of 365 | 4,485 | 29,578 | 145 min | 44 of 96 |
| NOAA HRRR forecast rain, next hour | 108 of 365 | 9,406 | 68,088 | 172 min | 29 of 96 |
| NOAA National Water Model, flow in 1 hour | 20 of 365 | 1,109 | 9,667 | 116 min | 0 of 96 |

**live model (47 weights) against each tool, NWS warning volume**

| Tool | Extra closures, same flagged days | 95% range | Extra closures, same flagged hours | 95% range |
|---|---:|---:|---:|---:|
| NOAA FLASH, CREST water model | +118 | 55 to 190 | +149 | 76 to 231 |
| NOAA FLASH, SAC-SMA water model | +91 | 23 to 172 | +125 | 52 to 213 |
| NOAA FLASH, hydrophobic model | +113 | 36 to 200 | +147 | 59 to 246 |
| NOAA FLASH, 1 h rain vs flash flood guidance | +100 | 9 to 206 | +114 | 17 to 227 |
| NOAA FLASH, worst rain vs guidance, 1 to 6 h | +93 | 5 to 196 | +117 | 21 to 231 |
| NOAA FLASH, rain rarity (worst of 30 min to 24 h) | +96 | 12 to 198 | +151 | 54 to 269 |
| NOAA radar rain, last hour | +108 | 11 to 221 | +151 | 47 to 269 |
| NOAA radar rain, last 3 hours | +103 | 27 to 189 | +162 | 61 to 280 |
| NOAA HRRR forecast rain, next hour | +183 | 79 to 306 | +204 | 91 to 337 |
| NOAA National Water Model, flow in 1 hour | +210 | 99 to 334 | +218 | 104 to 348 |
| National Weather Service flash flood warnings | +83 | 20 to 158 | +82 | 18 to 158 |
| All NOAA tools blended by us (NOAA does not publish this) | +61 | 4 to 124 | +91 | 23 to 167 |

