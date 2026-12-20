"""Optional grid extraction. Requires a local authorized account and project."""

import os, json, sys, time
from pathlib import Path
from dotenv import load_dotenv
import pandas as pd


def run(start, end):
    load_dotenv()
    if not os.getenv("EE_PROJECT"):
        raise SystemExit(
            "EE_PROJECT not configured. See DISTRICT.md for optional Earth Engine setup."
        )
    import ee

    ee.Initialize(project=os.environ["EE_PROJECT"])
    features = json.loads(Path("artifacts/district/grid.geojson").read_bytes())[
        "features"
    ]
    areas = ee.FeatureCollection(
        [
            ee.Feature(ee.Geometry(f["geometry"]), {"cell": f["properties"]["cell"]})
            for f in features
        ]
    )
    root = Path("data/district/earthengine")
    root.mkdir(exist_ok=True)

    def export(im, path, scale):
        data = (
            im.reduceRegions(
                collection=areas,
                scale=scale,
                crs="EPSG:4326",
                tileScale=4,
                reducer=ee.Reducer.mean().combine(
                    reducer2=ee.Reducer.count(), sharedInputs=True
                ),
            )
            .map(lambda f: f.setGeometry(None))
            .getInfo()
        )
        assert len(data["features"]) == len(features)
        path.write_text(json.dumps(data))
        time.sleep(1)

    lights = root / "viirs-2023.json"
    if not lights.exists():
        annual = (
            ee.ImageCollection("NOAA/VIIRS/DNB/ANNUAL_V22")
            .filterDate("2023-01-01", "2024-01-01")
            .select("average_masked")
        )
        if annual.size().getInfo():
            export(annual.mean(), lights, 500)

    def quality(im):
        qa = im.select("AOD_QA")
        v = im.select("Optical_Depth_055")
        good = (
            qa.bitwiseAnd(7)
            .eq(1)
            .And(qa.rightShift(8).bitwiseAnd(15).eq(0))
            .And(v.gte(-100))
            .And(v.lte(8000))
        )
        return v.updateMask(good).multiply(0.001).rename("maiac055")

    for day in pd.date_range(start, end):
        stamp = str(day.date())
        target = root / (stamp + ".json")
        if target.exists():
            continue
        lo = ee.Date(stamp, "Asia/Karachi")

        def daily(collection, band, qa=False):
            c = (
                ee.ImageCollection(collection)
                .filterDate(lo, lo.advance(1, "day"))
                .filterBounds(areas.geometry())
            )
            c = c.map(quality) if qa else c.select(band)
            return ee.Image(
                ee.Algorithms.If(
                    c.size(), c.mean(), ee.Image.constant(0).rename(band).selfMask()
                )
            )

        im = daily("MODIS/061/MCD19A2_GRANULES", "maiac055", True)
        for product, band in [
            ("NO2", "tropospheric_NO2_column_number_density"),
            ("SO2", "SO2_column_number_density"),
            ("CO", "CO_column_number_density"),
            ("AER_AI", "absorbing_aerosol_index"),
        ]:
            im = im.addBands(daily("COPERNICUS/S5P/OFFL/L3_" + product, band))
        export(im, target, 1000)


if __name__ == "__main__":
    run(*sys.argv[1:3])
