import json, time, sys, joblib
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import (
    RandomForestRegressor,
    RandomForestClassifier,
    ExtraTreesRegressor,
    ExtraTreesClassifier,
    HistGradientBoostingRegressor,
    HistGradientBoostingClassifier,
)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.svm import SVR, SVC
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from scipy.special import expit
from threadpoolctl import threadpool_limits
from src.evaluation.metrics import regression, classification, choose
from src.models.statistical import statistical

cfg = json.loads(Path("configs/design.json").read_text("utf-8-sig"))
seed = cfg["seed"]
test = pd.Timestamp(cfg["test_start"])
edges = pd.to_datetime(cfg["fold_edges"])
out = Path("artifacts/models")
seq = ["LSTM", "GRU", "TCN"]


def data():
    z = pd.read_parquet("data/processed/features.parquet")
    return z[z.eligible & (z.date < test) & (z.available <= test)].copy()


def features(df, group):
    pm = [
        "pm_d5",
        "pm_d6",
        "pm_d7",
        "pm_peak",
        "pm_sd",
        "pm_mean3",
        "pm_mean7",
        "pm_mean14",
        "pm_sd7",
    ]
    if group == "E1":
        return pm
    met = [c for c in df if c.startswith(("era5_", "gfs_"))]
    if group == "E2":
        return pm + met
    calendar = ["annual_sin", "annual_cos", "week_sin", "week_cos", "month", "winter"]
    return (
        pm
        + met
        + calendar
        + ([c for c in df if c.startswith("cams_")] if group == "regional" else [])
    )


def candidates():
    for name in [
        "Persistence",
        "Weekly",
        "Linear",
        "ARIMA",
        "SARIMA",
        "SARIMAX",
        "RF",
        "ExtraTrees",
        "SVR",
        "Hist",
        "LightGBM",
        "XGBoost",
        "CatBoost",
    ]:
        yield name, "reg", "weather", 0
    for name in [
        "Logistic",
        "RF",
        "ExtraTrees",
        "SVC",
        "Hist",
        "LightGBM",
        "XGBoost",
        "CatBoost",
    ]:
        yield name, "cls", "weather", 0
    for kind in seq:
        for length in [3, 7, 14]:
            yield kind, "reg", "weather", length
    for task in ["reg", "cls"]:
        for name in ["ExtraTrees", "CatBoost", "XGBoost"]:
            for group, option in [
                ("regional", 0),
                ("weather", 1),
                ("regional", 1),
                ("E1", 0),
                ("E2", 0),
            ]:
                yield name, task, group, option
        if task == "cls":
            yield "Logistic", task, "weather", 1


def key(spec):
    return "_".join(map(str, spec))


def make(name, c, opt):
    tree = dict(
        random_state=seed,
        n_estimators=160,
        max_features=0.8,
        min_samples_leaf=6 if opt else 3,
        n_jobs=3,
    )
    weight = "balanced" if opt else None
    if name == "Linear":
        return LinearRegression()
    if name == "Logistic":
        return LogisticRegression(C=0.2, max_iter=1000, class_weight=weight)
    if name == "RF":
        return RandomForestClassifier(**tree) if c else RandomForestRegressor(**tree)
    if name == "ExtraTrees":
        return (
            ExtraTreesClassifier(**tree, class_weight=weight)
            if c
            else ExtraTreesRegressor(**tree)
        )
    if name == "SVR":
        return SVR(C=80)
    if name == "SVC":
        return SVC(C=1.0)
    if name == "Hist":
        return (HistGradientBoostingClassifier if c else HistGradientBoostingRegressor)(
            max_leaf_nodes=8,
            learning_rate=0.06,
            early_stopping=False,
            random_state=seed,
        )
    opts = dict(
        n_estimators=120 if opt else 75,
        learning_rate=0.05 if opt else 0.08,
        max_depth=3 if opt else 4,
        random_state=seed,
    )
    if name == "LightGBM":
        from lightgbm import LGBMClassifier, LGBMRegressor

        return (LGBMClassifier if c else LGBMRegressor)(
            **opts, verbosity=-1, n_jobs=3, num_leaves=12
        )
    if name == "CatBoost":
        from catboost import CatBoostClassifier, CatBoostRegressor

        return (CatBoostClassifier if c else CatBoostRegressor)(
            **opts,
            task_type="GPU",
            devices="0",
            verbose=False,
            allow_writing_files=False,
            l2_leaf_reg=5,
            **({"auto_class_weights": "Balanced"} if c and opt else {}),
        )
    if name == "XGBoost":
        from xgboost import XGBClassifier, XGBRegressor

        return (XGBClassifier if c else XGBRegressor)(
            **opts,
            tree_method="hist",
            device="cuda",
            reg_lambda=4,
            n_jobs=3,
            **({"scale_pos_weight": 1.5} if c and opt else {}),
        )
    raise ValueError(name)


def predict(spec, tr, va, label):
    name, task, group, opt = spec
    c = task == "cls"
    cols = features(tr, group)
    device = "CUDA" if name in seq + ["CatBoost", "XGBoost"] else "CPU"
    path = out / (label + "_" + key(spec))
    start = time.perf_counter()
    args = {}
    if name == "Persistence":
        p = va.pm_d5
    elif name == "Weekly":
        p = va.pm_d7.fillna(va.pm_d5)
    elif name in ["ARIMA", "SARIMA", "SARIMAX"]:
        p, args = statistical(name, tr, va)
    elif name in seq:
        from src.models.temporal import train

        p, args = train(name, opt, tr, va, cols, seed, str(path) + ".pt")
    else:
        m = make(name, c, opt)
        args = m.get_params()
        pipe = make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            StandardScaler(),
            m,
        )
        pipe.fit(tr[cols], (tr.y > 150).astype(int) if c else tr.y)
        if name == "XGBoost":
            assert (
                "cuda"
                in json.loads(m.get_booster().save_config())["learner"][
                    "generic_param"
                ]["device"]
            )
            m.set_params(device="cpu")
        if name == "CatBoost":
            assert m.get_all_params()["task_type"] == "GPU"
        if name == "SVC":
            p = expit(pipe.decision_function(va[cols]))
        else:
            p = pipe.predict_proba(va[cols])[:, 1] if c else pipe.predict(va[cols])
        if label.startswith("final"):
            joblib.dump((pipe, cols), str(path) + ".joblib")
    info = dict(
        candidate=key(spec),
        fold=label,
        n=len(tr),
        device=device,
        seconds=time.perf_counter() - start,
        params=args,
        columns=cols
        if name not in ["Weekly", "Persistence", "ARIMA", "SARIMA", "SARIMAX"]
        else name,
    )
    with open("reports/training.jsonl", "a") as f:
        print(json.dumps(info, default=str).replace("NaN", "null"), file=f)
    return np.maximum(np.asarray(p, dtype=float), 0)


def assess(spec, tr, va, i):
    p = predict(spec, tr, va, str(i))
    return va.assign(pred=p, fold=i)[["date", "station", "y", "pm_d5", "pred", "fold"]]


def evaluate(spec, z):
    path = Path("artifacts/predictions") / (key(spec) + ".parquet")
    if path.exists():
        d = pd.read_parquet(path)
    else:
        d = pd.concat(
            [
                assess(
                    spec,
                    z[(z.date < a) & (z.available <= a)],
                    z[(z.date >= a) & (z.date < b)],
                    i,
                )
                for i, (a, b) in enumerate(zip(edges, edges[1:]))
            ]
        )
        assert np.isfinite(d.pred).all()
        d.to_parquet(path)
    reg = spec[1] == "reg"
    cutoff = 150 if reg else choose(d.y, d.pred)
    results = classification(d.y, d.pred, cutoff)
    if reg:
        results.update(regression(d.y, d.pred, d.pm_d5))
    return dict(candidate=key(spec), task=spec[1], n=len(d), cutoff=cutoff, **results)


def search():
    assert Path("reports/gpu.json").exists() and Path("reports/splits.csv").exists()
    z = data()
    import hashlib

    signature = hashlib.sha256(
        Path("data/processed/features.parquet").read_bytes()
    ).hexdigest()
    index = Path("artifacts/predictions/input.sha256")
    if index.exists() and index.read_text().strip() != signature:
        raise RuntimeError(
            "Cached predictions belong to another feature snapshot. Use a fresh run directory."
        )
    index.write_text(signature)
    rows = []
    with threadpool_limits(limits=3):
        for spec in candidates():
            if "--smoke" in sys.argv and spec[0] not in [
                "Persistence",
                "Linear",
                "Logistic",
                "CatBoost",
                "XGBoost",
                "GRU",
            ]:
                continue
            if "--smoke" in sys.argv and spec[3] not in [0, 3]:
                continue
            print(key(spec), flush=True)
            rows.append(evaluate(spec, z))
            target = "smoke" if "--smoke" in sys.argv else "validation"
            pd.DataFrame(rows).to_csv(f"artifacts/metrics/{target}.csv", index=False)


if __name__ == "__main__":
    search()
