# SMOGGUARD • run of 2026-12-20

| Stage | Status | Evidence |
|---|---|---|
| 0 | Verified | reports/gpu.json, nvidia.txt. Windows application control rejected components of the initial package set. Compatible sklearn 1.7.2, GDAL's OSM driver and explicit conditional autoregression used. |
| 1 | Core complete, optional access limited | Original 3,773 checked archives audited before training. Another 389 GCU files audited separately after selection. See reports/manifest.json, openAQ.jsonl, regional.jsonl, audit.csv, overlap.csv, seasons.csv. |
| 2 | Frozen | data/processed/features.parquet, reports/splits.csv and feature_coverage.csv. |
| 3–7 | Complete | 61 candidate configurations, 3 forward splits. CUDA checks and logged fits. No large transformer or graph training justified. |
| 8 | Primary test locked | configs/locked.json, artifacts/metrics/test.json and external.json. No tuning on either. E4 and E5 unavailable. |
| 9 | Complete | artifacts/explanations, artifacts/figures and reports/missed.csv. |
| 10 | Planning scenario | Geofabrik, WorldPop, WorldCover, EDGAR and district layers. No interpolated PM surface. |
| 11 | Local build | React, MapLibre and FastAPI. |
| 12 | Verification | See README and reports for tests and limitations. |

The frozen primary cohort excludes 6135351. Keep separate from the subsequent transfer study. Resume against the cached snapshot only. Do not append new dates to a locked evaluation. No credentials supplied for Earth Engine, direct Copernicus ADS or OpenAQ v3. The public historical S-NPP country files end in 2025. NOAA-20 coverage is a recent snapshot only.

## Completion check • 13:07 PKT

- Verified 4,162 ground objects and 46 regional files. The four regional CAMS cells each have 1,592 days. See regional_cams.csv.
- Ten backend, scientific integrity and replay tests passed. Chrome desktop/mobile workflow passed with a rendered MapLibre worker. See reports/tests.log and reports/browser.log.
- Confirmed FastAPI returned 5 sites, 61 validation configurations, the 635-row test and two nominal forecasts for 2026-12-21. The server started on 127.0.0.1:8000.
- Saved 153 source and artifact hashes in reports/checkpoints.json. Cached predictions reproduce the same development selection. See reports/RESULTS.md and reports/METHODS.md for remaining access and scientific limitations.

## District extension · 20 December 2026

- Inspected all 153 saved checkpoint hashes before editing. All matched. Existing station models, source data and independent results remain frozen.
- Reconciled D−5 eligibility and validation-based intervals against raw timestamps and configuration. Investigating additional public station records and independent gridded meteorology in separate directories.
- Screened 161 additional public archive prefixes in the catalog near Hawanama listings, found 47 in-district PM2.5 candidates. Download resume verifies checksums and preserves earlier files.
- Built the 90-cell grid, matched 25 GFS and 6 CAMS centers, acquired a pre-issue CAMS outlook, and tested GPU candidate training on a small sample. District predictors contain no ground readings. Split and model-selection rule saved in configs/district.json.
- Audited 12,040 additional PM files from 47 Hawanama locations. 44 had qualifying days. Trained on 8,281 station-days, with 3,350 forward validation predictions. Held 114 late labels out of development. Preserved the original five-site study.
- Completed nested leave-one-station-out selection and independent temporal evaluation. RTX 4050 utilization averaged 28.4% and peaked at 93% across 249 samples. Selected XGBoost by development MAE. The 2,134 held-out rows showed weak spatial discrimination and severe underprediction above 300 µg/m³. Retained experimental labeling and withheld spatial probability and kriging.
- Exported 82 dated seven-band GeoTIFFs, station and coverage layers and clipped grid polygons. Only 21 December has a pre-issue CAMS forecast. The two requested historical offset series had no usable values. Punjab EPA hourly history, complete historical fire vintages and authenticated satellite retrieval remain outstanding.
- Integrated map controls, regional comparison, monitoring gaps and weighted district scenarios. Tested the production build and backend. All 17 Python tests and both Chrome workflows passed. Verified original source files, 128 frozen station hashes and 12,380 district source records. Confirmed the training command resumed without new fits.
- Saved the district manifest separately in reports/district/checkpoints.json. Development-only blends remain candidates for a future evaluation on new dates. See [district findings and replay instructions](DISTRICT.md).
## Final session
- Verified district and frozen station checkpoints. New work is isolated under hybrid paths. No external downloads or new scoring on the previously examined October–December test.
- Compare E1, E2 and E3 on the two existing forward development windows, plus whole-cell exclusions. Select lowest chronological MAE among approaches improving E1 spatial anomaly MAE, requiring improved held-cell MAE and anomaly MAE over E1 before replacement. Restrict interpolation to 25 km. Keep E1 outside support.
- Screened all 52 locations for 21 December. Of 29 with a D−5 reading, 26 met the pooled temporal rule and two qualified for the frozen station models. Model Town B had four of the ten required history days.
- Completed the bounded ridge and GPU tree comparisons using development data only. Selected E3 at 0.50. Common-record forward MAE 22.88, RMSE 34.31 and R² 0.508. Held-cell MAE 27.12, RMSE 41.91 and R² 0.266. The within-day baseline remains stronger than E3. No new independent performance claim.
- Generated 82 hybrid GeoJSONs. Added map-first public overview, place search, detailed layers, selected-model priority scenarios, validation charts and data inventory. Preserved prior checkpoint files and code. See HYBRID.md for paths and execution details.
- Built the production frontend and verified the running application. All 21 Python tests and 3 Chrome workflows passed, including mobile, station replay, cell exclusion and 82 map downloads. Verified old and new data and model checkpoints.
