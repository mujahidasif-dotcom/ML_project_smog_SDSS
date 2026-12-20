"""Recompute one nominal issue with the existing models. No labels consumed as predictors."""

import argparse, json, joblib
import pandas as pd
import numpy as np
from pathlib import Path
from src.features.build import history, ambient
from src.data.audit import config


def issue(date):
    daily = pd.read_parquet("data/interim/daily.parquet")
    lock = json.loads(Path("configs/locked.json").read_text())
    a = pd.Timestamp(date)
    if a != a.normalize() or a < pd.Timestamp(config["test_start"]):
        raise ValueError("Use midnight PKT on or after the test start")
    d = daily[(daily.date < a) & (daily.available <= a)]
    rows = []
    for sid, g in d.groupby("station"):
        frame = g.set_index("date").reindex(
            pd.date_range(a - pd.Timedelta(days=18), a, name="date")
        )
        frame["station"] = sid
        rows.append(history(frame).tail(1))
    z = pd.concat(rows)
    for kind in ["gfs", "era5"]:
        z = z.join(ambient(kind))
    z = z[
        z.pm_d5.notna() & z.gfs_temperature_2m.notna() & z.era5_temperature_2m.notna()
    ].copy()
    if z.empty:
        raise ValueError(
            "No eligible station and weather combination for the requested date"
        )

    def predict(name, cls=False):
        pipe, cols = joblib.load(
            Path("artifacts/models") / ("final_" + name + ".joblib")
        )
        if cls:
            return pipe.predict_proba(z[cols])[:, 1]
        return np.maximum(pipe.predict(z[cols]), 0)

    z["pred"] = sum(w * predict(n) for n, w in lock["reg"].items())
    z["score"] = predict(lock["cls"], True)
    z["alert"] = z.score > lock["cutoff"]
    width = np.select(
        [z.pred <= 75, z.pred <= 150],
        [lock["interval"][k]["q90"] for k in ["low", "middle"]],
        default=lock["interval"]["high"]["q90"],
    )
    z["lower"] = np.maximum(z.pred - width, 0)
    z["upper"] = z.pred + width
    return z[
        ["station", "pm_d5", "pred", "score", "alert", "lower", "upper"]
    ].sort_values("station")


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("date", help="Nominal issue date YYYY-MM-DD in Pakistan")
    result = issue(arg.parse_args().date)
    print(result.to_string(index=True))
