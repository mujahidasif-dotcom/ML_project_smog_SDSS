import os, sys, json, zipfile
from pathlib import Path
import numpy as np, pandas as pd, geopandas as gp, shapely as sh

os.environ.pop("PROJ_LIB", None)
os.environ.pop("PROJ_DATA", None)
import rasterio as rio
from rasterio.mask import mask
from rasterio.windows import from_bounds
from rasterio.features import geometry_mask
from pyproj import Transformer

base = Path("data/spatial")
utm = 32643
district = gp.read_file(base / "district.geojson").to_crs(utm).geometry.iloc[0]
back = Transformer.from_crs(utm, 4326, always_xy=True).transform


def degrees(geom):
    return sh.transform(geom, back, interleaved=False)


def save(g, name):
    g = g.to_crs(4326)
    g.geometry = g.geometry.set_precision(0.00001)
    (base / (name + ".geojson")).write_text(
        g.to_json(drop_id=True, ensure_ascii=False), encoding="utf8"
    )


def edgar():
    path = base / "edgar.csv"
    if not path.exists():
        z = zipfile.ZipFile("data/raw/edgar.zip")
        with z.open(next(n for n in z.namelist() if "TOTALS.txt" in n)) as f:
            data = pd.concat(
                [
                    chunk[chunk.lat.between(29, 34) & chunk.lon.between(71, 78)]
                    for chunk in pd.read_csv(f, sep=";", skiprows=2, chunksize=150000)
                ]
            )
            data.to_csv(path, index=False)
    return pd.read_csv(path)


def population():
    with rio.open("data/raw/population.tif") as src:
        arr, t = mask(src, [degrees(district)], crop=True, filled=False)
        grid = arr[0]
        i, j = np.where((~grid.mask) & (grid.data > 0))
        x, y = rio.transform.xy(t, i, j)
        pop = gp.GeoDataFrame(
            {"people": grid.data[i, j].astype(float)},
            geometry=gp.points_from_xy(x, y),
            crs=4326,
        ).to_crs(utm)
        with rio.open(
            base / "population.tif",
            "w",
            **dict(
                src.profile,
                width=grid.shape[1],
                height=grid.shape[0],
                transform=t,
                compress="deflate",
            ),
        ) as dst:
            dst.write(arr.filled(src.nodata))
        return pop


def cover(geom):
    poly = degrees(geom)
    with rio.open("data/raw/cover.tif") as src:
        a = mask(src, [poly], crop=True, filled=False)[0][0].compressed()
        return {
            k: float(np.isin(a, v).mean())
            for k, v in dict(
                built=[50], crop=[40], vegetation=[10, 20, 30, 90, 95, 100]
            ).items()
        }


def zones():
    audit = pd.read_csv("reports/audit.csv")
    stations = (
        gp.GeoDataFrame(
            audit, geometry=gp.points_from_xy(audit.lon, audit.lat), crs=4326
        )
        .to_crs(utm)
        .set_index("station")
    )
    roads = gp.read_parquet(base / "lines.parquet")
    major = roads[roads.kind.isin(["motorway", "primary", "secondary", "trunk"])].copy()
    major.geometry = major.simplify(20)
    save(major[["kind", "geometry"]], "roads")
    polys = gp.read_parquet(base / "multipolygons.parquet")
    land = polys[polys.kind.isin(["industrial", "residential"])].copy()
    land.geometry = land.simplify(20)
    save(land, "land")
    industry = polys[polys.kind == "industrial"].geometry.union_all()
    facilities = polys[polys.kind.isin(["hospital", "school"])].copy()
    nodes = gp.read_parquet(base / "points.parquet")
    nodes = nodes[~nodes.within(facilities.geometry.union_all())]
    facilities.geometry = facilities.representative_point()
    facilities = pd.concat([facilities, nodes], ignore_index=True)
    save(facilities, "facilities")
    pop = population()
    em = edgar()
    static = []
    for sid, s in stations.iterrows():
        p = s.geometry
        circle = p.buffer(3000).intersection(district)
        local = roads[roads.intersects(circle)].intersection(circle)
        cell = em.loc[((em.lon - s.lon) ** 2 + (em.lat - s.lat) ** 2).idxmin()]
        static.append(
            dict(
                station=sid,
                road_m=roads.distance(p).min(),
                arterial_m=major.distance(p).min(),
                industrial_m=industry.distance(p),
                roads_km_km2=local.length.sum() * 1e3 / circle.area,
                industrial=industry.intersection(circle).area / circle.area,
                edgar_tonnes=cell.emission,
                **cover(circle),
            )
        )
    pd.DataFrame(static).to_csv("reports/geography.csv", index=False)
    df = pd.read_parquet("artifacts/predictions/network.parquet")
    combinations = {tuple(sorted(z.station)) for _, z in df.groupby("date")}
    store = {}
    for ids in sorted(combinations):
        s = stations.loc[list(ids)]
        union = s.geometry.union_all()
        cells = (
            sh.voronoi_polygons(
                sh.MultiPoint(s.geometry.tolist()), extend_to=district, ordered=True
            ).geoms
            if len(ids) > 1
            else [district]
        )
        zones = []
        features = []
        for sid, point, cell in zip(ids, s.geometry, cells):
            poly = cell.intersection(point.buffer(3000)).intersection(district)
            features.append(poly)
            fs = facilities[facilities.within(poly)]
            zones.append(
                dict(
                    station=int(sid),
                    population=round(pop.loc[pop.within(poly), "people"].sum()),
                    schools=int((fs.kind == "school").sum()),
                    hospitals=int((fs.kind == "hospital").sum()),
                    facilities=fs[["name", "kind"]]
                    .fillna("Unnamed")
                    .to_dict("records"),
                    geometry=sh.geometry.mapping(degrees(poly)),
                )
            )
        gap = district.difference(sh.union_all(features))
        pop["distance"] = pop.distance(union) / 1000
        uncovered = pop[pop["distance"] > 3].copy()
        uncovered["rank"] = uncovered.people * uncovered["distance"].clip(upper=15)
        suggestions = [
            dict(
                population=round(r.people),
                km=round(r["distance"], 1),
                lon=degrees(r.geometry).x,
                lat=degrees(r.geometry).y,
            )
            for _, r in uncovered.nlargest(5, "rank").iterrows()
        ]
        store[",".join(map(str, ids))] = dict(
            zones=zones,
            gap_pct=100 * gap.area / district.area,
            gap_population=round(uncovered.people.sum()),
            suggestions=suggestions,
        )
    (base / "zones.json").write_text(json.dumps(store))
    print(len(facilities), len(roads), pop.people.sum(), len(store))


if __name__ == "__main__":
    zones()
