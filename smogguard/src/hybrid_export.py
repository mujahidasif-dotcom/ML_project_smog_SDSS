"""Generate public and technical layers, without reading verification labels for scoring."""

import json
import time

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.district.export import maps
from src.district.grid import to_utm
from src.district.models import cache, predict
from src.hybrid import (
    anchors,
    cut,
    design,
    dev,
    eligible,
    hist,
    interpolate,
    intervals,
    out,
    rep,
    sites,
    station,
    web,
)


def export():
    web.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    lock = json.loads((out / "selection.json").read_text())
    assert lock["selected"] == "wide_0.5"
    path = out / "station.joblib"
    if not path.exists():
        joblib.dump(station(dev), path)
    model = joblib.load(path)
    bg = joblib.load(cache / "all.joblib")
    aa = anchors(dev, eligible[eligible.date >= cut], bg, model)
    grid = design[design.date >= cut].copy()
    grid["E1"] = predict("XGBoost", bg, grid)
    data = interpolate(grid, aa)
    data["E3"] = data[lock["hybrid"]]
    data["E2"] = data.idw_wide
    data["lower"], data["upper"] = intervals(data.E3, lock["bounds"][lock["hybrid"]])
    data["uncertainty"] = data.upper - data.lower
    last = data.date.max()
    audit = sites.merge(
        hist[hist.date == last][["station", "d5", "release", "count"]], how="left"
    ).merge(aa[aa.date == last][["station", "station_pred"]], how="left")
    audit["reason"] = np.select(
        [audit.d5.isna(), audit["count"] < 10],
        ["missing released D-5", "under 10 days"],
        default="pooled",
    )
    orig = pd.read_csv("reports/audit.csv")
    original = pd.read_parquet("artifacts/predictions/network.parquet")
    orig = orig.merge(
        original[original.date == last][["station", "pred"]].rename(
            columns={"pred": "station_pred"}
        ),
        how="left",
    )
    orig["reason"] = np.where(
        orig.station_pred.isna(), "missing released D-5", "frozen"
    )
    audit = pd.concat([audit, orig], ignore_index=True)
    audit.to_csv(rep / "eligibility.csv", index=False)
    audit.to_csv(web / "eligibility.csv", index=False)
    print(audit.reason.value_counts())
    log = []
    for day, z in data.groupby("date"):
        date = str(day.date())
        dest = web / (date + ".geojson")
        a = aa[aa.date == day]
        log.append(
            {
                "date": date,
                "anchors": len(a),
                "supported": int(z.E2.count()),
                "min": z.E3.min(),
                "max": z.E3.max(),
            }
        )
        if dest.exists():
            continue
        geo = json.loads((maps / date / "cells.geojson").read_bytes())
        geo["forecasts"] = dict(
            zip(a.station.astype(str), a.station_pred.astype(float))
        )
        info = json.loads(
            z.set_index("cell")[
                [
                    "E1",
                    "E2",
                    "E3",
                    "lower",
                    "upper",
                    "uncertainty",
                    "anchors",
                    "nearest",
                ]
            ].to_json(orient="index")
        )
        for f in geo["features"]:
            p = f["properties"]
            q = info[p["cell"]]
            assert abs(q["E1"] - p["pred"]) < 0.01
            p.update(
                q,
                pred=q["E3"],
                method="Experimental E3" if q["anchors"] else "E1 fallback",
            )
        dest.write_text(json.dumps(geo, allow_nan=False, separators=(",", ":")))
    pd.DataFrame(log).to_csv(rep / "maps.csv", index=False)
    print(log[-1])
    places = audit[["station", "name", "lon", "lat"]].copy()
    x, y = to_utm(places.lon.values, places.lat.values)
    places["cell"] = [f"L{int(u // 5000)}-{int(v // 5000)}" for u, v in zip(x, y)]
    places.to_json(web / "places.json", orient="records")
    comp = pd.read_csv(rep / "comparison.csv")
    comp = comp[comp.model.isin(["E1", "idw_wide", lock["hybrid"]])].copy()
    comp.model = comp.model.replace({"idw_wide": "E2", lock["hybrid"]: "E3"})
    comp.to_json(web / "comparison.json", orient="records")
    val = pd.read_parquet(out / "validation.parquet")
    fig, ax = plt.subplots(
        2, 3, figsize=(11, 7), layout="constrained", sharex=True, sharey=True
    )
    for row, split in enumerate(["forward", "blocked"]):
        z = val[val.split == split].dropna(subset=["idw_wide"])
        for j, (key, title) in enumerate(
            zip(
                ["E1", "idw_wide", lock["hybrid"]],
                ["E1 Spatial", "E2 IDW", "E3 Hybrid"],
            )
        ):
            a = ax[row, j]
            a.scatter(z.y, z[key], s=6, c="#007a70", alpha=0.22)
            a.plot([0, z.y.max()], [0, z.y.max()], color="#bc5940", ls="--")
            a.set_title(title + " / " + split)
            if j == 0:
                a.set_ylabel("Predicted PM2.5 (µg/m³)")
            if row:
                a.set_xlabel("Observed PM2.5 (µg/m³)")
    fig.savefig(web / "validation.png", dpi=133)
    (rep / "export_seconds.txt").write_text(str(time.perf_counter() - start))


if __name__ == "__main__":
    export()
