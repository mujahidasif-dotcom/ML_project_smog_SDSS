"""One locked spatial/temporal evaluation. No test-driven model or threshold selection."""

import numpy as np, pandas as pd, json, joblib
from src.district.models import (
    cache,
    cfg,
    out,
    rep,
    matrix,
    cut,
    development,
    scores,
    intervals,
    predict,
)


def stats(z):
    return dict(
        **scores(z.y, z.pred),
        sites=z.station.nunique(),
        dates=z.date.nunique(),
        coverage=float(z.y.between(z.lower, z.upper).mean()),
        width=float((z.upper - z.lower).mean()),
        carry_mae=float((z.y - z.cams_pm2_5).abs().mean()),
    )


def infer(data, label):
    record = json.loads((cache / (label + ".json")).read_text())
    model = joblib.load(cache / (label + ".joblib"))
    if label != "all":
        assert int(label) not in record["training_sites"]
    p = predict(record["model"], model, data)
    lo, hi = intervals(p, record["halfwidths"])
    return data.assign(pred=p, lower=lo, upper=hi, selected=record["model"])


def main():
    destination = out / "independent.parquet"
    if destination.exists():
        d = pd.read_parquet(destination)
    else:
        z = matrix()
        dev = development(z)
        t = z[z.date >= cut].copy()
        assert dev.available.max() <= t.date.min() and not set(dev.date) & set(t.date)
        assert all((cache / f"{sid}.json").exists() for sid in z.station.unique())
        a = infer(t, "all").assign(split="temporal")
        b = pd.concat([infer(v, str(sid)) for sid, v in t.groupby("station")]).assign(
            split="LOSO + time"
        )
        d = pd.concat([a, b])[
            [
                "station",
                "date",
                "cell",
                "split",
                "y",
                "pred",
                "lower",
                "upper",
                "selected",
                "cams_pm2_5",
            ]
        ]
        d.to_parquet(destination, index=False)
    table = []
    sites = []
    for split, g in d.groupby("split"):
        for label, w in [
            ("all", g),
            ("DJF", g[g.date.dt.month.isin([12, 1, 2])]),
            ("above 300", g[g.y > 300]),
            ("above 150", g[g.y > 150]),
        ]:
            if len(w):
                table.append(dict(split=split, group=label, **stats(w)))
        for sid, w in g.groupby("station"):
            sites.append(
                dict(split=split, station=sid, model=w.selected.iloc[0], **stats(w))
            )
    pd.DataFrame(table).to_csv(rep / "independent.csv", index=False)
    pd.DataFrame(sites).to_csv(rep / "site_errors.csv", index=False)
    print(pd.DataFrame(table).to_string(index=False))
    # Diagnose between-cell patterns independently of the day-to-day city mean.
    spatial = []
    for split, z in d.groupby("split"):
        a = z.groupby(["date", "cell"])[["y", "pred"]].mean().reset_index()
        a = a[a.groupby("date").cell.transform("size") >= 3]
        anomaly = a[["y", "pred"]] - a.groupby("date")[["y", "pred"]].transform("mean")
        spatial.append(
            dict(
                split=split,
                **scores(anomaly.y, anomaly.pred),
                zero_anomaly_mae=anomaly.y.abs().mean(),
            )
        )
    print(spatial)
    pd.DataFrame(spatial).to_csv(rep / "anomalies.csv", index=False)
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(14, 4), layout="constrained")
    v = pd.read_csv(rep / "comparison.csv", index_col=0)
    v.mae.sort_values().plot.barh(ax=axes[0], title="Development MAE")
    axes[1].scatter(z.y, z.pred, s=4, alpha=0.32)
    axes[1].plot([0, z.y.max()], [0, z.y.max()], color="grey")
    axes[1].set(xlabel="Measured", ylabel="Predicted", title="Temporal holdout")
    axes[2].scatter(anomaly.y, anomaly.pred, s=4, alpha=0.32)
    axes[2].set(
        xlabel="Measured deviation",
        ylabel="Predicted deviation",
        title="Within-day cell differences",
    )
    fig.savefig(rep / "validation.png", dpi=150)


if __name__ == "__main__":
    main()
