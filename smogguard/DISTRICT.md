# Lahore District PM2.5 study

Snapshot prepared 20 December 2026. All dates use Asia/Karachi (UTC+5). The nominal issue is local midnight for the next 24 hours. All PM2.5 means, errors and interval widths are in µg/m³.

**The district map is experimental.** It captures some day-to-day variation. On the independent test, the model could not reliably distinguish which monitored cells were more polluted on a given day. Use the map to inspect inputs, compare regional conditions and plan where to collect more observations. Local alerts, confirmed hotspots and verified exposure counts would exceed the evidence.

[Open the dashboard](http://127.0.0.1:8000/) · [Preview](artifacts/district/dashboard.png) · [Validation figure](reports/district/validation.png) · [Per-site errors](reports/district/site_errors.csv) · [Date inventory](reports/district/dates.csv)

## What the original experiment established

The [original archive audit](reports/audit.csv) counted 4,162 files, 122,325 valid ground observations and 3,185 qualifying station-days at five sites. After features and release checks the primary fit used 733 station-days on 503 dates. Three expanding folds within development used 357, 549 and 592 fitting rows, with 185, 46 and 137 validation rows (368 total). Five late labels were purged. The primary test covered 635 station-days on 403 dates from 1 November 2025 through 16 December 2026. A separate transfer check at GCU covered 258 station-days. Its MAE was 34.70 and precision 68.48%.

The [61 configurations](artifacts/metrics/validation.csv) include 37 regression and 24 classification candidates. They cover persistence and weekly persistence, linear and logistic regression, conditional log ARIMA, SARIMA and SARIMAX, random forest, Extra Trees, SVR and SVC, histogram gradient boosting, LightGBM, XGBoost, CatBoost and PyTorch LSTM, GRU and TCN with 3, 7 and 14 days of history. See the [fit ledger](reports/training.jsonl) and [method details](reports/METHODS.md).

The [frozen regression](configs/locked.json) weights Extra Trees at 75% and linear regression at 25%. CatBoost classifies daily means above 150 with a score strictly above 0.34. D−5 persistence MAE was 38.99. **Nine of ten minimum targets passed.** RMSE missed by 1.11. These results apply to the original station test alone.

| Metric | Station test | Minimum | Original desired |
|---|---:|---:|---:|
| R² | 0.793 | ≥0.75 | ≥0.85 |
| MAE | 29.81 | ≤30 | ≤20 |
| RMSE | 41.11 | ≤40 | ≤30 |
| MAE improvement | 23.55% | ≥10% | ≥20% |
| Accuracy | 90.24% | ≥85% | ≥90% |
| Precision | 83.98% | ≥80% | ≥85% |
| Recall | 91.10% | ≥85% | ≥90% |
| F1 | 0.874 | ≥0.82 | ≥0.87 |
| Balanced accuracy | 90.41% | ≥80% | ≥85% |
| ROC-AUC | 0.960 | ≥0.85 | ≥0.90 |

### Why the dashboard shows two eligible stations

The [daily aggregation](src/data/audit.py) requires 18 populated hourly bins. The [feature logic](src/features/build.py) also checks when the input files became available. The [OpenAQ archive](https://docs.openaq.org/aws/about) publishes daily files with a delay and can backfill them. The pipeline uses the latest file modification time among contributing observations as a conservative release bound. After the 72-hour delay, files often arrive seconds beyond midnight on D−4. That makes D−5 the first dependable fixed lag. This snapshot cannot establish why a device stopped supplying values.

| Original location | Evidence at nominal issue 21 December 2026 |
|---|---|
| Barki 4515157 | 16 December mean 259.20 released 20 December at 00:00:33 PKT. Eligible. |
| GCU 6135351 | 16 December mean 242.46 released 20 December at 00:00:29 PKT. Eligible. |
| ARC 6125629 | Last qualifying day 5 December 2026. |
| Clarity 1894641 | Last qualifying day 31 August 2026. |
| US Diplomatic Post 8664 | Last qualifying day 17 February 2025. Final valid hour 18 February. Later files contain −999 sentinels. |

Only the midnight hour was present for 17 December at Barki and GCU. A single recent reading cannot supply a daily lag. The two forecast markers preserve the original eligibility rules. Additional reporting sites contribute separate observation markers.

The station intervals use the 90th percentile of absolute validation errors within three prediction ranges. Half-widths are 33.67 at or below 75, 62.50 above 75 through 150 and 157.29 above 150. The largest range spans up to 314.58 after flooring the lower endpoint at zero. Among 33 validation observations above 300 the mean observed value was 396.49 and the mean prediction was 219.57. Severe misses drive the wide upper band. [Station test coverage](reports/RESULTS.md) was 95.75% with mean width 181.64. Calibration shares development predictions with selection and offers no guarantee on a future episode.

## Ground data and covariates

A targeted search around [OpenAQ Hawanama records](https://explore.openaq.org/locations/6135323) screened 161 additional archive IDs. This was a partial search without authenticated v3 discovery. Of 47 additional in-boundary PM2.5 locations, 44 had qualifying days. All 47 are listed as stationary AirVisual sensors provided by Hawanama under CC BY 4.0. See [individual attribution](reports/district/metadata.csv), [station audit](reports/district/stations.csv) and [source ledger with SHA-256 hashes](reports/district/sources.jsonl).

The new cohort contains 12,040 files, 257,794 valid measurements and 10,529 qualifying station-days. Identity, coordinates, units, duplicates, sign and coverage were checked. There were no exact duplicates and 232 hourly means above 500 were retained. Sensor bias, humidity effects and shared provider errors remain possible. The sensor network lacks independent reference-grade calibration in this test. Only measured PM2.5 supplies labels.

The [Hawanama public catalog](https://hawanama.org/api/v1/open) also contains modeled products, which are excluded from labels. The [Punjab EPA portal](https://aqi.punjab.gov.pk/) did not yield a verified historical hourly export with site identities, timestamps, units, quality flags and publication history. The existing 2023 Lahore emissions report remains background material. Source history and attribution for reused files are in the [original manifest](reports/manifest.json).

| Input | Coverage and use |
|---|---|
| Weather | 25 sampled [GFS](https://open-meteo.com/en/docs/gfs-api) centers at roughly 13 km using [previous runs](https://open-meteo.com/en/docs/previous-runs-api) with a 48-hour offset per valid hour. Temperature, humidity, wind components, speed, radiation, pressure and precipitation enter the model. Central ERA5 boundary layer height, temperature and humidity enter at D−8. Day-of-year sine and cosine represent seasonality. |
| Atmospheric background | Six [CAMS Global](https://open-meteo.com/en/docs/air-quality-api) centers at 0.4° supply D−3 PM2.5, dust, nitrogen dioxide and modeled aerosol optical depth. Historical archive values may have been revised. Archived inputs are a replay with assumed delays. |
| Surface and emissions | ESA WorldCover 2021 at 10 m supplies cell fractions for built land, cropland and vegetation. EDGAR 2022 supplies the nearest 0.1° annual emissions value. Static inventories cannot capture daily changes. |
| Planning context | Current OpenStreetMap roads, industrial proximity and share, 310 schools and 214 hospitals, and WorldPop 2020 population pixel centers at roughly 1 km. The current map snapshot is excluded from historical fitting. Coverage of facilities can be incomplete. |
| Fire activity | Existing FIRMS VIIRS annual data cover 2019–25. 2026 country archive requests returned 404. The recent NOAA-20 snapshot supports a 21 December screening indicator only. It weights fire radiative power within 200 km between 48 and 24 hours before issue by wind alignment and distance. Other dates are unknown. Historical release times were insufficient for fitting. |
| Satellite products | An [optional grid exporter](src/district/earthengine.py) targets quality-filtered MAIAC 550 nm AOD, Sentinel-5P OFFL NO₂, SO₂, CO and aerosol index, and masked 2023 VIIRS lights. Earth Engine authorization and EE_PROJECT were unavailable. These fields remain untested and excluded. Use the [authentication instructions](README.md#optional-authenticated-providers) and run python -m src.district.earthengine 2026-09-01 2026-09-02 in the authorized environment before checking coverage and release latency. |

### CAMS comparison

The [separate CAMS forecast](artifacts/district/cams-2026-12-21.geojson) averages 24 hourly values for 21 December from a snapshot retrieved 20 December at 11:20:30 UTC, before nominal issue. Its six native grid footprints are clipped to Lahore. The provider initialization time is unknown. This date has no verifying daily ground observations yet.

A [historical offset check](data/district/cams_offset_check.json) at the central location returned zero usable values out of 936 hours for each of the one-day and two-day offsets from 12 November through 20 December. The dashboard disables CAMS on dates lacking a pre-issue snapshot. An archived forecast comparison still requires accessible runs with verified initialization times, for example through [Copernicus ADS](https://ads.atmosphere.copernicus.eu/) with an authorized token and accepted terms. The D−3 carry benchmark below repeats older modeled concentrations. It cannot establish skill over a real CAMS forecast or ground persistence.

## Spatial design and validation

The generalized geoBoundaries polygon covers 1,674.40 km² in UTM zone 43N. [Grid comparison](reports/district/scale.csv) found development monitors in 30 of 311 cells at 2.5 km, 17 of 90 at 5 km and 7 of 29 at 10 km. The chosen 5 km grid retains land-cover differences and avoids implying street-level detail. Multiple cells share coarse atmospheric inputs. The grid spacing describes planning areas only.

The [district model](src/district/models.py) has no PM2.5 monitor lag, nearby reading, station identifier, residual surface or observation-derived feature. It fits the new cohort separately. Each measured cell-day has equal total fitting weight. The reported errors weight each station-day equally. The [study configuration](configs/district.json) fixes the selection rule and split.

- Development used 8,281 station-days over 310 dates with 114 late releases excluded before 1 October 2026. Two forward validation windows covered 15 January–28 February and 1 July–25 September 2026, totaling 3,350 rows on 131 dates. Each fit used labels available by the start of that window.
- Selection minimized pooled forward MAE. Training, weighting, model selection and interval calibration were repeated separately after excluding each of 44 sites. Of 36 sites with later test observations, 34 folds selected XGBoost and two selected random forest. Other sensors can share the same cell. Leaving out one station is less demanding than holding out a whole area.
- The independent evaluation spans 1 October–16 December 2026, with 2,134 rows on 77 dates at 36 sites in 16 cells. The temporal model and the models excluding each test site were scored against the same records. The winter subset covers only 1–16 December.

| [Development candidate](reports/district/comparison.csv) | MAE | RMSE | R² |
|---|---:|---:|---:|
| XGBoost | 24.21 | 35.68 | 0.464 |
| Random forest | 24.25 | 36.92 | 0.426 |
| CatBoost | 25.96 | 37.47 | 0.408 |
| CatBoost weather and calendar | 31.33 | 40.32 | 0.315 |
| CAMS D−3 carry | 33.37 | 45.60 | 0.124 |

| [Independent evaluation](reports/district/independent.csv) | n | MAE | RMSE | R² | Bias | 90% coverage |
|---|---:|---:|---:|---:|---:|---:|
| Temporal | 2,134 | 42.64 | 59.26 | 0.385 | −12.16 | 88.99% |
| Station excluded + temporal | 2,134 | 43.34 | 59.79 | 0.374 | −11.21 | 89.41% |
| Temporal, December | 439 | 61.62 | 85.61 | 0.061 | −30.52 | 76.77% |
| Station excluded, December | 439 | 61.59 | 85.04 | 0.073 | −26.07 | 81.55% |
| Temporal, observed above 300 | 90 | 174.65 | 181.56 | −13.991 | −174.65 | 3.33% |
| Station excluded, observed above 300 | 90 | 174.23 | 181.20 | −13.932 | −174.23 | 8.89% |

Bias is prediction minus observation. Site-specific exclusion MAE ranged from 16.17 to 80.66. CAMS D−3 carry MAE was 70.62. The district estimates miss the station regression thresholds. There is no validated district probability raster. At the same three concentration cutoffs as the original study, the new empirical half-widths are 32.82, 71.15 and 111.27. Mean temporal interval width was 176.59. Coverage failed severely during extreme pollution.

**Local differences are the limiting factor.** For days with at least three monitored cells, average within each cell and subtract the daily mean across those cells separately from measurements and predictions. Across [1,049 cell-days](reports/district/anomalies.csv), predicting zero local difference gave MAE 19.60. Temporal predictions gave 20.98 (R² −0.112) and station-excluded predictions gave 20.08 (R² 0.002). This diagnostic uses observations for evaluation only. With sparse occupied cells and weak [development spatial performance](reports/district/development_anomalies.csv), residual interpolation and kriging were deferred.

### Compute and development-only improvements

The original station run logged 52.31 summed seconds on CUDA and 12.11 on CPU, including overhead. It did not record continuous device utilization. The new [500 ms GPU log](reports/district/gpu.csv) contains 249 whole-device readings from the 6,141 MiB RTX 4050 Laptop GPU. Utilization averaged 28.41% and peaked at 93%. Peak memory used was 4,974 MiB. These readings can include other processes. The [405 district fits](reports/district/fits.jsonl) excluding smoke tests used 20.87 s for 132 CUDA XGBoost fits, 79.06 s for 180 CUDA CatBoost fits and 23.12 s for 93 CPU forest fits. Prior PyTorch validation errors and limited date coverage did not justify another sequence-model search.

[Development-only probes](reports/district/development_probes.csv) reduced station validation MAE from 41.20 to 40.55 and RMSE from 67.75 to 65.36 with a 25% D−5 blend. A 10% CAMS carry blend reduced district validation MAE from 24.21 to 23.35 and RMSE from 35.68 to 34.14. [Classifier threshold checks](reports/district/development_cutoffs.csv) used the same station development rows. These exploratory variants remain undeployed. Reserve fresh dates, including a complete winter, and geographically separate reference monitors for the next evaluation.
## Reading the map and GIS files

Choose a date from 1 October through 21 December 2026. The 82 [dated folders](artifacts/district/maps) include historical replays. Earlier dates retain the station dashboard. Select a layer, adjust opacity and click a cell for its values. Station ML, measurements available at issue, later observed daily means and CAMS are distinct. Later observations never enter the issued district estimates.

- [GeoTIFF](artifacts/district/maps/2026-12-21/forecast.tif) uses EPSG:32643 with NoData −9999 outside the district. Bands 1–4 are the mean, lower endpoint, upper endpoint and full width in µg/m³. Bands 5 and 6 show binary monitoring coverage and gap. Band 7 uses 0 for missing predictors, 1 for extrapolation over 10 km from a training location and 2 for a nearer site. Bands 1–4 are masked where predictors are missing. The 100 m raster pixels repeat 5 km cell estimates to render the clipped boundary and coverage. Use the polygons for precise edges.
- [Cells](artifacts/district/maps/2026-12-21/cells.geojson), [monitoring polygons](artifacts/district/maps/2026-12-21/coverage.geojson) and CAMS use EPSG:4326. The cell field cams_pm2_5 is the D−3 background. The separate CAMS layer uses pm25. [Station records](artifacts/district/maps/2026-12-21/stations.json) include prior and actual daily means where available.
- On 21 December, 29 of 52 archived locations supplied a released qualifying D−5 value. The union of 3 km buffers covers 25.60% of the district. Of 90 cells, 30 lie beyond the 10 km warning distance measured from each cell’s representative point. Both distances are planning assumptions. Neither establishes representativeness or accuracy.

The decision tab uses adjustable weights of 40, 30, 20 and 10 by default. Divide estimated concentration by 300, population by 500,000 and combined school and hospital count by 75. For the fourth term use the larger of uncovered area fraction and interval width divided by 320. Clip each term to [0, 1], average using the selected weights and multiply by 100. These reference values are scenario choices. Monitoring priorities rank population multiplied by uncovered area fraction. The uncertainty layer shows interval widths.

The conditional screening count uses cells with estimates above 150 and status 2. It includes only population pixel centers and mapped facilities within 3 km of a qualifying site. Counts reflect co-location under an experimental scenario. They cannot establish actual personal exposure, affected patients or pupils, or a verified pollution hotspot. Even where all cells exceed the threshold, use monitoring gaps to guide field checks before deciding where to intervene.

### Local API and replay

Start the [existing server](README.md#open-the-delivered-app) from the project directory. The read-only API provides [metrics](http://127.0.0.1:8000/api/district/metrics), a [weighted scenario](http://127.0.0.1:8000/api/district/2026-12-21?weights=40,30,20,10), [TIFF](http://127.0.0.1:8000/api/district/2026-12-21/tif), [cells](http://127.0.0.1:8000/api/district/2026-12-21/cells), [coverage](http://127.0.0.1:8000/api/district/2026-12-21/coverage) and [CAMS](http://127.0.0.1:8000/api/district/2026-12-21/cams). Missing dates or layers return HTTP 404.

Run these checks in PowerShell from smogguard with the server running for the browser tests.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m scripts.verify
& $py -m src.district.verify
& $py -m pytest -q
npm.cmd --prefix frontend test
```

The [district checkpoint manifest](reports/district/checkpoints.json) is separate from the original run. Preserve it with the downloaded snapshot. The verifier compares recorded source digests, frozen station code and artifacts, district inputs, fitted models and exported files. Logs and screenshots are mutable. [Python tests](reports/district/tests.log) and [Chrome results](reports/district/browser.log) cover scientific checks, backend, layer changes, cell selection, dates and mobile layout.

For recovery of an interrupted copy, the module order under src.district is acquire, metadata, weather, grid, observations, models, evaluate, export and development. Invoke a module with the Python -m option, for example `& $py -m src.district.models`. Run the models module with --smoke before a new GPU study. Downloaded objects, per-site tables, fitted folds and completed date folders have separate checkpoints. Training checks the daily, design and configuration hashes. Completed test predictions are cached. Restore the original pre-issue CAMS snapshot if lost. A newly requested forecast cannot reproduce it. Use a separate study directory for changed inputs or methods and preserve the independent test lock.
