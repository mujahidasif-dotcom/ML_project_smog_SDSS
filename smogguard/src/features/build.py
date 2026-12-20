import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from src.data.audit import config

root = Path("data/raw")


def ambient(kind):
    a = []
    for f in sorted(root.glob(kind + "_*.json")):
        r = json.loads(f.read_bytes())
        assert r["utc_offset_seconds"] == 18000
        a.append(pd.DataFrame(r["hourly"]))
    if not a:
        return pd.DataFrame(index=pd.DatetimeIndex([], name="date"))
    df = pd.concat(a).drop_duplicates("time", keep="last")
    df.index = pd.to_datetime(df.pop("time"))
    df.columns = df.columns.str.replace("_previous_day2", "")
    df = df.apply(pd.to_numeric, errors="coerce").dropna(axis=1, how="all")
    if "wind_direction_10m" in df:
        ang = np.deg2rad(df.pop("wind_direction_10m"))
        df["wind_sin"] = np.sin(ang)
        df["wind_cos"] = np.cos(ang)
    grp = df.resample("D")
    out = grp.mean().where(grp.count() >= 18)
    if "precipitation" in out:
        out["precipitation"] = grp.precipitation.sum(min_count=18)
    out.index += pd.Timedelta(days={"era5": 8, "gfs": 0, "cams": 3}[kind])
    return out.add_prefix(kind + "_")


def history(d):
    d = d.sort_index().asfreq("D")
    idx = d.index
    for lag in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18):
        ok = d.available.shift(lag) <= idx
        d[f"pm_d{lag}"] = d.y.shift(lag).where(ok)
        if lag == 5:
            for k in ["peak", "sd", "hours"]:
                d["pm_" + k] = d[k].shift(5).where(ok)
    for n in [3, 7, 14]:
        x = d[[f"pm_d{i}" for i in range(5, 5 + n)]]
        d[f"pm_mean{n}"] = x.mean(axis=1)
        d[f"pm_sd{n}"] = x.std(axis=1)
    for period, phase in [
        ("annual", 2 * np.pi * idx.day_of_year / 365.25),
        ("week", 2 * np.pi * idx.day_of_week / 7),
    ]:
        d[period + "_sin"] = np.sin(phase)
        d[period + "_cos"] = np.cos(phase)
    d["month"] = idx.month
    d["winter"] = idx.month.isin([12, 1, 2]).astype(int)
    return d


def build():
    daily = pd.read_parquet("data/interim/daily.parquet")
    frames = []
    for station, d in daily[daily.station != 6135351].groupby("station"):
        z = d.set_index("date").reindex(
            pd.date_range(
                d.date.min(), d.date.max() + pd.Timedelta(days=5), name="date"
            )
        )
        z["station"] = station
        frames.append(history(z))
    df = pd.concat(frames)
    for kind in ["era5", "gfs", "cams"]:
        df = df.join(ambient(kind))
    df = df.sort_index().reset_index()
    df["eligible"] = df.pm_d5.notna() & df.y.notna()
    df.to_parquet("data/processed/features.parquet", index=False)
    z = df[df.eligible]
    z.notna().sum().to_csv("reports/feature_coverage.csv")
    stats = []
    for a, b in zip(config["fold_edges"], config["fold_edges"][1:] + ["2100-01-01"]):
        tr = z[(z.date < a) & (z.available <= a)]
        va = z[(z.date >= a) & (z.date < b)]
        if a != config["test_start"]:
            va = va[va.available <= config["test_start"]]
        stats.append(
            dict(
                start=a,
                training=len(tr),
                train_dates=tr.date.nunique(),
                evaluation=len(va),
                dates=va.date.nunique(),
                events=int((va.y > 150).sum()),
                stations=va.station.nunique(),
                full_gfs=va.gfs_temperature_2m.count(),
                complete14=va[[f"pm_d{i}" for i in range(5, 19)]].dropna().shape[0],
            )
        )
    print(pd.DataFrame(stats))
    pd.DataFrame(stats).to_csv("reports/splits.csv", index=False)
    print(z.groupby("station").date.agg(["min", "max", "size"]))
    print(
        df[df.pm_d5.notna()].tail()[
            ["date", "station", "pm_d5", "gfs_temperature_2m", "era5_temperature_2m"]
        ]
    )


if __name__ == "__main__":
    build()
