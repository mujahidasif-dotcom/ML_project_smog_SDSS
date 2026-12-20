# Results and limitations

Run dated 20 December 2026. All concentration errors are in µg/m³. The temporal test represents 635 station-days on 403 distinct dates from 1 November 2025 through 16 December 2026. There were 236 daily means above 150, or 37.2%. These records come from Clarity, Barki and ARC. The reference monitor had stopped reporting valid values before the holdout.

## Primary result

| Metric | Observed | Minimum | Desired | Minimum met |
|---|---:|---:|---:|---|
| R² | 0.793 | 0.75 | 0.85 | Yes |
| MAE | 29.81 | ≤30 | ≤20 | Yes |
| RMSE | 41.11 | ≤40 | ≤30 | No |
| MAE skill | 23.55% | 10% | 20% | Yes |
| Accuracy | 90.24% | 85% | 90% | Yes |
| Precision | 83.98% | 80% | 85% | Yes |
| Recall | 91.10% | 85% | 90% | Yes |
| F1 | 0.874 | 0.82 | 0.87 | Yes |
| Balanced accuracy | 90.41% | 80% | 85% | Yes |
| ROC-AUC | 0.960 | 0.85 | 0.90 | Yes |

Persistence MAE was 38.99 using the most recent consistently available complete day, D−5. Mean forecast minus observed was +1.41 and correlation was 0.891. Average precision was 0.916 and the Brier score was 0.077. The dedicated classifier produced 358 true negatives, 41 false positives, 21 misses and 215 hits. Using the regression prediction above 150 instead gave 347, 52, 19 and 217 respectively, with 80.67% precision, 91.95% recall and 0.859 F1. The dedicated classifier was selected on validation and retained. The non-event category means only that the project threshold was not exceeded.

### Failures and uncertainty

| Subset | n | MAE | RMSE | R² | Recall |
|---|---:|---:|---:|---:|---:|
| Clarity | 68 | 34.33 | 43.31 | 0.533 | 97.0% |
| Barki | 323 | 27.41 | 37.36 | 0.831 | 90.0% |
| ARC | 244 | 31.73 | 45.03 | 0.773 | 90.3% |
| December–February | 206 | 44.27 | 55.29 | 0.395 | 93.7% |
| Measured above 300 | 26 | 89.23 | 95.25 | −13.48 | 100% |

All 26 extreme observations were flagged, but each concentration was underestimated. Persistence performed better on this subset with MAE 77.65. R² is particularly unstable on a narrowly selected outcome range. These errors explain why overall RMSE missed the minimum. The problem also appears in development. On 33 validation days above 300 the predictions averaged 219.6 against 396.5 observed. The three successive validation-block MAEs were 63.52, 15.34 and 19.74. The first block contained 140 events and the second none. The small sample and lack of recent PM inputs make abrupt changes and the upper tail especially difficult. No corrective tuning used the independent test.

The 21 misses comprise 11 at Barki, nine at ARC and one at Clarity. Ten occurred in winter. The median missed observation was 160.75, the median regression forecast was 138.91 and the median available D−5 reading was 124.64. See [missed cases](missed.csv). Next research should prospectively capture low-latency ground feeds, verify issue-time weather and fit an upper-tail or quantile objective on development data before a new winter evaluation.

Absolute errors on out-of-fold predictions set three empirical 90% bands. Half-widths were 33.67 at predictions ≤75, 62.50 above 75 through 150 and 157.29 above 150. The lower bound is floored at zero. Coverage was 95.75% with a mean full width of 181.64. Winter width was 298.65. These broad bands are descriptive. Time dependence, distribution shifts and reuse of validation predictions for selection prevent a formal coverage guarantee.

## Separate unseen-station check

[OpenAQ station 6135351](https://explore.openaq.org/locations/6135351) was discovered after the primary evaluation. It started in November 2025. The same frozen pipelines and cutoff yielded 258 eligible station-days and 72 events at GCU. R² was 0.650, MAE 34.70, RMSE 45.70 and persistence skill 17.16%. Accuracy was 85.27%, precision 68.48%, recall 87.50%, F1 0.768 and ROC-AUC 0.940. There were 29 false alarms and nine misses. Interval coverage was 91.09%. This is a transfer check within the same city and calendar period. The station contributes its own past PM observations, so the check cannot validate predictions at unmonitored locations.

Development leave-one-site-out results also varied. For example, omitting the diplomatic post during the first fold gave MAE 105.04 on 107 predictions. These diagnostics use selected hyperparameters and share development records. The five stations do not justify any neighborhood pollution surface.

## Model selection and ablation

61 configurations ran over three expanding folds. The lowest individual validation MAE was 43.16 for Extra Trees with PM and weather. A 75% Extra Trees and 25% linear regression blend reduced it to 41.20. The linear component also used calendar features. CatBoost with PM and weather reached 81.56% precision and 97.99% recall at a score strictly above 0.34. This is a decision cutoff for the event defined by 150 µg/m³. It does not change the event definition. The event probabilities have not received separate prospective calibration.

| Development comparison | Common n | MAE | RMSE |
|---|---:|---:|---:|
| E1 past PM | 368 | 45.21 | 69.46 |
| E2 plus weather | 368 | 43.16 | 70.09 |
| E3 plus VIIRS, retrospective | 368 | 42.41 | 72.58 |
| E4 MAIAC and E5 Sentinel-5P | 0 | unavailable | unavailable |
| E6* E3 plus lagged CAMS | 368 | 42.70 | 73.09 |
| E7* E6* plus static geography and inventory | 368 | 44.16 | 73.68 |

The same Extra Trees recipe and station-days were used for each available comparison. Asterisks indicate skipped satellite stages. Training-only medians retained all rows. Fully observed validation inputs fell from 306 at E2 to 266 at E3, partly because nearest distance is undefined where there were no detections. Weather improved MAE with a small RMSE cost. Fire history lowered MAE by a further 0.75 but worsened RMSE, and the annual release history precludes operational inclusion. CAMS and static context did not add consistent skill.

Global blended contributions were largest for the three-, seven- and fourteen-day PM means. Mean absolute contributions were 22.47, 15.74 and 13.98 µg/m³. Raw CatBoost TreeSHAP in log odds highlighted three-day PM, GFS solar radiation and humidity. Correlated features share information. These associations cannot apportion emissions.

## Computation

The 183 validation fits and baseline calculations used 64.42 summed seconds, 52.31 on CUDA and 12.11 on CPU. This includes fit, inference and per-candidate overhead, excluding downloads and process startup. GPU totals across validation folds were CatBoost 20.75 s, XGBoost 7.13 s, LSTM 8.63 s, GRU 11.26 s and TCN 4.54 s. Final Extra Trees, linear and CatBoost runs took 0.275, 0.044 and 2.589 seconds. Other checks and leave-one-out runs are separately logged. Stochastic CUDA reductions may vary slightly on rerun.

[Full validation table](../artifacts/metrics/validation.csv) · [Time series](../artifacts/figures/timeseries.png) · [Diagnostics](../artifacts/figures/test.png) · [Contributions](../artifacts/figures/explanations.png) · [Quarterly and station metrics](../artifacts/metrics/groups.csv) · [Spatial transfer](../artifacts/metrics/loso.csv)
