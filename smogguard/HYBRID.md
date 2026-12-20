# SmogGuard final delivery · Lahore District

20 December 2026 · Each forecast covers 24 hours from nominal midnight Pakistan time. All concentrations and concentration errors are in µg/m³. This is a fixed research snapshot with historical replays.

**Selected forecast — E3 with a 50% correction.** It met all three revised targets in chronological development validation. R² fell to 0.266 when whole cells were excluded. The map remains experimental. Local alerts and verified exposure counts exceed the evidence. The October–December test had already been examined in the [district study](DISTRICT.md). The hybrid was neither tuned nor scored on it. Independent hybrid performance remains unknown.

[Open application](http://127.0.0.1:8000/) · [Desktop](artifacts/hybrid/dashboard.png) · [Mobile](artifacts/hybrid/overview-mobile.png) · [Technical map](artifacts/hybrid/detailed.png)

## Station coverage and data

The [52-site audit](reports/hybrid/tree/eligibility.csv) combines the original five locations and 47 additional Hawanama AirVisual sites. [Source attribution](reports/district/metadata.csv) and the [original audit](reports/audit.csv) document sensor identity, coordinates, coverage and missingness. The new cohort contains 257,794 valid readings and 10,529 qualifying daily means across 44 sites. Only measured ground PM2.5 supplies labels. Sensor biases and shared provider errors remain possible.

Of 29 sites with a released 16 December mean available at the 21 December issue, **28 support a station forecast**. Barki and GCU use the frozen models. The pooled model supplies 26 additional forecasts. Model Town B had only four valid history days. The other 23 sites lacked a released D−5 mean. Only the additional instrument cohort enters E2 and E3 to keep training and validation histories consistent. Original station forecasts and event scores remain separate.

Pooled eligibility requires a released non-flat D−5 mean and at least 10 usable days in D−25 through D−5. Ten days is a study assumption to limit sparse histories. At least 18 hourly bins qualify a day. Each lag uses a calendar join and an archive availability check. The [original station audit](DISTRICT.md#why-the-dashboard-shows-two-eligible-stations) explains the release delay. An isolated 17 December reading cannot supply a complete day.

No external acquisition was needed. Pooled features combine D−5, the mean over up to four recent days, the 21-day mean, archived GFS forecasts, central ERA5 at D−8, seasonality and D−3 CAMS PM2.5, dust, NO₂ and aerosol optical depth. E1 also uses WorldCover and EDGAR. OpenStreetMap, WorldPop and dated FIRMS fire detections provide planning context. Atmospheric archives may have been revised. Direct MAIAC, Sentinel-5P and nighttime lights remain unavailable, as do verified Punjab EPA hourly data and historical CAMS forecast vintages. The separate 0.4° CAMS forecast is available only on 21 December.

## Architecture and selection

1. **E1** uses the original district XGBoost on 90 clipped 5 km planning cells. Fold-specific backgrounds use the same estimator, cell-day weights and release cutoffs. There are no invented ground lags.
2. **Station model** uses pooled XGBoost with 85 depth-four trees and 6,911 eligible fitting rows before 1 October. A [ridge comparator](reports/hybrid/results.csv) had forward station MAE 43.67 and bias −31.95. The tree reduced these to 23.33 and −11.55 on 2,946 eligible development station-days. In excluded cells the pooled station forecast had MAE 23.35, RMSE 34.40 and R² 0.491. The station-only check allows the target's prior history at inference. Its forecasts never enter interpolation in that target's exclusion fold.
3. **E2** interpolates forecasts at each clipped cell's representative point. For station distance d in km, the weight is 1 / ((d² + 4) × active station count in the station's cell), normalized within 25 km. The offset limits dominance by near-coincident sensors. No eligible neighbor gives missing E2.
4. **E3** subtracts the E1 prediction for each station's cell from that station's forecast, interpolates the differences, then adds half the interpolated correction to E1. Forecasts have a zero floor. Measured targets are unchanged. Without an anchor E3 retains E1 and the dashboard flags increased uncertainty. The empirical interval cannot quantify this extra risk.
5. A 12 km inverse-distance alternative reduced the influence of shorter histories and large corrections. This is a reliability heuristic. Both variants tested weights 0.25, 0.50, 0.75 and 1.00. The [comparison](reports/hybrid/tree/comparison.csv) selected the lowest forward MAE with better local MAE than E1. Replacement also required lower MAE and local MAE in held cells. The [selection record](artifacts/hybrid/tree/selection.json) identifies wide_0.5. Sparse occupied cells and weak local skill gave little support for kriging.

## Development comparison

Training used labels released by the start of each forward window. Validation covered 15 January–28 February and 1 July–25 September 2026. Two forward folds and 31 whole-cell exclusions covered 17 validation cells. Each held cell was removed from both model fits and all anchor and residual pools. Adjacent cells may still be close. The [fold ledger](reports/hybrid/tree/folds.jsonl) lists training and anchor cells. Both checks informed selection.

The table uses identical 3,322 station-days with IDW support in each check. E1 and E3 also cover 28 rows without E2. [Full results](reports/hybrid/tree/results.csv) include all 3,350 rows and seasonal breakdowns. Bias means forecast minus observation. Local MAE compares cell means after subtracting the day's mean across monitored cells whenever at least three cells were observed.

| Check | Method | R² | MAE | RMSE | Bias | Local MAE |
|---|---|---:|---:|---:|---:|---:|
| Forward | E1 | 0.465 | 24.28 | 35.78 | +4.60 | 14.43 |
| Forward | E2 | 0.480 | 24.43 | 35.27 | −11.54 | 11.84 |
| Forward | E3 | **0.508** | **22.88** | **34.31** | −3.65 | 13.29 |
| Excluded cell | E1 | 0.236 | 27.87 | 42.74 | +5.39 | 18.29 |
| Excluded cell | E2 | **0.431** | **25.46** | **36.90** | −11.58 | 14.43 |
| Excluded cell | E3 | 0.266 | 27.12 | 41.91 | −1.01 | 18.27 |

E2 performed best at unseen cells by all three main metrics. Its forward MAE exceeded E1 and its negative bias was larger. E3 was preferred for the overall forecast under the stated rule. The 0.02 improvement in held-cell local MAE is negligible. A uniform daily pattern had local MAE 12.55, beating E3 in both checks. Only forward E2 beat this baseline.

| Revised district requirement | E3 forward | E3 excluded cell | Earlier E1 independent test |
|---|---|---|---|
| R² ≥ 0.50 | 0.508 pass | 0.266 fail | 0.385 fail |
| MAE ≤ 38 | 22.88 pass | 27.12 pass | 42.64 fail |
| RMSE ≤ 55 | 34.31 pass | 41.91 pass | 59.26 fail |

The earlier independent column covers different dates and a different sample. Differences across columns cannot establish independent improvement. [Observed versus predicted charts](frontend/public/hybrid/validation.png) compare matching development records.

### Winter, extremes and uncertainty

In 1,022 January–February records, E3 reduced forward MAE from 42.61 to 38.67 and held-cell MAE from 53.84 to 50.24. E3 winter RMSE was 53.03 and 67.60 respectively. The 12 observed means above 300 yielded E3 MAE 166.92 forward and 187.59 in held cells, slightly worse than E1 at 166.89 and 185.90. Severe peaks remain substantially underestimated.

Mapped empirical 90% ranges use forward absolute error quantiles by predicted concentration. Half-widths are 34.68 up to 75, 73.43 above 75 through 150 and 128.33 above 150, with a zero lower floor. In a [time-ordered diagnostic](reports/hybrid/tree/interval_check.csv), winter-only calibration covered 99.96% of 2,328 later E3 rows with average width 132.51. These intervals were excessively broad for summer. Across held-cell predictions the 90th percentile absolute error was 62.53, rising to 246.63 in extreme cases. No held-cell coverage claim uses calibration labels from the excluded cell. No validated spatial event probabilities are available.

## Preserved station results

The [original test](reports/RESULTS.md) covered 635 station-days. Regression used 75% Extra Trees and 25% linear regression. R² 0.793, MAE 29.81 and persistence improvement 23.55% pass their minima. RMSE 41.11 misses the ≤40 requirement. All six CatBoost classification minima passed. Accuracy was 90.24%, precision 83.98%, recall 91.10%, F1 0.874, balanced accuracy 90.41% and ROC-AUC 0.960. Precision missed the desired 85%. These scores apply only to the frozen station experiment.

## Compute, application and files

The RTX 4050 ran the new XGBoost fits. [Ridge study telemetry](reports/hybrid/gpu.csv) averaged 13.63% and peaked at 55% during background fitting and interpolation. [Tree study telemetry](reports/hybrid/tree/gpu.csv) averaged 15.06% and peaked at 49% across 109 whole-device samples at 250 ms intervals. The fold loops took 16.15 and 28.56 seconds respectively. The second pass regenerated per-anchor backgrounds and saved them for replay. The final fit and map export took 5.04 seconds. These stage times exclude startup, reporting, UI development and tests. No earlier model search was repeated.

- [82 dated GeoJSON files](frontend/public/hybrid) use EPSG:4326 and clipped cell polygons. The [21 December example](frontend/public/hybrid/2026-12-21.geojson) contains E1, E2, E3, selected pred, empirical bounds, width, distances, support and station forecasts keyed by ID. The inherited spatial status uses the original 10 km threshold. [Map inventory](reports/hybrid/tree/maps.csv) records two fallback cell-days out of 7,380, on 20 October and 25 November. All 90 cells had support on 21 December. Geographic support does not establish accuracy.
- Overview searches 52 mapped locations and supports point selection. Today and Tomorrow appear only for available Lahore dates. The default is the latest snapshot. Forecast map distinguishes station ML, measured data, the original E1 TIFF, IDW, E3, CAMS, uncertainty and coverage gaps. The district API retains E1. The browser reads the selected forecast separately from /hybrid/YYYY-MM-DD.geojson.
- Decision support recomputes district scenarios with E3. Default weights are 40% severity, 30% population, 20% schools and hospitals and 10% uncertainty. The [normalization and proximity assumptions](DISTRICT.md#reading-the-map-and-gis-files) remain unchanged. Screening counts do not verify health impacts. Model performance separates validation from independent results. Explainable AI retains station contributions and uncertainty caveats. Data explorer links the full audit.
- [Pooled station model](artifacts/hybrid/tree/station.joblib) · [E1 model](artifacts/district/folds/all.joblib) · [Frozen station models](artifacts/models) · [Fold predictions](artifacts/hybrid/tree/validation.parquet) · [Hybrid checkpoints](reports/hybrid/checkpoints.json).

## Start and verify

Use the existing Windows environment from the smogguard directory. For a fresh copy see [dependencies and installation](README.md#install-in-a-new-working-directory). The built app runs without GPU training. Keep the data, fitted artifacts and frontend/public/hybrid files together.

```powershell
Set-Location C:\Users\MUJAHID\Downloads\ML_project_smog_SDSS\smogguard
$py = '.\.venv\Scripts\python.exe'
npm.cmd --prefix frontend run build
& $py -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [SmogGuard](http://127.0.0.1:8000/). From a second terminal in the same directory run the checks below. Chrome is required for the browser tests.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m scripts.verify
& $py -m src.district.verify
& $py -m scripts.verify_hybrid
& $py -m pytest -q
npm.cmd --prefix frontend test
```

[21 Python tests](reports/hybrid/tests.log) and [three browser workflows](reports/hybrid/browser.log) passed. The final entry point is frontend/final.tsx. The new browser suite adapts both earlier workflows to the six-page navigation and adds public search, date and mobile checks. The frozen district source and browser fixtures remain available. The production build emits a bundle size advisory and the Python client emits a deprecation warning.

For interrupted-study recovery in a separate copy, run python -m src.hybrid --ridge, python -m src.hybrid and python -m src.hybrid_export in order. Completed fold and map files are reused. Preserve the original manifests and use fresh output paths for changed data or code. A future independent evaluation needs new dates, preferably a full winter and geographically separated reference monitors.
