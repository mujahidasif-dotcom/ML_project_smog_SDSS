"""CatBoost native TreeSHAP contributions on log odds, in transformed feature order."""

import json, joblib, numpy as np, pandas as pd
from pathlib import Path
from catboost import Pool
from scipy.special import expit

lock = json.loads(Path("configs/locked.json").read_text())
model, cols = joblib.load("artifacts/models/final_" + lock["cls"] + ".joblib")
d = pd.read_parquet("artifacts/predictions/network.parquet")
a = model[-1].get_feature_importance(
    Pool(model[:-1].transform(d[cols])), type="ShapValues"
)
assert np.allclose(expit(a.sum(axis=1)), d.score, atol=1e-6)
terms = pd.DataFrame(a, columns=cols + ["base_logit"])
terms.to_parquet("artifacts/explanations/classifier_shap.parquet")
terms.loc[d.eligible & (d.station != 6135351), cols].abs().mean().sort_values(
    ascending=False
).to_csv("artifacts/explanations/classifier_importance.csv")
