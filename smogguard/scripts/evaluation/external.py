"""Transfer the frozen models to the subsequently identified GCU site, without refitting."""

from scripts.evaluation.final import lock, metrics, out
from src.features.build import history, ambient
import pandas as pd, numpy as np, json, joblib
from pathlib import Path


def external():
    z = pd.read_parquet("data/interim/daily.parquet").query("station==6135351")
    z = z.set_index("date").reindex(
        pd.date_range(z.date.min(), z.date.max() + pd.Timedelta(days=5), name="date")
    )
    z["station"] = 6135351
    z = history(z)
    for kind in ["era5", "gfs", "cams"]:
        z = z.join(ambient(kind))
    z = z[z.pm_d5.notna()].reset_index()

    def pred(name, classification=False):
        m, c = joblib.load(out / ("final_" + name + ".joblib"))
        return (
            m.predict_proba(z[c])[:, 1]
            if classification
            else np.maximum(m.predict(z[c]), 0)
        )

    p = sum(w * pred(name) for name, w in lock["reg"].items())
    score = pred(lock["cls"], True)
    widths = np.select(
        [p <= 75, p <= 150],
        [lock["interval"][k]["q90"] for k in ["low", "middle"]],
        default=lock["interval"]["high"]["q90"],
    )
    z = z.assign(
        pred=p,
        score=score,
        alert=score > lock["cutoff"],
        lower=np.maximum(0, p - widths),
        upper=p + widths,
        eligible=z.y.notna(),
    )
    m = metrics(z[z.eligible])
    print(m)
    Path("artifacts/metrics/external.json").write_text(json.dumps(m, indent=2))
    z.to_parquet("artifacts/predictions/gcu.parquet", index=False)
    pd.concat(
        [pd.read_parquet("artifacts/predictions/test.parquet"), z], ignore_index=True
    ).to_parquet("artifacts/predictions/network.parquet", index=False)


if __name__ == "__main__":
    external()
