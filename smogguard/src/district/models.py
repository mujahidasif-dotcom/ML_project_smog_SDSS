"""Nested holdouts on the new cohort only. Predictors never use local or neighboring PM observations."""

from pathlib import Path
import time, subprocess, json, hashlib, joblib, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from xgboost import XGBRegressor
from catboost import CatBoostRegressor
from src.district.grid import cfg, root, out, rep

cut = pd.Timestamp(cfg["temporal_test_start"])
seed = cfg["seed"]
cache = out / "folds"
cache.mkdir(exist_ok=True)
names = ["CAMS carry", "Forest", "XGBoost", "CatBoost", "Weather only"]
wx = [
    "gfs_temperature_2m",
    "gfs_relative_humidity_2m",
    "gfs_wind_speed_10m",
    "gfs_precipitation",
    "gfs_shortwave_radiation",
    "gfs_surface_pressure",
    "gfs_wind_cos",
    "gfs_wind_sin",
    "era5_boundary_layer_height",
    "era5_temperature_2m",
    "era5_relative_humidity_2m",
    "sin",
    "cos",
]
cols = wx + [
    "cams_pm2_5",
    "cams_dust",
    "cams_nitrogen_dioxide",
    "cams_aerosol_optical_depth",
    "built",
    "crop",
    "vegetation",
    "edgar_t",
]


def features(name):
    if name == "Weather only":
        return wx
    if name == "CAMS carry":
        return ["cams_pm2_5"]
    return cols


def estimator(name):
    if name == "CAMS carry":
        return None
    if name == "Forest":
        return RandomForestRegressor(
            n_estimators=80,
            max_depth=10,
            min_samples_leaf=12,
            max_features=0.75,
            n_jobs=4,
            random_state=seed,
        )
    if name == "XGBoost":
        return XGBRegressor(
            tree_method="hist",
            device="cuda",
            random_state=seed,
            max_depth=4,
            n_estimators=85,
            learning_rate=0.065,
            reg_lambda=8,
            n_jobs=3,
        )
    return CatBoostRegressor(
        iterations=90,
        depth=5,
        learning_rate=0.075,
        l2_leaf_reg=6,
        task_type="GPU",
        devices="0",
        verbose=False,
        allow_writing_files=False,
        random_seed=seed,
    )


def predict(name, m, z):
    if m is None:
        return z.cams_pm2_5.to_numpy()
    return np.maximum(0, m.predict(z[features(name)]))


def fit(name, t, tag):
    t0 = time.perf_counter()
    m = estimator(name)
    if m is None:
        return
    # Each measured cell-day gets equal total weight, irrespective of sensor density.
    weights = 1 / t.groupby(["date", "cell"]).y.transform("size")
    m.fit(t[features(name)], t.y, sample_weight=weights)
    elapsed = time.perf_counter() - t0
    if name == "XGBoost":
        assert (
            "cuda"
            in json.loads(m.get_booster().save_config())["learner"]["generic_param"][
                "device"
            ]
        )
        m.set_params(device="cpu")
    if name in ["CatBoost", "Weather only"]:
        assert m.get_all_params()["task_type"] == "GPU"
    log = dict(
        tag=tag,
        model=name,
        device="CPU" if name == "Forest" else "CUDA",
        rows=len(t),
        seconds=elapsed,
        training_sites=sorted(map(int, t.station.unique())),
        last_release=str(t.available.max()),
    )
    with (rep / "fits.jsonl").open("a") as f:
        print(json.dumps(log), file=f)
    return m


def scores(y, p):
    return dict(
        n=len(y),
        mae=float(mean_absolute_error(y, p)),
        rmse=float(root_mean_squared_error(y, p)),
        r2=float(r2_score(y, p)) if len(y) > 1 and np.std(y) > 0 else None,
        bias=float(np.mean(p - y)),
    )


def development(z):
    return z[(z.date < cut) & (z.available <= cut)]


def windows(z):
    for a, b in cfg["development_windows"]:
        t = z[(z.date < a) & (z.available <= a)]
        v = z[(z.date >= a) & (z.date < b)]
        assert (
            t.date.max() < v.date.min()
            and t.available.max() <= v.date.min()
            and v.date.max() < cut
        )
        yield t, v


def calibrate(data):
    bounds = []
    for subset in [
        data.pred <= 75,
        data.pred.between(75, 150, inclusive="right"),
        data.pred > 150,
    ]:
        e = (data.y - data.pred).abs()[subset]
        if len(e) < 50:
            e = (data.y - data.pred).abs()
        bounds.append(float(e.quantile(0.90, interpolation="higher")))
    return bounds


def intervals(p, b):
    width = np.select([p <= 75, p <= 150], b[:2], default=b[2])
    return np.maximum(0, p - width), p + width


def train(dev, hold=None):
    label = "all" if hold is None else str(int(hold))
    selection = cache / (label + ".json")
    if selection.exists() and (cache / (label + ".joblib")).exists():
        return json.loads(selection.read_text())
    subset = dev[dev.station != hold] if hold is not None else dev
    assert hold is None or hold not in set(subset.station)
    vals = []
    for i, (t, v) in enumerate(windows(subset)):
        d = v[["station", "cell", "date", "y"]].copy()
        for name in names:
            model = fit(name, t, label + "/" + str(i))
            d[name] = predict(name, model, v)
        vals.append(d)
    val = pd.concat(vals)
    results = {name: scores(val.y, val[name]) for name in names}
    winner = min(names, key=lambda n: results[n]["mae"])
    val["pred"] = val[winner]
    record = dict(
        excluded=hold,
        model=winner,
        n=len(subset),
        training_sites=sorted(map(int, subset.station.unique())),
        validation=results,
        halfwidths=calibrate(val),
    )
    if hold is None:
        val.to_parquet(out / "development.parquet", index=False)
        pd.DataFrame(results).T.to_csv(rep / "comparison.csv")
    model = fit(winner, subset, label + "/final")
    joblib.dump(model, cache / (label + ".joblib"))
    selection.write_text(json.dumps(record, indent=2))
    print(label, winner, len(subset), flush=True)
    return record


def matrix():
    daily = pd.read_parquet(root / "daily.parquet")
    design = pd.read_parquet(root / "design.parquet")
    z = daily[daily.y.notna()].merge(design, on=["cell", "date"], validate="m:1")
    assert not z[cols].isna().any().any()
    return z


def run():
    z = matrix()
    dev = development(z)
    inputs = [
        root / "daily.parquet",
        root / "design.parquet",
        Path("configs/district.json"),
    ]
    sig = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    mark = cache / "inputs.json"
    if mark.exists():
        assert json.loads(mark.read_text()) == sig, (
            "Use fresh district output paths for a new snapshot"
        )
    else:
        mark.write_text(json.dumps(sig))
    train(dev)
    for station in sorted(z.station.unique()):
        train(dev, int(station))


def smoke():
    from src.data.audit import aggregate
    from src.district.observations import read_site
    from src.district.grid import to_utm, size

    site, jobs = next(iter(json.loads((root / "selected.json").read_bytes()).items()))
    f = read_site(site, jobs)
    _, d = aggregate(f[f.value >= 0])
    x, y = to_utm(f.lon.iloc[0], f.lat.iloc[0])
    d["cell"] = f"L{int(x // size)}-{int(y // size)}"
    d["station"] = int(site)
    a = development(
        d.reset_index(names="date")
        .dropna(subset=["y"])
        .merge(pd.read_parquet(root / "design.parquet"), on=["date", "cell"])
    )
    t, v = next(windows(a))
    for name in names:
        m = fit(name, t, "smoke")
        assert np.isfinite(predict(name, m, v)).all()
        print(name, "ok")


if __name__ == "__main__":
    if "--smoke" not in sys.argv and (cache / "inputs.json").exists():
        existing = matrix()
        tags = ["all"] + [str(a) for a in existing.station.unique()]
        if all(
            (cache / (tag + ".json")).exists() and (cache / (tag + ".joblib")).exists()
            for tag in tags
        ):
            run()
            print("All district fits are cached.")
            sys.exit(0)
    monitor = subprocess.Popen(
        [
            "nvidia-smi",
            "--query-gpu=timestamp,utilization.gpu,memory.used",
            "--format=csv,nounits",
            "--loop-ms=500",
        ],
        stdout=(rep / ("smoke_gpu.csv" if "--smoke" in sys.argv else "gpu.csv")).open(
            "w"
        ),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        smoke() if "--smoke" in sys.argv else run()
    finally:
        monitor.terminate()
        monitor.wait()
