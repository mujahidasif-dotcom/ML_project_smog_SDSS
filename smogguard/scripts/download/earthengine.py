"""Optional EE daily research extracts. No automatic model inclusion without release-time metadata."""

import os, json, time, sys
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
if not os.getenv("EE_PROJECT"):
    raise SystemExit("Set EE_PROJECT and use earthengine authenticate")
import ee

ee.Initialize(project=os.environ["EE_PROJECT"])
start, end = sys.argv[1:3]
root = Path("data/raw/earthengine")
root.mkdir(exist_ok=True)
features = []
for s in pd.read_csv("reports/audit.csv").itertuples():
    for km in [5, 25, 100]:
        features.append(
            ee.Feature(
                ee.Geometry.Point([s.lon, s.lat]).buffer(km * 1000),
                {"station": s.station, "radius_km": km},
            )
        )
zones = ee.FeatureCollection(features)


def maiac(i):
    qa = i.select("AOD_QA")
    mask = qa.bitwiseAnd(7).eq(1).And(qa.rightShift(8).bitwiseAnd(15).eq(0))
    a = i.select("Optical_Depth_055")
    return (
        a.updateMask(mask.And(a.gte(-100)).And(a.lte(8000)))
        .multiply(0.001)
        .rename("maiac055")
    )


for date in pd.date_range(start, end):
    p = root / (date.strftime("%Y-%m-%d") + ".json")
    if p.exists():
        continue
    a = ee.Date(date.strftime("%Y-%m-%d"), "Asia/Karachi")
    b = a.advance(1, "day")

    def daily(collection, band, fn=None):
        c = (
            ee.ImageCollection(collection)
            .filterBounds(zones.geometry())
            .filterDate(a, b)
        )
        c = c.map(fn) if fn else c.select(band)
        return ee.Image(
            ee.Algorithms.If(
                c.size(), c.mean(), ee.Image.constant(0).rename(band).selfMask()
            )
        )

    image = daily("MODIS/061/MCD19A2_GRANULES", "maiac055", maiac)
    for code, band in [
        ("NO2", "tropospheric_NO2_column_number_density"),
        ("CO", "CO_column_number_density"),
        ("SO2", "SO2_column_number_density"),
        ("AER_AI", "absorbing_aerosol_index"),
    ]:
        image = image.addBands(daily("COPERNICUS/S5P/OFFL/L3_" + code, band))
    values = (
        image.reduceRegions(
            collection=zones,
            reducer=ee.Reducer.mean().combine(ee.Reducer.count(), sharedInputs=True),
            scale=1000,
            crs="EPSG:4326",
            tileScale=4,
        )
        .map(lambda f: f.setGeometry(None))
        .getInfo()
    )
    p.write_text(json.dumps(values))
    time.sleep(1)
