from src.models.search import *
import shap
import matplotlib.pyplot as plt
from sklearn import metrics as sk

lock = json.loads(Path("configs/locked.json").read_text())
z = pd.read_parquet("artifacts/predictions/network.parquet")
d = z[z.eligible & (z.station != 6135351)]
terms = pd.DataFrame(index=z.index)
base = 0
for name, w in lock["reg"].items():
    pipe, cols = joblib.load(out / ("final_" + name + ".joblib"))
    x = pipe[:-1].transform(z[cols])
    model = pipe[-1]
    if name.startswith("ExtraTrees"):
        explainer = shap.TreeExplainer(model)
        a = explainer.shap_values(x)
        base += w * float(np.asarray(explainer.expected_value).item())
        pd.DataFrame(a, columns=cols).to_parquet(
            "artifacts/explanations/tree_shap.parquet"
        )
    else:
        a = x * model.coef_
        base += w * model.intercept_
    terms = terms.add(pd.DataFrame(a * w, columns=cols), fill_value=0)
terms["nonnegative_clip"] = z.pred - base - terms.sum(axis=1)
assert np.allclose(terms.sum(axis=1) + base, z.pred)
terms.to_parquet("artifacts/explanations/individual.parquet")
importance = terms.loc[d.index].abs().mean().sort_values(ascending=False)
importance.to_csv("artifacts/explanations/global.csv", header=["importance"])
Path("artifacts/explanations/base.json").write_text(json.dumps(float(base)))
fig, ax = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
importance.head(10)[::-1].plot.barh(ax=ax[0], title="Mean absolute contribution")
terms.iloc[-1].reindex(terms.iloc[-1].abs().nlargest(10).index)[::-1].plot.barh(
    ax=ax[1], title="Latest forecast contributions"
)
fig.savefig("artifacts/figures/explanations.png")
fig, axs = plt.subplots(2, 3, figsize=(15, 8), layout="constrained")
a, b, c, e, f, g = axs.flat
a.scatter(d.y, d.pred, s=6)
a.plot([0, d.y.max()], [0, d.y.max()])
a.set(xlabel="Measured", ylabel="Forecast")
b.scatter(d.pred, d.pred - d.y, s=6)
b.axhline(0)
b.set(xlabel="Forecast", ylabel="Error")
sk.RocCurveDisplay.from_predictions(d.y > 150, d.score, ax=c)
sk.PrecisionRecallDisplay.from_predictions(d.y > 150, d.score, ax=e)
sk.ConfusionMatrixDisplay.from_predictions(d.y > 150, d.alert, ax=f, colorbar=False)
v = pd.read_csv("artifacts/metrics/validation.csv")
v.nsmallest(10, "mae").sort_values("mae", ascending=False).plot.barh(
    x="candidate", y="mae", ax=g, title="Development MAE"
)
fig.savefig("artifacts/figures/test.png")
fig, axs = plt.subplots(d.station.nunique(), 1, figsize=(14, 8), layout="constrained")
for ax, (sid, s) in zip(axs, d.groupby("station")):
    q = s.set_index("date").asfreq("D")
    ax.fill_between(q.index, q.lower, q.upper, alpha=0.2)
    ax.plot(q.index, q.y, ".", label="Actual")
    ax.plot(q.index, q.pred, label="Forecast")
    ax.set_ylabel(str(sid))
    ax.legend()
fig.savefig("artifacts/figures/timeseries.png")
