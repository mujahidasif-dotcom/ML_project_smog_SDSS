"""Conditional least squares log AR(1) with optional multiplicative seasonal AR and exogenous regressors."""

import numpy as np
from scipy.optimize import least_squares


def statistical(kind, tr, va):
    season = kind != "ARIMA"
    ex = kind == "SARIMAX"
    cols = ["gfs_temperature_2m", "gfs_wind_speed_10m"] if ex else []

    def features(d):
        return np.column_stack([np.ones(len(d))] + [d[c].to_numpy() / 20 for c in cols])

    x = features(tr)
    xv = features(va)
    # Conditional model fitted to contiguous observations known by the fold boundary.
    y = np.log1p(tr.y.to_numpy())
    lags = [
        tr.groupby("station")
        .y.shift(k)
        .where(tr.groupby("station").date.diff(k).dt.days == k)
        for k in [1, 7, 8]
    ]
    u, v, w = [np.log1p(s.to_numpy()) for s in lags]
    ok = np.isfinite(x).all(1) & np.isfinite(y + u + (v + w if season else 0))

    def residual(q):
        r, a = q[:2]
        return (
            y[ok]
            - x[ok] @ q[2:]
            - r * u[ok]
            - (a * (v[ok] - r * w[ok]) if season else 0)
        )

    q = least_squares(
        residual,
        [0.7, 0] + [0] * x.shape[1],
        bounds=([-0.98, -0.98] + [-20] * x.shape[1], [0.98, 0.98] + [20] * x.shape[1]),
    ).x
    r, a = q[:2]
    hist = {i: np.log1p(va[f"pm_d{i}"].to_numpy()) for i in range(5, 13)}
    # Fixed issue-day weather scenario for all recursive steps (no observed future weather).
    for k in range(4, -1, -1):
        hist[k] = (
            xv @ q[2:]
            + r * hist[k + 1]
            + (a * (hist[k + 7] - r * hist[k + 8]) if season else 0)
        )
    return np.where(np.isfinite(hist[0]), np.expm1(hist[0]), va.pm_d5), dict(
        params=q.tolist(), fitted=int(ok.sum()), fallback=int(np.isnan(hist[0]).sum())
    )
