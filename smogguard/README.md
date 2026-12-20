# SMOGGUARD

**Multisource Machine Learning and Spatial Decision Support System for Smog Forecasting in Lahore, Pakistan**

[Final hybrid report](HYBRID.md) · [Public overview](artifacts/hybrid/dashboard.png) · [Detailed map](artifacts/hybrid/detailed.png) · [Validation plots](frontend/public/hybrid/validation.png)

**The default map is the experimental E3 hybrid.** Search the 52 mapped places or select a cell. Open Forecast map to compare E1, E2 and E3 or inspect an earlier station-only date. Decision support uses the hybrid for district scenarios. Model performance, Explainable AI and Data explorer contain the technical details. The original district API and TIFF files still provide E1. Hybrid files are served at /hybrid/YYYY-MM-DD.geojson.

This is a local research prototype. The dashboard serves a reproducible snapshot of station forecasts and experimental district estimates for Lahore. It includes the 21 December 2026 outlook computed on 20 December. The dates are nominal issue times, including historical replays. There is no automatic refresh or public warning service.

[District study and GIS guide](DISTRICT.md) · [District preview](artifacts/district/dashboard.png) · [Spatial validation](reports/district/validation.png)

The district map spans 1 October through 21 December 2026. Choose 21 December to compare the experimental 5 km grid with the separately captured regional CAMS forecast. The model did poorly at distinguishing local differences within a day. Use the coverage and uncertainty layers when reviewing scenarios. The station results below apply only to the original study.

[Results and limitations](reports/RESULTS.md) · [Methods and data audit](reports/METHODS.md) · [Sources](reports/manifest.json) · [Run log](PROGRESS.md) · [Dashboard preview](artifacts/figures/dashboard.png)

## Open the delivered app

Run commands from the smogguard folder in PowerShell. The existing environment and production build are ready. If the server is already listening, open [the dashboard](http://127.0.0.1:8000/) or [the API documentation](http://127.0.0.1:8000/docs) directly.

```powershell
Set-Location C:\Users\MUJAHID\Downloads\ML_project_smog_SDSS\smogguard
$py = '.\.venv\Scripts\python.exe'
& $py -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

On the Forecast map page try 2026-09-05 for four simultaneous station forecasts, 2025-11-20 for historical fire context and 2026-12-19 for recent NOAA-20 context. Switch between measured and predicted daily means. The latest ground reading always describes the full download, independent of the date selector. Click station names if markers overlap. The decision tab lets you compare adjusted priorities against the original weights.

For a single date the following command filters observations by release time, applies the fitted models and prints the next 24 h average, event score, alert and empirical range. It uses downloaded snapshots and never updates the test scores.

```powershell
& $py -m scripts.forecast 2026-12-21
& $py -m scripts.verify
& $py -m src.district.verify
& $py -m scripts.verify_hybrid
& $py -m pytest -q
```

The browser test expects the running server and local Google Chrome. The Vite development server proxies /api to port 8000. Rebuild after frontend edits.

```powershell
Set-Location frontend
npm.cmd run build
npm.cmd test
npm.cmd run dev
```

## Install in a new working directory

Tested with 64-bit Python 3.13.12 and Node 24.13.1 on Windows. The CUDA wheel is installed separately so its source and build are explicit. A CUDA-capable NVIDIA device is required for training. The local dashboard only reads files. The saved Python models are trusted local artifacts. Never deserialize untrusted replacements.

```powershell
py -3.13 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip install torch==2.11.0+cu128 --index-url https://download.pytorch.org/whl/cu128
& $py -m pip check
& $py scripts/init.py
& $py scripts/hardware.py
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

## Reproduce the experiment

Use a fresh source copy with empty data, report logs and artifacts for new downloads. Preserve the supplied run and configuration. The original measured test scores apply only to the supplied snapshot. Public sources change, especially annual and recent files. Reusing the archived data/raw directory instead of re-downloading preserves the original inputs. Start at the audit for this case. Run one stage at a time and inspect errors before proceeding.

```powershell
& $py scripts/download/ground.py
& $py -m scripts.download.regional
& $py -m scripts.download.refresh
& $py -m scripts.download.atmosphere
& $py -m scripts.verify
& $py -m src.data.audit
& $py -m src.features.build
& $py -m src.features.fire
& $py -m src.spatial.osm
```

Inspect reports/audit.csv, overlap.csv, sensors.csv, seasons.csv, splits.csv, feature_coverage.csv and artifacts/figures/audit.png before training. The S3 fetch verifies ETags and resumes by station file. Regional acquisition caches complete objects and attempts HTTP range resumes. If an annual file returns 404 the request is logged. Unavailable current-year fire days remain unknown. Weather refresh fetches a dated recent window. Use a fresh copy for a changed dataset or changed model code. Candidate checkpoints key on configuration names and a feature snapshot hash.

```powershell
$env:OMP_NUM_THREADS = '3'
& $py -m src.models.search --smoke
& $py -m src.models.search
& $py -m scripts.training.select
& $py -m scripts.evaluation.final
& $py -m scripts.evaluation.external
& $py -m src.spatial.zones
& $py -m scripts.evaluation.ablate
& $py -m scripts.evaluation.explain
& $py -m scripts.evaluation.classifier
& $py -m pytest -q
```

The search resumes from per-candidate out-of-fold Parquet files. Selection writes configs/locked.json before final evaluation. Test predictions are cached. The saved-model replay, explanation code, dates and regression checks target this experiment's selected estimators, columns and cohort. A future study with a different winner or test horizon needs a new evaluation protocol and corresponding adapters. Do not reuse this test for tuning.

To refresh only the forecast in a separate copy with the saved models, rerun ground, refresh and the audit, then scripts.forecast with the desired date. The static UI and its test tables remain on the original snapshot until rebuilt from a separate study.

## Optional authenticated providers

Copy .env.example to .env and keep it local. Do not put secrets into source, screenshots or chat.

- The public OpenAQ archive works without a key. For broader v3 discovery set OPENAQ_API_KEY from [OpenAQ Explorer](https://explore.openaq.org/) and run `& $py -m scripts.download.discover`. Review the polygon-filtered candidates before any new study.
- For Earth Engine, use a registered Google Cloud project with Earth Engine enabled, install earthengine-api in a separate environment, authenticate locally with `earthengine authenticate` and set EE_PROJECT to the project ID. Run `python -m scripts.download.earthengine 2025-11-01 2025-11-02` from this folder with pandas and python-dotenv installed. The optional exporter is unverified without access. Confirm QA, missingness and publication times before feature integration.
- Public NASA country archives and the recent global feed work without a key. The optional [FIRMS API](https://firms.modaps.eosdis.nasa.gov/api/) requires a MAP_KEY for custom queries. A direct [Copernicus ADS](https://ads.atmosphere.copernicus.eu/) request for archived runs or additional aerosol species requires a personal access token and acceptance of that dataset's terms. The current public routes do not read those two keys.
- No Punjab EPA historical station export was verified. A provider-authorized hourly file with coordinates, time zone, quality flags, units, averaging periods and release times is needed to incorporate regulatory observations.

## Files

- configs/design.json fixes issue time, station metadata, targets, dates and seed. configs/locked.json records the selected ensemble, classifier, probability cutoff and uncertainty bands.
- reports/openAQ.jsonl and regional.jsonl give the download ledger. reports/training.jsonl lists device, timing, parameters and inputs. The GPU smoke report is reports/gpu.json.
- data/interim holds observations, data/processed holds model inputs and atmospheric context, data/spatial holds GeoJSON, GeoParquet and rasters. The district and site layers are cached locally.
- artifacts/models contains three fitted production-candidate pipelines and CUDA sequence checkpoints. artifacts/predictions, metrics, explanations and figures contain the quantitative results. The downloaded data, environments, builds and model artifacts are excluded from Git.
- src and scripts contain processing and model code. backend/main.py serves the API and compiled frontend. No database or external map token is required.
