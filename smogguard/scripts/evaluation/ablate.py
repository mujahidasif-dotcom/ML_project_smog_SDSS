from src.models.search import *
from src.evaluation.metrics import *


# Retrospective sensitivity only. Annual fire files and recent OSM are not proven as-of.
def run():
    d = data()
    f = pd.read_parquet("data/processed/fire_features.parquet")
    geo = pd.read_csv("reports/geography.csv")
    z = d.merge(f, on=["station", "date"]).merge(geo, on="station")
    pm = features(z, "E1")
    weather = features(z, "E2")
    fire = weather + list(f.drop(columns=["date", "station"]))
    cams = fire + [c for c in z if c.startswith("cams_")]
    groups = {
        "E1": pm,
        "E2": weather,
        "E3": fire,
        "E4": None,
        "E5": None,
        "E6*": cams,
        "E7*": cams + list(geo.drop(columns="station")),
    }
    rows = []
    for name, cols in groups.items():
        if not cols:
            rows.append(dict(stage=name, status="No authenticated retrieval", n=0))
            continue
        out = []
        for a, b in zip(edges, edges[1:]):
            t = z[(z.date < a) & (z.available <= a)]
            v = z[(z.date >= a) & (z.date < b)]
            m = make_pipeline(
                SimpleImputer(strategy="median", keep_empty_features=True),
                StandardScaler(),
                make("ExtraTrees", False, 0),
            )
            m.fit(t[cols], t.y)
            out.append(v.assign(p=m.predict(v[cols])))
        r = pd.concat(out)
        rows.append(
            dict(
                stage=name,
                n=len(r),
                available=len(z),
                complete_cases=len(r[cols].dropna()),
                status="As-of design" if name in ["E1", "E2"] else "Retrospective only",
                **regression(r.y, r.p, r.pm_d5),
                **classification(r.y, r.p, 150),
            )
        )
    result = pd.DataFrame(rows)
    result.to_csv("artifacts/metrics/ablation.csv", index=False)
    print(result[["stage", "n", "mae", "rmse", "r2"]])


if __name__ == "__main__":
    run()
