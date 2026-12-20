"""Regional CAMS context, deliberately kept outside locked training."""

import json, time
from pathlib import Path
import pandas as pd
from scripts.download.regional import root, fetch

sites = {
    "Amritsar": (31.63, 74.87),
    "Ludhiana": (30.90, 75.86),
    "Gujranwala": (32.16, 74.19),
    "Kasur": (31.12, 74.45),
}
out = []
for year in sorted(root.glob("cams_20??.json")):
    y = year.stem[-4:]
    hourly = json.loads(year.read_bytes())["hourly"]
    start, end = hourly["time"][0][:10], hourly["time"][-1][:10]
    fields = ",".join(k for k in hourly if k != "time")
    lat, lon = [",".join(str(a) for a in axis) for axis in zip(*sites.values())]
    url = f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={lat}&longitude={lon}&start_date={start}&end_date={end}&hourly={fields}&domains=cams_global&timezone=Asia%2FKarachi"
    f = root / f"regional_{y}.json"
    fetch((f.name, url))
    if not f.exists():
        continue
    replies = json.loads(f.read_bytes())
    assert len(replies) == len(sites)
    for site, block in zip(sites, replies):
        frame = pd.DataFrame(block["hourly"])
        frame["date"] = pd.to_datetime(frame.pop("time"))
        frame = (
            frame.set_index("date").resample("D").mean().dropna(how="all").reset_index()
        )
        frame["place"] = site
        frame["grid_lat"] = block["latitude"]
        frame["grid_lon"] = block["longitude"]
        out.append(frame)
    time.sleep(4)
if out:
    data = pd.concat(out, ignore_index=True)
    data.to_parquet("data/processed/regional_cams.parquet", index=False)
    data.groupby("place").agg(
        first=("date", "min"),
        last=("date", "max"),
        days=("date", "size"),
        lat=("grid_lat", "first"),
        lon=("grid_lon", "first"),
    ).to_csv("reports/regional_cams.csv")
