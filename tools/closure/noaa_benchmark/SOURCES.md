# What published work says about NOAA's flood tools

For the **1-hour predictor** benchmark (percent chance of closure, not the 1 to 5 scorecard). Read Jan 1, 2027. These set each tool's published setting and tell us what level of skill is normal.

| Tool | Published result | Setting | Truth used | Source |
|---|---|---|---|---|
| FLASH CREST unit streamflow | best range for the Southwest | 4.0 to 4.5 m³/s/km² | flash flood reports, 50 km grid, daily, 2018-19 | [Gourley and Vergara 2021](https://repository.library.noaa.gov/view/noaa/67668/noaa_67668_DS1.pdf) |
| FLASH SAC-SMA | best range for the Southwest | 1.5 m³/s/km² | same | same |
| FLASH hydrophobic | best range for the Southwest | above 10.5 m³/s/km² | same | same |
| Rain vs flash flood guidance | best for the Southwest | 200%, 1 h | same | same |
| FLASH CREST | caught 76%, 39% of alarms false | 400 cfs/mi² (4.4 m³/s/km²) | 190 reviewed cases, Great Lakes, 2016-22 | [NWS TA 23-01](https://www.weather.gov/media/crh/publications/TA/TA_2301.pdf) |
| Rain rarity (ARI) | 10, 50 or 100 years, depending on the study | see source | storm reports, Southwest | [Herman and Schumacher 2018](https://repository.library.noaa.gov/view/noaa/48331/noaa_48331_DS1.pdf), [James and Schumacher 2024](https://repository.library.noaa.gov/view/noaa/65900/noaa_65900_DS1.pdf) |
| HRRR rain, 0 to 1 h | best of the rain products tested in the Southwest | 2-year 1 h rain | storm reports, 40 km, 2015-21 | James and Schumacher 2024 |
| National Water Model, no gauge nearby | caught a median 10% of high flows 1 hour ahead, 0% after hour 5 | high flow | about 7,500 USGS gauges, 2019-24 | [Quintero and others 2026](https://iro.uiowa.edu/esploro/outputs/journalArticle/Evaluation-of-Short-Range-Streamflow-Forecasts-at/9985183138002771) (abstract) |
| NWS flash flood warnings, national | caught 85 to 89%, 33 to 39% false, 61 to 68 min lead | as issued | storm reports, to 2021 | [Martinaitis and others 2023](https://repository.library.noaa.gov/view/noaa/49256/noaa_49256_DS1.pdf) |
| MRMS radar rain | about twice too wet in Phoenix monsoon storms | | 365 gauges, 2015-19 | [Mascaro and Hopper](https://vlab.noaa.gov/documents/17693946/20119013/CP+Arizona+State+PHX+Mascaro+Hopper+19-5+Final.pdf) |

No study was found that scored FLASH, HRRR or NWS warnings against road closures.

## Tucson's own warnings, already labeled

Iowa State's archive matches every Tucson-office flash flood warning to storm reports ([IEM Cow](https://mesonet.agron.iastate.edu/cow/), read Jan 1, 2027; yearly figures in `fetch/nws_warnings_iem_scores.json`):

| Year | Warnings | Reports caught | Warnings with no report | Lead |
|---|---:|---:|---:|---:|
| 2021 | 170 | 64% | 77% | 52 min |
| 2022 | 165 | 56% | 81% | 73 min |
| 2023 | 14 | 100% (2 reports) | 86% | 78 min |
| 2024 | 102 | 70% | 82% | 65 min |
| 2025 | 70 | 57% | 76% | 53 min |
| 2026 | 256 | 70% | 66% | 82 min |

Storm reports aren't road closures, so these figures are context. The deciding score uses the county's closures.
