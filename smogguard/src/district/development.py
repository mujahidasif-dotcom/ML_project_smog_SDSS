"""Exploratory comparisons using only cached development forecasts. Does not change either lock."""

from pathlib import Path
import pandas as pd
import numpy as np
from src.district.models import scores, rep, out
from src.evaluation.metrics import classification


def main():
    s = pd.read_csv("artifacts/predictions/selection.csv")
    s.date = pd.to_datetime(s.date)
    assert s.date.max() < pd.Timestamp("2025-11-01")
    trials = []
    for name, p in [
        ("station locked", s.pred),
        ("station 10% D-5", 0.9 * s.pred + 0.1 * s.pm_d5),
        ("station 25% D-5", 0.75 * s.pred + 0.25 * s.pm_d5),
        ("station high-tail x1.15", s.pred + 0.15 * np.maximum(0, s.pred - 150)),
    ]:
        trials.append(dict(trial=name, **scores(s.y, p)))
    thresholds = [
        dict(cutoff=k, **classification(s.y, s.score, k))
        for k in (0.30, 0.34, 0.40, 0.45, 0.50)
    ]
    pd.DataFrame(thresholds).to_csv(rep / "development_cutoffs.csv", index=False)
    d = pd.read_parquet(out / "development.parquet")
    assert d.date.max() < pd.Timestamp("2026-10-01")
    for name, p in [
        ("district locked", d.pred),
        ("district 50% Forest", 0.5 * d.pred + 0.5 * d.Forest),
        ("district 25% CatBoost", 0.75 * d.pred + 0.25 * d.CatBoost),
        ("district 10% D-3 CAMS", 0.9 * d.pred + 0.1 * d["CAMS carry"]),
    ]:
        trials.append(dict(trial=name, **scores(d.y, p)))
    df = pd.DataFrame(trials)
    print(df.to_string(index=False))
    df.to_csv(rep / "development_probes.csv", index=False)
    # Evaluate spatial signal without letting city-wide seasonal changes dominate.
    a = (
        d.groupby(["cell", "date"])[
            ["y", "XGBoost", "Forest", "CatBoost", "Weather only", "CAMS carry"]
        ]
        .mean()
        .reset_index()
    )
    a = (
        a[a.groupby("date").cell.transform("size") >= 3]
        .drop(columns="cell")
        .set_index("date")
    )
    centered = a - a.groupby(level=0).transform("mean")
    rows = [
        dict(name=c, **scores(centered.y, centered[c])) for c in centered if c != "y"
    ]
    pd.DataFrame(rows).to_csv(rep / "development_anomalies.csv", index=False)


if __name__ == "__main__":
    main()
