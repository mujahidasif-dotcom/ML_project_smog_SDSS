from src.models.search import *
from src.evaluation.metrics import *
import hashlib


def oof(name):
    return pd.read_parquet("artifacts/predictions/" + name + ".parquet")


def select():
    v = pd.read_csv("artifacts/metrics/validation.csv")
    assert len(v) == len(list(candidates()))
    winner = v.loc[v.mae.idxmin(), "candidate"]
    cls = (
        v[(v.task == "cls") & (v.precision >= 0.8)]
        .sort_values(["recall", "precision"], ascending=False)
        .iloc[0]
    )
    d = oof(winner)
    rows = []
    for other in [
        "Persistence_reg_weather_0",
        "CatBoost_reg_weather_0",
        "Linear_reg_weather_0",
        "SARIMA_reg_weather_0",
    ]:
        a = oof(other)
        assert d[["date", "station", "y"]].equals(a[["date", "station", "y"]])
        for weight in [0.25, 0.5]:
            p = d.pred * (1 - weight) + a.pred * weight
            rows.append(
                dict(
                    other=other,
                    weight=weight,
                    **regression(d.y, p, d.pm_d5),
                    **{
                        "fold" + str(i): v
                        for i, v in (d.y - p).abs().groupby(d.fold).mean().items()
                    },
                )
            )
    blends = pd.DataFrame(rows).sort_values("mae")
    blends.to_csv("artifacts/metrics/blends.csv", index=False)
    best = blends.iloc[0]
    weights = {winner: 1.0}
    if best.mae < v.mae.min():
        weights = {winner: 1 - best.weight, best.other: best.weight}
        d.pred = d.pred * (1 - best.weight) + oof(best.other).pred * best.weight
    d["score"] = oof(cls.candidate).pred
    d.to_csv("artifacts/predictions/selection.csv", index=False)
    # Empirical, validation-residual bands. No exchangeability guarantee.
    widths = {}
    for k, g in d.groupby(
        pd.cut(d.pred, [-1, 75, 150, np.inf], labels=["low", "middle", "high"])
    ):
        e = np.abs(g.y - g.pred)
        widths[k] = dict(n=len(g), q90=float(e.quantile(0.9, interpolation="higher")))
    spec = dict(
        reg=weights,
        cls=cls.candidate,
        cutoff=cls.cutoff,
        interval=widths,
        validation=dict(
            **regression(d.y, d.pred, d.pm_d5),
            **classification(d.y, d.score, cls.cutoff),
        ),
        sha256=hashlib.sha256(
            Path("data/processed/features.parquet").read_bytes()
        ).hexdigest(),
    )
    locked = Path("configs/locked.json")
    if Path("artifacts/predictions/test.parquet").exists() and locked.exists():
        if json.loads(locked.read_text()) != spec:
            raise RuntimeError(
                "A previous selection has already been tested. Use a separate run."
            )
    print(spec)
    Path("configs/locked.json").write_text(json.dumps(spec, indent=2))


if __name__ == "__main__":
    select()
