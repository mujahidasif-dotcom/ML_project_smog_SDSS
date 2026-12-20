"""District planning grid. No monitor information enters these predictors."""

import json
import numpy as np, pandas as pd, geopandas as gp, shapely as sh
from src.district.acquire import root, rep
from src.spatial.zones import base, utm, district, degrees, cover, edgar, rio
from src.features.build import ambient
from pathlib import Path
from pyproj import Transformer

cfg = json.loads(Path("configs/district.json").read_text("utf-8-sig"))
out = Path("artifacts/district")
out.mkdir(parents=True, exist_ok=True)
size = cfg["grid_m"]
startx, starty, endx, endy = district.bounds
to_utm = Transformer.from_crs(4326, utm, always_xy=True).transform


def geojson(frame, path):
    data = frame.to_crs(4326)
    data.to_file(path, driver="GeoJSON")


def grid(step):
    parts = []
    for x in range(int(startx // step) * step, int(endx) + 1, step):
        for y in range(int(starty // step) * step, int(endy) + 1, step):
            geom = sh.box(x, y, x + step, y + step).intersection(district)
            if geom.area > 0:
                p = geom.centroid
                if not geom.covers(p):
                    p = geom.representative_point()
                parts.append(
                    dict(
                        cell=f"L{x // step}-{y // step}",
                        x=x,
                        y=y,
                        px=p.x,
                        py=p.y,
                        km2=geom.area / 1e6,
                        geometry=geom,
                    )
                )
    return gp.GeoDataFrame(parts, crs=utm)


def static():
    path = root / "grid.parquet"
    if path.exists():
        return gp.read_parquet(path)
    g = grid(size)
    assert abs(g.area.sum() - district.area) < 1
    em = edgar()
    roads = gp.read_parquet(base / "lines.parquet")
    industry = (
        gp.read_parquet(base / "multipolygons.parquet")
        .query("kind=='industrial'")
        .geometry.union_all()
    )
    geos = []
    for i, c in g.iterrows():
        p = sh.Point(c.px, c.py)
        pt = degrees(p)
        near = roads.iloc[roads.sindex.query(c.geometry, predicate="intersects")]
        values = cover(c.geometry)
        assert all(np.isfinite(v) for v in values.values())
        geos.append(
            dict(
                lon=pt.x,
                lat=pt.y,
                road_density=near.intersection(c.geometry).length.sum() / 1000 / c.km2,
                industrial_km=industry.distance(p) / 1000,
                industrial_share=industry.intersection(c.geometry).area
                / c.geometry.area,
                edgar_t=float(
                    em.loc[
                        ((em.lon - pt.x) ** 2 + (em.lat - pt.y) ** 2).idxmin(),
                        "emission",
                    ]
                ),
                **values,
            )
        )
    g = g.join(pd.DataFrame(geos))
    with rio.open(base / "population.tif") as src:
        a = src.read(1, masked=True)
        i, j = np.where((~a.mask) & (a.data > 0))
        x, y = rio.transform.xy(src.transform, i, j)
        pop = gp.GeoDataFrame(
            dict(people=a.data[i, j].astype(float)),
            geometry=gp.points_from_xy(x, y),
            crs=4326,
        ).to_crs(utm)
    fac = gp.read_file(base / "facilities.geojson").to_crs(utm)
    for k, data in [
        ("people", pop),
        ("schools", fac[fac.kind == "school"]),
        ("hospitals", fac[fac.kind == "hospital"]),
    ]:
        join = gp.sjoin(
            data, g[["cell", "geometry"]], how="left", predicate="intersects"
        )
        join = join.loc[~join.index.duplicated()]
        grouped = join.groupby("cell")
        g[k] = g.cell.map(
            grouped.people.sum() if k == "people" else grouped.size()
        ).fillna(0)
        if k != "people":
            g[k] = g[k].astype(int)
    print("grid", len(g), g.km2.sum(), g[["people", "schools", "hospitals"]].sum())
    g.to_parquet(path)
    geojson(g, out / "grid.geojson")
    return g


def atmosphere(g):
    # Geodesic distances are approximated in UTM 43N. The native cell centers come from the API.
    df = pd.DataFrame(g.drop(columns=["geometry", "x", "y"]))
    dateframe = pd.DataFrame({"date": pd.date_range("2025-11-18", cfg["snapshot"])})
    for kind in ["cams", "gfs"]:
        z = pd.read_parquet(root / (kind + ".parquet"))
        centers = z.groupby("cell")[["lon", "lat"]].first()
        cx, cy = to_utm(centers.lon.values, centers.lat.values)
        dist = np.hypot(df.px.values[:, None] - cx, df.py.values[:, None] - cy)
        df[kind + "_cell"] = centers.index.to_numpy()[dist.argmin(1)]
    full = df.merge(dateframe, how="cross")
    for kind in ["cams", "gfs"]:
        z = (
            pd.read_parquet(root / (kind + ".parquet"))
            .rename(columns={"cell": kind + "_cell"})
            .drop(columns=["lat", "lon"])
        )
        full = full.merge(z, on=["date", kind + "_cell"], how="left", validate="m:1")
    full = full.join(
        ambient("era5")[
            [
                "era5_boundary_layer_height",
                "era5_temperature_2m",
                "era5_relative_humidity_2m",
            ]
        ],
        on="date",
    )
    full["sin"] = np.sin(2 * np.pi * full.date.dt.day_of_year / 365.25)
    full["cos"] = np.cos(2 * np.pi * full.date.dt.day_of_year / 365.25)
    full.to_parquet(root / "design.parquet", index=False)
    print(len(full), full.isna().sum()[lambda s: s > 0])
    return full


def cams_native():
    from src.district.weather import issue

    blocks = json.loads((root / "cams_issue.json").read_bytes())
    ledger = [
        json.loads(line) for line in (rep / "sources.jsonl").read_text().splitlines()
    ]
    received = next(
        r["retrieved"] for r in ledger if r["path"].endswith("cams_issue.json")
    )
    assert pd.Timestamp(received) < pd.Timestamp(issue, tz="Asia/Karachi")
    polygons = []
    for d in blocks:
        u = d["hourly"]
        assert (
            len(u["time"]) == 24
            and all(t.startswith(issue) for t in u["time"])
            and d["utc_offset_seconds"] == 18000
        )
        x, y = round(d["longitude"], 1), round(d["latitude"], 1)
        clip = sh.box(
            round(x - 0.2, 1), round(y - 0.2, 1), round(x + 0.2, 1), round(y + 0.2, 1)
        ).intersection(degrees(district))
        if clip.area > 0:
            polygons.append(
                dict(
                    source="CAMS Global via Open-Meteo",
                    issue=issue + "T00:00:00+05:00",
                    received=received,
                    lon=x,
                    lat=y,
                    pm25=float(np.mean(u["pm2_5"])),
                    geometry=clip,
                )
            )
    layer = gp.GeoDataFrame(polygons, crs=4326)
    geojson(layer, out / ("cams-" + issue + ".geojson"))
    print("CAMS polygons", len(layer))


if __name__ == "__main__":
    g = static()
    atmosphere(g)
    cams_native()
