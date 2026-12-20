from scripts.download.regional import fetch, root, today, dt
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlencode

for kind in ["gfs", "era5", "cams"]:
    logs = [
        json.loads(line)
        for line in Path("reports/regional.jsonl").read_text().splitlines()
    ]
    url = next(
        r["url"]
        for r in reversed(logs)
        if r["name"].startswith(kind) and "error" not in r
    )
    end = today + dt.timedelta(days={"gfs": 1, "era5": -6, "cams": -1}[kind])
    parsed = urlsplit(url)
    p = parse_qs(parsed.query)
    p.update(start_date=str(today - dt.timedelta(days=14)), end_date=str(end))
    fetch(
        (
            f"{kind}_refresh_{today}.json",
            parsed._replace(query=urlencode(p, doseq=True)).geturl(),
        )
    )
fetch(
    (
        f"nrt_{today}.csv",
        "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_7d.csv",
    )
)
