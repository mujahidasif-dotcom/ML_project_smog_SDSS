"""Bounded development experiment. Run with python -m src.hybrid."""

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.district.grid import to_utm
from src.district.models import (
    calibrate,
    cols,
    cut,
    development,
    estimator,
    intervals,
    matrix,
    predict,
    scores,
    windows,
    wx,
)

ridge = "--ridge" in sys.argv
rep = Path("reports/hybrid" if ridge else "reports/hybrid/tree")
out = Path("artifacts/hybrid" if ridge else "artifacts/hybrid/tree")
for folder in (out, rep):
    folder.mkdir(parents=True, exist_ok=True)
web = Path("frontend/public/hybrid")
sites = pd.read_csv("reports/district/stations.csv")
sites["sx"], sites["sy"] = to_utm(sites.lon.values, sites.lat.values)
design = pd.read_parquet("data/district/design.parquet")
dev = development(matrix())
temporal = wx + cols[len(wx) : len(wx) + 4] + ["d5", "mean", "recent"]
alphas = [0.25, 0.50, 0.75, 1.0]


def history():
    daily = pd.read_parquet("data/district/daily.parquet")
    h = daily[daily.y.notna() & ~daily.flat].copy()
    # Exact calendar joins. Each source must be released by nominal midnight.
    base = h[["station", "date", "y", "available", "cell"]].rename(
        columns={"y": "d5", "available": "release"}
    )
    base.date += pd.Timedelta(days=5)
    base = base[base.release <= base.date].copy()
    values = [base.d5]
    for k in range(6, 26):
        v = h[["station", "date", "y", "available"]].copy()
        v.date += pd.Timedelta(days=k)
        v = v[v.available <= v.date].set_index(["station", "date"]).y
        values.append(
            pd.Series(
                v.reindex(pd.MultiIndex.from_frame(base[["station", "date"]])).values,
                index=base.index,
            )
        )
    a = pd.concat(values, axis=1)
    base["count"] = a.count(axis=1)
    base["mean"] = a.mean(axis=1)
    base["recent"] = a.iloc[:, :4].mean(axis=1)
    return base.merge(sites[["station", "sx", "sy"]]).merge(design, on=["date", "cell"])


hist = history()
eligible = hist[hist["count"] >= 10]


def station(t):
    train = t[["date", "station", "y"]].merge(eligible, on=["station", "date"])
    assert train.release.le(train.date).all()
    if ridge:
        return make_pipeline(StandardScaler(), Ridge(alpha=35)).fit(
            train[temporal], train.y
        )
    model = estimator("XGBoost")
    model.fit(train[temporal], train.y)
    assert "cuda" in model.get_booster().save_config()
    model.set_params(device="cpu")
    return model


def anchors(t, a, background, model):
    a = a.copy()
    a["station_pred"] = np.maximum(0, model.predict(a[temporal]))
    a["bg"] = predict("XGBoost", background, a)
    a["delta"] = a.station_pred - a.bg
    return a


def interpolate(z, a):
    pieces = []
    groups = dict(tuple(a.groupby("date")))
    for day, g in z.groupby("date"):
        b = groups.get(day, a.iloc[:0])
        q = g.copy()
        dist = cdist(g[["px", "py"]], b[["sx", "sy"]]) / 1000
        q["nearest"] = dist.min(axis=1) if len(b) else np.nan
        q["anchors"] = (dist <= 25).sum(axis=1)
        density = b.groupby("cell").station.transform("size").values
        for name, power, radius in [("wide", 2, 25), ("local", 1, 12)]:
            weight = (dist <= radius) / (dist**2 + 4) ** (power / 2) / density
            if name == "local":
                weight *= np.sqrt(b["count"].values / 21) / (
                    1 + np.abs(b.delta.values) / 100
                )
            total = weight.sum(1)
            w = weight / np.where(total > 0, total, 1)[:, None]
            q["idw_" + name] = np.where(total > 0, w @ b.station_pred.values, np.nan)
            correction = w @ b.delta.values
            for alpha in alphas:
                q[f"{name}_{alpha}"] = np.maximum(0, q.E1 + alpha * correction)
        pieces.append(q)
    return pd.concat(pieces)


def runfold(i, t, v, cell):
    tag = str(i) + "_" + (cell or "chrono")
    dest = out / (tag + ".parquet")
    if dest.exists():
        return pd.read_parquet(dest)
    a = eligible[eligible.date.isin(v.date)]
    if cell:
        t = t[t.cell != cell]
        v = v[v.cell == cell]
        a = a[a.cell != cell]
        assert cell not in set(t.cell) | set(a.cell)
    assert t.available.max() <= v.date.min() and v.date.max() < cut
    bg = estimator("XGBoost")
    bg.fit(
        t[cols], t.y, sample_weight=1 / t.groupby(["cell", "date"]).y.transform("size")
    )
    assert "cuda" in bg.get_booster().save_config()
    bg.set_params(device="cpu")
    model = station(t)
    aa = anchors(t, a, bg, model)
    if not ridge:
        aa[["date", "station", "bg", "station_pred"]].to_parquet(
            out / (tag + "_anchors.parquet")
        )
    z = v[["station", "date", "cell", "px", "py", "y"]].copy()
    z["E1"] = predict("XGBoost", bg, v)
    test = eligible[eligible.date.isin(v.date)]
    test = test[test.cell == cell] if cell else test
    if len(test):
        test = test.assign(temporal=np.maximum(0, model.predict(test[temporal])))
    else:
        test = test.assign(temporal=np.nan)
    z = z.merge(test[["date", "station", "temporal"]], how="left")
    result = interpolate(z, aa)
    result["split"] = "blocked" if cell else "forward"
    result.to_parquet(dest)
    with (rep / "folds.jsonl").open("a") as f:
        print(
            json.dumps(
                {
                    "tag": tag,
                    "train": sorted(t.cell.unique()),
                    "anchors": sorted(a.cell.unique()),
                    "release": str(t.available.max()),
                    "start": str(v.date.min()),
                    "n": len(v),
                }
            ),
            file=f,
        )
    return result


def metrics(z, k):
    z = z.dropna(subset=[k])
    a = z.groupby(["date", "cell"])[["y", k]].mean().reset_index()
    a = a[a.groupby("date").cell.transform("size") >= 3]
    diff = a[["y", k]] - a.groupby("date")[["y", k]].transform("mean")
    return dict(
        **scores(z.y, z[k]),
        local=(diff.y - diff[k]).abs().mean(),
        zero=diff.y.abs().mean(),
    )


def experiment():
    start = time.perf_counter()
    monitor = subprocess.Popen(
        [
            "nvidia-smi",
            "--query-gpu=timestamp,utilization.gpu,memory.used",
            "--format=csv,nounits",
            "--loop-ms=250",
        ],
        stdout=(rep / "gpu.csv").open("w"),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    frames = []
    try:
        for i, (t, v) in enumerate(windows(dev)):
            for cell in [None, *sorted(v.cell.unique())]:
                frames.append(runfold(i, t, v, cell))
    finally:
        monitor.terminate()
        monitor.wait()
    data = pd.concat(frames, ignore_index=True)
    data.to_parquet(out / "validation.parquet")
    (rep / "seconds.txt").write_text(str(time.perf_counter() - start))


def compare():
    data = pd.read_parquet(out / "validation.parquet")
    keys = ["E1", "idw_wide"] + [
        f"{name}_{a}" for name in ["wide", "local"] for a in alphas
    ]
    rows = []
    for label, z in data.groupby("split"):
        common = z.dropna(subset=["idw_wide"])
        for k in keys:
            rows.append(dict(split=label, model=k, **metrics(common, k)))
    df = pd.DataFrame(rows)
    df.to_csv(rep / "comparison.csv", index=False)
    print(df.round(3).to_string(index=False))
    fw = df[df.split == "forward"].set_index("model")
    bl = df[df.split == "blocked"].set_index("model")
    hybrids = fw.iloc[2:]
    good = hybrids[hybrids.local < fw.loc["E1", "local"]]
    hybrid = (good if len(good) else hybrids).mae.idxmin()
    selected = "E1"
    for k in sorted(["idw_wide", hybrid], key=lambda k: fw.loc[k, "mae"]):
        if all(
            d.loc[k, m] < d.loc["E1", m] for d in [fw, bl] for m in ["mae", "local"]
        ):
            selected = k
            break
    methods = {"E1": "E1", "E2": "idw_wide", "E3": hybrid, "Station": "temporal"}
    bounds = {
        k: calibrate(
            data[data.split == "forward"]
            .dropna(subset=[k])
            .assign(pred=lambda z, key=k: z[key])
        )
        for k in methods.values()
    }
    details = []
    for split, z in data.groupby("split"):
        for name, k in methods.items():
            for group, mask in [
                ("all", z.y.notna()),
                ("winter", z.date.dt.month.isin([12, 1, 2])),
                ("extreme", z.y > 300),
            ]:
                g = z[mask].dropna(subset=[k])
                if not len(g):
                    continue
                # Report empirical error quantiles only. Never transfer pooled forward
                # calibration to a held cell, which may have contributed labels to it.
                q90 = (g[k] - g.y).abs().quantile(0.9, interpolation="higher")
                details.append(
                    dict(
                        split=split,
                        model=name,
                        group=group,
                        **metrics(g, k),
                        abs_error_p90=q90,
                    )
                )
    rows = []
    for name, k in methods.items():
        fw = data[data.split == "forward"].dropna(subset=[k])
        early = fw[fw.date < "2026-03-01"]
        late = fw[fw.date >= "2026-07-01"]
        release = dev[dev.date.isin(early.date)].available.max()
        assert release < late.date.min()
        lo, hi = intervals(late[k], calibrate(early.assign(pred=early[k])))
        rows.append(
            {
                "model": name,
                "calibration": len(early),
                "latest_release": release,
                "n": len(late),
                "coverage": late.y.between(lo, hi).mean(),
                "width": (hi - lo).mean(),
            }
        )
    pd.DataFrame(rows).to_csv(rep / "interval_check.csv", index=False)
    results = pd.DataFrame(details)
    results.to_csv(rep / "results.csv", index=False)
    lock = {"selected": selected, "hybrid": hybrid, "bounds": bounds}
    (out / "selection.json").write_text(json.dumps(lock, indent=2))
    print(selected, hybrid)
    print(results.round(3).to_string(index=False))


if __name__ == "__main__":
    if not (out / "validation.parquet").exists():
        experiment()
    compare()
