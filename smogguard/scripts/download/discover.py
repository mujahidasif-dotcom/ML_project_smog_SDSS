"""Optional authenticated OpenAQ v3 station discovery. Never add ids to the locked cohort automatically."""

import os, json, time
from pathlib import Path
import requests
from dotenv import load_dotenv
import geopandas as gp
from shapely.geometry import Point

load_dotenv()
if not os.getenv("OPENAQ_API_KEY"):
    raise SystemExit("Set OPENAQ_API_KEY in .env for v3 location searches")
polygon = gp.read_file("data/spatial/district.geojson").geometry.iloc[0]
found = []
for page in range(1, 101):
    r = requests.get(
        "https://api.openaq.org/v3/locations",
        params=dict(
            bbox=",".join(map(str, polygon.bounds)),
            parameters_id=2,
            page=page,
            limit=100,
        ),
        headers={"X-API-Key": os.environ["OPENAQ_API_KEY"]},
        timeout=45,
    )
    r.raise_for_status()
    rows = r.json()["results"]
    for site in rows:
        c = site["coordinates"]
        if polygon.covers(Point(c["longitude"], c["latitude"])):
            found.append(site)
    if len(rows) < 100:
        break
    time.sleep(2)
Path("data/raw/discovery.json").write_text(json.dumps(found, indent=2))
print([(s["id"], s["name"]) for s in found])
