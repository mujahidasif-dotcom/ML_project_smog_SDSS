import requests, json, time, datetime as dt, hashlib, sys
from pathlib import Path
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor

root = Path("data/raw")
today = dt.date.today()


def fetch(spec):
    name, url = spec
    p = root / name
    if p.exists():
        return
    tmp = p.with_suffix(p.suffix + ".part")
    for attempt in range(4):
        time.sleep(1.2 * 2**attempt)
        try:
            pos = tmp.stat().st_size if tmp.exists() else 0
            with requests.get(
                url,
                stream=True,
                timeout=100,
                headers={"Range": f"bytes={pos}-"} if pos else {},
            ) as r:
                r.raise_for_status()
                with tmp.open("ab" if r.status_code == 206 else "wb") as f:
                    for b in r.iter_content(65536):
                        f.write(b)
                if name.endswith("json"):
                    json.loads(tmp.read_bytes())
                if name.endswith("csv") and b"latitude,longitude" not in tmp.open(
                    "rb"
                ).read(100):
                    raise ValueError("not CSV")
                digest = hashlib.file_digest(tmp.open("rb"), "sha256").hexdigest()
                row = dict(
                    name=name,
                    url=url,
                    bytes=tmp.stat().st_size,
                    sha256=digest,
                    modified=r.headers.get("Last-Modified"),
                    retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),
                )
                tmp.replace(p)
                break
        except Exception as e:
            row = dict(name=name, url=url, error=str(e))
            if getattr(getattr(e, "response", None), "status_code", 0) in [
                400,
                404,
                403,
            ]:
                break
            if isinstance(e, ValueError):
                tmp.unlink(missing_ok=True)
    with open("reports/regional.jsonl", "a") as log:
        print(json.dumps(row), file=log)
    print(name, row.get("error", "ok"), flush=True)


geo = {
    "edgar.zip": "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/EDGAR/datasets/v81_FT2022_AP_new/PM2.5/TOTALS/emi_txt/v8.1_FT2022_AP_PM2.5_2022_TOTALS.zip",
    "boundary.json": "https://www.geoboundaries.org/api/current/gbOpen/PAK/ADM2/",
    "population.tif": "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PAK/pak_ppp_2020_1km_Aggregated.tif",
    "inventory.pdf": "https://urbanunit.gov.pk/Download/publications/Files/8/2023/Emission%20Inventory%20of%20Lahore%202023.pdf",
    "pakistan.osm.pbf": "https://download.geofabrik.de/asia/pakistan-latest.osm.pbf",
    "cover.tif": "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N30E072_Map.tif",
}


def spatial():
    fetch(("boundary.json", geo["boundary.json"]))
    fetch(
        (
            "districts.geojson",
            json.loads((root / "boundary.json").read_bytes())["gjDownloadURL"],
        )
    )
    for s in geo.items():
        fetch(s)


def fires():
    for y in range(2019, today.year + 1):
        for c in ["Pakistan", "India"]:
            fetch(
                (
                    f"fires_{y}_{c}.csv",
                    f"https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/{y}/viirs-snpp_{y}_{c}.csv",
                )
            )


def weather():
    fields = "temperature_2m,relative_humidity_2m,dew_point_2m,wind_speed_10m,wind_direction_10m,precipitation,surface_pressure,boundary_layer_height,cloud_cover,shortwave_radiation"
    for kind, api, opts, cols, start in [
        ("era5", "archive-api.open-meteo.com/v1/archive", "models=era5", fields, 2019),
        (
            "gfs",
            "previous-runs-api.open-meteo.com/v1/forecast",
            "models=gfs_global",
            ",".join(v + "_previous_day2" for v in fields.split(",")),
            2024,
        ),
        (
            "cams",
            "air-quality-api.open-meteo.com/v1/air-quality",
            "domains=cams_global",
            "pm2_5,pm10,dust,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,aerosol_optical_depth",
            2022,
        ),
    ]:
        for y in range(start, today.year + 1):
            end = min(dt.date(y, 12, 31), today - dt.timedelta(days=8))
            if end.year != y:
                continue
            fetch(
                (
                    f"{kind}_{y}.json",
                    f"https://{api}?latitude=31.55&longitude=74.34&start_date={y}-01-01&end_date={end}&hourly={cols}&{opts}&timezone=Asia%2FKarachi",
                )
            )
            time.sleep(4)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        for task in [
            pool.submit(f)
            for f in [weather, spatial, fires]
            if not sys.argv[1:] or f.__name__ in sys.argv
        ]:
            task.result()
