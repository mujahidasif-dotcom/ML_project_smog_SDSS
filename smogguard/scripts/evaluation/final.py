from src.models.search import *
import hashlib
from src.evaluation.metrics import *

lock = json.loads(Path("configs/locked.json").read_text())
specs = {key(s): s for s in candidates()}


def fit(tr, va, label):
    p = sum(
        weight * predict(specs[name], tr, va, label)
        for name, weight in lock["reg"].items()
    )
    score = predict(specs[lock["cls"]], tr, va, label)
    widths = np.select(
        [p <= 75, p <= 150],
        [lock["interval"][k]["q90"] for k in ["low", "middle"]],
        default=lock["interval"]["high"]["q90"],
    )
    return va.assign(
        pred=p,
        score=score,
        alert=score > lock["cutoff"],
        lower=np.maximum(0, p - widths),
        upper=p + widths,
    )


def metrics(d):
    return dict(
        n=len(d),
        events=int((d.y > 150).sum()),
        prevalence=(d.y > 150).mean(),
        coverage=d.y.between(d.lower, d.upper).mean(),
        width=(d.upper - d.lower).mean(),
        persistence=sk.mean_absolute_error(d.y, d.pm_d5),
        **regression(d.y, d.pred, d.pm_d5),
        **classification(d.y, d.score, lock["cutoff"]),
    )


def run():
    path = Path("data/processed/features.parquet")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == lock["sha256"]
    target = Path("artifacts/predictions/test.parquet")
    tr = data()
    if not target.exists():
        df = pd.read_parquet(path)
        va = df[(df.date >= test) & df.pm_d5.notna()]
        assert (tr.available <= va.date.min()).all()
        forecasts = fit(tr, va, "final")
        forecasts.to_parquet(target, index=False)
    forecasts = pd.read_parquet(target)
    d = forecasts[forecasts.eligible]
    report = metrics(d)
    report["derived"] = classification(d.y, d.pred, 150)
    report["brier"] = sk.brier_score_loss(d.y > 150, d.score)
    print(report, flush=True)
    Path("artifacts/metrics/test.json").write_text(json.dumps(report, indent=2))
    goals = []
    for k, (minimum, desired) in cfg["targets"].items():
        sign = -1 if k in ["mae", "rmse"] else 1
        goals.append(
            dict(
                metric=k,
                value=report[k],
                minimum=minimum,
                desired=desired,
                passed=bool(sign * report[k] >= sign * minimum),
                stretch=bool(sign * report[k] >= sign * desired),
            )
        )
    pd.DataFrame(goals).to_csv("artifacts/metrics/goals.csv", index=False)
    d[(d.y > 150) & ~d.alert].to_csv("reports/missed.csv", index=False)
    sections = [("winter", d[d.winter == 1]), ("extreme >300", d[d.y > 300])]
    for col in [
        "station",
        d.date.dt.to_period("Q"),
        np.array(["DJF", "MAM", "JJA", "SON"])[d.date.dt.month % 12 // 3],
    ]:
        sections += list(d.groupby(col))
    pd.DataFrame(
        [dict(group=str(k), **metrics(z)) for k, z in sections if len(z)]
    ).to_csv("artifacts/metrics/groups.csv", index=False)
    loso = []
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        for sid, v in tr[(tr.date >= a) & (tr.date < b)].groupby("station"):
            t = tr[(tr.date < a) & (tr.available <= a) & (tr.station != sid)]
            if len(t) >= 100 and (t.y > 150).nunique() == 2 and len(v) >= 10:
                loso.append(
                    dict(
                        fold=i,
                        station=sid,
                        training=len(t),
                        **metrics(fit(t, v, f"omit{sid}-{i}")),
                    )
                )
    pd.DataFrame(loso).to_csv("artifacts/metrics/loso.csv", index=False)


if __name__ == "__main__":
    run()
