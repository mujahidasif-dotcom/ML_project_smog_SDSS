from pathlib import Path
import geopandas as gp
import pandas as pd

base = Path("data/spatial")
district = gp.read_file(base / "district.geojson").geometry.iloc[0]
for layer, sql in [
    (
        "points",
        """other_tags LIKE '%"amenity"=>"school"%' OR other_tags LIKE '%"amenity"=>"hospital"%'""",
    ),
    (
        "multipolygons",
        "amenity IN ('school','hospital') OR landuse IN ('industrial','residential')",
    ),
    (
        "lines",
        "highway IN ('motorway','trunk','primary','secondary','tertiary','residential','unclassified','service')",
    ),
]:
    path = base / (layer + ".parquet")
    if path.exists():
        continue
    g = gp.read_file(
        "data/raw/pakistan.osm.pbf",
        layer=layer,
        where=sql,
        bbox=tuple(district.buffer(0.05).bounds),
    )
    if layer == "points":
        g["kind"] = g.other_tags.str.extract(r'"amenity"=>"(school|hospital)"')
    if layer == "multipolygons":
        g["kind"] = g.amenity.where(g.amenity.isin(["hospital", "school"]), g.landuse)
    if layer == "lines":
        g["kind"] = g.highway
    g = g[g.geometry.notna() & g.kind.notna()].copy()
    g.geometry = g.geometry.make_valid()
    g = g[g.intersects(district)].copy()
    g.geometry = g.intersection(district)
    g = g[["name", "kind", "geometry"]].to_crs(32643)
    print(layer, g.kind.value_counts(), flush=True)
    g.to_parquet(path)
