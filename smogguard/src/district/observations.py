"""New OpenAQ stations are a distinct cohort. Hour bins are in Pakistan local time."""

import json, csv, gzip, hashlib
import numpy as np, pandas as pd, geopandas as gp, shapely as sh
from src.data.audit import aggregate
from src.district.grid import root, rep, utm, district, static, grid, cfg


def read_site(sid, jobs):
    dst = root / "clean" / f"{sid}.parquet"
    if dst.exists():
        return pd.read_parquet(dst)
    data = []
    for key, etag, t in jobs:
        path = root / "archive" / key.split("/")[-1]
        blob = path.read_bytes()
        assert hashlib.md5(blob).hexdigest() == etag
        for r in csv.DictReader(gzip.decompress(blob).decode().splitlines()):
            if r["parameter"] == "pm25":
                assert int(r["location_id"]) == int(sid) and r["units"] == "µg/m³"
                data.append({**r, "available": t})
    f = pd.DataFrame(data)
    for k in ["lat", "lon", "value"]:
        f[k] = pd.to_numeric(f[k], errors="coerce")
    for k, source in [("time", "datetime"), ("available", "available")]:
        f[k] = (
            pd.to_datetime(f[source], format="mixed", utc=True)
            .dt.tz_convert("Asia/Karachi")
            .dt.tz_localize(None)
        )
    dst.parent.mkdir(exist_ok=True, parents=True)
    f.to_parquet(dst)
    return f


def audit(limit=None):
    sites = json.loads((root / "selected.json").read_bytes())
    points = []
    days = []
    for sid, jobs in list(sites.items())[:limit]:
        f = read_site(sid, jobs)
        ok = np.isfinite(f.value) & (f.value >= 0)
        dup = f.duplicated(["time", "value", "sensors_id"])
        valid = f[ok & ~dup]
        positions = valid[["lon", "lat"]].drop_duplicates()
        pts = gp.GeoSeries(
            gp.points_from_xy(positions.lon, positions.lat), crs=4326
        ).to_crs(utm)
        stable = pts.union_all().convex_hull.length < 200
        # Exclude mobile or ambiguous identities, retain extreme measurements.
        if (
            not stable
            or not pts.covered_by(district).all()
            or valid.sensors_id.nunique() != 1
        ):
            print("review", sid, len(positions), valid.sensors_id.nunique(), flush=True)
            continue
        v = valid.groupby("time", as_index=False).agg(
            value=("value", "mean"), available=("available", "max")
        )
        h, d = aggregate(v)
        d["station"] = int(sid)
        d["flat"] = (d.sd == 0) & (d.hours >= 18)
        days.append(d.reset_index(names="date"))
        points.append(
            dict(
                station=int(sid),
                sensor=valid.sensors_id.iloc[-1],
                name=valid.location.iloc[-1].rsplit("-", 1)[0],
                files=len(jobs),
                raw=len(f),
                invalid=int((~ok).sum()),
                duplicates=int(dup.sum()),
                valid=len(valid),
                first=v.time.min(),
                last=v.time.max(),
                latest=v.value.iloc[-1],
                lat=valid.lat.median(),
                lon=valid.lon.median(),
                days=int(d.y.count()),
                flat=int(d.flat.sum()),
                missing_pct=100 * (1 - len(h) / (len(d) * 24)),
                extreme_hours=int((h.pm > 500).sum()),
                geometry=pts.iloc[0],
            )
        )
    daily = pd.concat(days, ignore_index=True)
    pts = gp.GeoDataFrame(points, crs=utm).merge(
        pd.read_csv(rep / "metadata.csv"), on="station"
    )
    g = static()
    pts = gp.sjoin(pts, g[["cell", "geometry"]], predicate="within").drop(
        columns="index_right"
    )
    assert len(pts) == len(points) and pts.cell.notna().all()
    print(
        "sites",
        len(pts),
        "cells",
        pts.cell.nunique(),
        "pm",
        pts.valid.sum(),
        "daily",
        daily.y.count(),
        "flat",
        daily.flat.sum(),
        flush=True,
    )
    if limit:
        return
    pts.drop(columns="geometry").to_csv(rep / "stations.csv", index=False)
    daily = daily.merge(pts[["station", "cell"]], on="station")
    daily.to_parquet(root / "daily.parquet", index=False)
    dev = daily[
        daily.y.notna()
        & (daily.date < cfg["temporal_test_start"])
        & (daily.available <= cfg["temporal_test_start"])
    ]
    result = []
    for step in (2500, 5000, 10000):
        squares = grid(step)
        inside = gp.sjoin(
            pts.loc[pts.station.isin(dev.station), ["station", "geometry"]],
            squares[["cell", "geometry"]],
            predicate="within",
        )
        result.append(
            dict(
                step=step,
                cells=len(squares),
                occupied=inside.cell.nunique(),
                occupied_km2=squares[squares.cell.isin(inside.cell)].km2.sum(),
            )
        )
    pd.DataFrame(result).to_csv(rep / "scale.csv", index=False)
    print(result)
    print(dev.groupby(dev.date.dt.to_period("M")).y.agg(["size", "mean"]))


if __name__ == "__main__":
    audit()
