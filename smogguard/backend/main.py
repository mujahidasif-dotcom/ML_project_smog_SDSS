from pathlib import Path
import json, math
import numpy as np, pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.gzip import GZipMiddleware
from src.sdss.priority import score, recommend
from backend.district import router as district_router
from pyproj import Transformer

app = FastAPI(title="SMOGGUARD • Lahore", version="1.0")
app.add_middleware(GZipMiddleware, minimum_size=1500)
app.include_router(district_router)


def load(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def rows(path):
    return json.loads(
        pd.read_csv(path).rename(columns={"Unnamed: 0": ""}).to_json(orient="records")
    )


def metric(k):
    return rows("artifacts/metrics/" + k + ".csv")


fc = pd.read_parquet("artifacts/predictions/network.parquet")
terms = pd.read_parquet("artifacts/explanations/individual.parquet")
dates = fc.date.dt.strftime("%Y-%m-%d")
stations = rows("reports/audit.csv")
geo = {s["station"]: s for s in rows("reports/geography.csv")}
zones = load("data/spatial/zones.json")
history = pd.read_parquet("data/interim/daily.parquet")
lock = load("configs/locked.json")
proj = Transformer.from_crs(4326, 32643, always_xy=True)
logs = [json.loads(s) for s in Path("reports/regional.jsonl").read_text().splitlines()]


def fire_data():
    z = pd.read_parquet("data/processed/fires.parquet")
    nrt = Path("data/processed/nrt.parquet")
    if nrt.exists():
        z = pd.concat([z, pd.read_parquet(nrt)])
    x, y = proj.transform(74.34, 31.55)
    return z[np.hypot(z.x - x, z.y_m - y) < 225000].sort_values("time")


fire = fire_data()


@app.get("/api/overview")
def overview():
    runs = pd.read_json("reports/training.jsonl", lines=True)
    return dict(
        dates=sorted(dates.unique()),
        stations=stations,
        gpu=load("reports/gpu.json"),
        seconds=runs.groupby(runs.candidate.str.split("_").str[0])
        .seconds.sum()
        .to_dict(),
        targets=metric("goals"),
        metrics=load("artifacts/metrics/test.json"),
        external=load("artifacts/metrics/external.json"),
        groups=metric("groups"),
        validation=metric("validation"),
        ablation=metric("ablation"),
        importance=rows("artifacts/explanations/global.csv"),
        base=load("artifacts/explanations/base.json"),
        cutoff=lock["cutoff"],
        sources=load("reports/manifest.json"),
        files=sum(s["files"] for s in stations),
        retrieved=max(r["retrieved"] for r in logs if "retrieved" in r),
    )


@app.get("/api/forecast/{day}")
def forecast(day: str, weights: str = "40,30,20,10"):
    d = fc[dates == day]
    if d.empty:
        raise HTTPException(404, "No available forecasts")
    try:
        w = list(map(float, weights.split(",")))
    except ValueError:
        raise HTTPException(422, "Invalid weights")
    snapshot = zones[",".join(map(str, sorted(d.station)))]
    end = pd.Timestamp(day) - pd.Timedelta(hours=6)
    lo, hi = fire.time.searchsorted([end - pd.Timedelta(hours=24), end])
    b = fire.iloc[lo:hi]
    # Avoid claiming coverage for snapshots outside the available fire archive.
    if (
        day.startswith("2026")
        and not b.empty
        and ("nrt_" not in b.source.iloc[-1] or end > fire.time.max())
    ):
        b = b.iloc[:0]
    result = []
    for i, r in d.iterrows():
        s = next(s for s in stations if s["station"] == r.station)
        zone = next(z for z in snapshot["zones"] if z["station"] == r.station)
        item = {
            **s,
            **geo[r.station],
            **zone,
            **json.loads(
                r[
                    [
                        "pred",
                        "y",
                        "score",
                        "alert",
                        "lower",
                        "upper",
                        "pm_d5",
                        "gfs_temperature_2m",
                        "gfs_wind_speed_10m",
                        "era5_boundary_layer_height",
                    ]
                ].to_json()
            ),
        }
        if len(b):
            x, y = proj.transform(s["lon"], s["lat"])
            dx = b.x - x
            dy = b.y_m - y
            km = np.hypot(dx, dy) / 1000
            item["upwind"] = int(
                ((dx * r.gfs_wind_sin + dy * r.gfs_wind_cos > 0) & (km <= 200)).sum()
            )
        try:
            item.update(default=score(item)["priority"], **score(item, w))
        except ValueError as err:
            raise HTTPException(422, str(err))
        item["advice"] = recommend(item)
        vals = terms.loc[i]
        item["explain"] = vals[vals.abs().nlargest(8).index].to_dict()
        a = fc[
            (fc.station == r.station)
            & (fc.date <= r.date)
            & (fc.date > r.date - pd.Timedelta(days=30))
        ]
        item["trend"] = json.loads(
            a[["date", "pred", "y"]].to_json(orient="records", date_format="iso")
        )
        result.append(item)
    dots = json.loads(
        b[["longitude", "latitude", "frp", "confidence", "time"]].to_json(
            orient="records", date_format="iso"
        )
    )
    return dict(
        day=day,
        **{k: v for k, v in snapshot.items() if k != "zones"},
        sites=sorted(result, key=lambda r: -r["priority"]),
        fires=dots,
    )


@app.get("/api/layers/{name}")
def layer(name: str):
    if name not in ["district", "land", "roads", "facilities"]:
        raise HTTPException(404)
    return FileResponse(
        f"data/spatial/{name}.geojson", media_type="application/geo+json"
    )


@app.get("/api/history/{station}")
def daily(station: int):
    d = history[history.station == station]
    if not len(d):
        raise HTTPException(404)
    return json.loads(
        d[["date", "y", "hours"]].to_json(orient="records", date_format="iso")
    )


if Path("frontend/dist").exists():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="client")
