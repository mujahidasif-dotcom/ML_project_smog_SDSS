"""Clipped vector areas and raster delivery of 5 km cell values with explicit support masks."""

import json
import numpy as np, pandas as pd, geopandas as gp, shapely as sh
from scipy.spatial import cKDTree
from rasterio.transform import from_origin
from rasterio.features import rasterize
from src.district.grid import (
    cfg,
    root,
    out,
    rep,
    static,
    utm,
    base,
    district,
    geojson,
    rio,
    to_utm,
)
from src.district.models import cut, cols, cache
from src.district.evaluate import infer

maps = out / "maps"
maps.mkdir(exist_ok=True)


def join_cells(data, g):
    z = gp.sjoin(data, g[["cell", "geometry"]], how="inner", predicate="intersects")
    return z.loc[~z.index.duplicated()].copy()


def resources(g):
    with rio.open(base / "population.tif") as src:
        a = src.read(1, masked=True)
        i, j = np.where((~a.mask) & (a.data > 0))
        x, y = rio.transform.xy(src.transform, i, j)
        p = gp.GeoDataFrame(
            dict(people=a.data[i, j].astype(float)),
            geometry=gp.points_from_xy(x, y),
            crs=4326,
        ).to_crs(utm)
    f = gp.read_file(base / "facilities.geojson").to_crs(utm)
    return join_cells(p, g), join_cells(f, g)


def stations():
    d = pd.concat(
        [
            pd.read_parquet(root / "daily.parquet"),
            pd.read_parquet("data/interim/daily.parquet"),
        ],
        ignore_index=True,
    )
    s = pd.concat([pd.read_csv(rep / "stations.csv"), pd.read_csv("reports/audit.csv")])
    s = s[["station", "name", "lat", "lon", "last", "latest"]]
    s["px"], s["py"] = to_utm(s.lon.values, s.lat.values)
    return d, s


def support(day, d, s):
    history = d[
        (d.date == day - pd.Timedelta(days=5)) & (d.available <= day) & d.y.notna()
    ]
    actual = d[(d.date == day) & d.y.notna()][["station", "y"]].rename(
        columns={"y": "actual"}
    )
    return s.merge(
        history[["station", "y"]].rename(columns={"y": "prior"}),
        on="station",
        how="left",
    ).merge(actual, on="station", how="left")


def context(z, users, fac, mon, train_tree):
    active = mon.dropna(subset=["prior"])
    radius = cfg["coverage_radius_m"]
    tree = cKDTree(active[["px", "py"]])
    z["distance_km"] = tree.query(z[["px", "py"]])[0] / 1000
    z["training_km"] = train_tree.query(z[["px", "py"]])[0] / 1000
    for frame, name in [
        (users, "near_people"),
        (fac[fac.kind == "school"], "near_schools"),
        (fac[fac.kind == "hospital"], "near_hospitals"),
    ]:
        near = (
            tree.query(np.column_stack((frame.geometry.x, frame.geometry.y)))[0]
            <= radius
        )
        grouped = frame[near].groupby("cell")
        q = grouped.people.sum() if name == "near_people" else grouped.size()
        z[name] = z.cell.map(q).fillna(0).round().astype(int)
    circles = sh.union_all(
        sh.buffer(sh.points(active.px, active.py), radius, quad_segs=32)
    ).intersection(district)
    z["covered"] = z.geometry.intersection(circles).area / z.geometry.area
    z["gap"] = 1 - z.covered
    z["inputs"] = z[cols].notna().all(axis=1).astype(int)
    z["status"] = np.where(
        z.inputs == 0,
        0,
        np.where(z.training_km > cfg["extrapolation_warning_m"] / 1000, 1, 2),
    )
    z["uncertainty"] = z.upper - z.lower
    return circles


def hotspots(z, day, fire):
    # NOAA-20 snapshot is dated separately, never read by the training pipeline.
    z["upwind_frp"] = np.nan
    if day != pd.Timestamp(cfg["snapshot"]):
        return
    t = day - pd.Timedelta(hours=24)
    b = fire[(fire.time >= t - pd.Timedelta(hours=24)) & (fire.time < t)]
    if b.empty:
        return
    dx = b.x.values[None, :] - z.px.values[:, None]
    dy = b.y_m.values[None, :] - z.py.values[:, None]
    km = np.hypot(dx, dy) / 1000
    align = (
        dx * z.gfs_wind_sin.values[:, None] + dy * z.gfs_wind_cos.values[:, None]
    ) / np.maximum(km * 1000, 1)
    z["upwind_frp"] = (
        b.frp.values * align.clip(0, 1) * np.exp(-km / 100) * (km <= 200)
    ).sum(1)


def rasters(z, day, path, circles):
    res = 100
    x, y, X, Y = district.bounds
    shape = (int(np.ceil((Y - y) / res)), int(np.ceil((X - x) / res)))
    transform = from_origin(x, Y, res, res)
    ids = rasterize(
        [(g, i) for i, g in enumerate(z.geometry)],
        out_shape=shape,
        transform=transform,
        fill=-1,
        dtype="int32",
    )
    cover = (
        rasterize(
            [(circles, 1)], out_shape=shape, transform=transform, fill=0, dtype="uint8"
        )
        if not circles.is_empty
        else np.zeros(shape)
    )
    with rio.open(
        path,
        "w",
        driver="GTiff",
        width=shape[1],
        height=shape[0],
        count=7,
        dtype="float32",
        crs=utm,
        transform=transform,
        nodata=-9999,
        compress="deflate",
    ) as ds:
        ds.update_tags(
            issue=day + "T00:00:00+05:00",
            horizon="24 hours",
            support="5000 m planning grid, experimental",
            delivery_pixel_m=res,
            mask="0 incomplete, 1 extrapolation, 2 within 10 km of training site",
        )
        for n, k in enumerate(
            [
                "pred",
                "lower",
                "upper",
                "uncertainty",
                "coverage",
                "monitoring_gap",
                "status",
            ],
            1,
        ):
            arr = (
                cover
                if k == "coverage"
                else (1 - cover if k == "monitoring_gap" else z[k].values[ids])
            )
            mask = (ids >= 0) & np.isfinite(arr)
            if n <= 4:
                mask &= z.inputs.values[ids] == 1
            ds.write(
                np.where(mask, arr.astype("float32"), -9999.0).astype("float32"), n
            )
            ds.set_band_description(n, k + (" (ug/m3)" if n <= 4 else ""))


def export():
    g = static()
    people, fac = resources(g)
    d, s = stations()
    all_info = json.loads((cache / "all.json").read_text())
    train_tree = cKDTree(s[s.station.isin(all_info["training_sites"])][["px", "py"]])
    dates = pd.read_parquet("artifacts/predictions/network.parquet").date.unique()
    design = pd.read_parquet(root / "design.parquet")
    designs = design[(design.date >= cut) & (design.date.isin(dates))]
    fire = pd.read_parquet("data/processed/nrt.parquet")
    pred = infer(designs, "all")
    report = []
    for day, b in pred.groupby("date"):
        stamp = str(day.date())
        folder = maps / stamp
        folder.mkdir(exist_ok=True)
        meta = folder / "summary.json"
        if meta.exists():
            report.append(json.loads(meta.read_text()))
            continue
        z = gp.GeoDataFrame(b.merge(g[["cell", "geometry"]], on="cell"), crs=utm)
        mon = support(day, d, s)
        circles = context(z, people, fac, mon, train_tree)
        hotspots(z, day, fire)
        z["issue"] = stamp + "T00:00:00+05:00"
        z["units"] = "ug/m3"
        z["method"] = "Experimental " + all_info["model"]
        z.loc[z.inputs == 0, ["pred", "lower", "upper", "uncertainty"]] = np.nan
        z["people"] = z.people.round().astype(int)
        z = z[
            [
                "cell",
                "issue",
                "method",
                "units",
                "km2",
                "pred",
                "lower",
                "upper",
                "uncertainty",
                "training_km",
                "distance_km",
                "covered",
                "gap",
                "status",
                "near_people",
                "near_schools",
                "near_hospitals",
                "people",
                "schools",
                "hospitals",
                "road_density",
                "industrial_km",
                "built",
                "crop",
                "vegetation",
                "edgar_t",
                "upwind_frp",
                "cams_pm2_5",
                "inputs",
                "geometry",
            ]
        ]
        geojson(z, folder / "cells.geojson")
        areas = gp.GeoDataFrame(
            dict(kind=["coverage", "gap"], issue=[stamp + "T00:00:00+05:00"] * 2),
            geometry=[circles, district.difference(circles)],
            crs=utm,
        )
        geojson(areas, folder / "coverage.geojson")
        mon.drop(columns=["px", "py"]).to_json(
            folder / "stations.json", orient="records"
        )
        rasters(z, stamp, folder / "forecast.tif", circles)
        summary = dict(
            date=stamp,
            sites=int(mon.prior.count()),
            area_pct=100 * circles.area / district.area,
            cells=len(z),
            extrapolated=int((z.status == 1).sum()),
            mode=all_info["model"],
            cams=stamp == cfg["snapshot"],
            low=float(z.pred.min()),
            high=float(z.pred.max()),
            hot=int((z.pred > 150).sum()),
        )
        meta.write_text(json.dumps(summary))
        report.append(summary)
    pd.DataFrame(report).to_csv(rep / "dates.csv", index=False)
    print(len(report), report[-1])


if __name__ == "__main__":
    export()
