import requests, concurrent.futures as cf

urls = [
    "https://www.geoboundaries.org/api/current/gbOpen/PAK/ADM2/",
    "https://raw.githubusercontent.com/wmgeolab/geoBoundaries/main/releaseData/gbOpen/PAK/ADM2/geoBoundaries-PAK-ADM2.geojson",
    "https://archive-api.open-meteo.com/v1/archive?latitude=31.55&longitude=74.34&start_date=2023-01-01&end_date=2023-01-02&hourly=temperature_2m,boundary_layer_height&models=era5",
    "https://previous-runs-api.open-meteo.com/v1/forecast?latitude=31.55&longitude=74.34&start_date=2025-01-01&end_date=2025-01-02&hourly=temperature_2m_previous_day1&models=gfs_global",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/PAK/pak_ppp_2020.tif",
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N30E072_Map.tif",
    "https://overpass-api.de/api/interpreter?data=[out:json];node[amenity=hospital](31.3,74.1,31.7,74.6);out;",
    "https://urbanunit.gov.pk/Download/publications/Files/8/2023/Emission%20Inventory%20of%20Lahore%202023.pdf",
    "https://api.openaq.org/v3/locations?bbox=74.0,31.2,74.7,31.8",
    "https://explore.openaq.org/locations/4515157",
    "https://download.geofabrik.de/asia/pakistan-latest.osm.pbf",
    "https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/2024/viirs-snpp_2024_Pakistan.csv",
    "https://download.pytorch.org/whl/cu128/torch-2.9.1%2Bcu128-cp313-cp313-win_amd64.whl",
    "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=31.55&longitude=74.34&start_date=2023-01-01&end_date=2023-01-02&hourly=pm2_5,pm10,dust&domains=cams_global",
]


def probe(u):
    try:
        with requests.get(
            u,
            stream=True,
            timeout=30,
            headers={"Range": "bytes=0-600"}
            if u.endswith((".tif", ".whl", ".pbf"))
            else {},
        ) as r:
            print(
                urls.index(u),
                r.status_code,
                r.headers.get("Content-Range"),
                r.headers.get("Content-Length"),
                next(r.iter_content(180)),
                flush=True,
            )
    except Exception as e:
        print(e)


with cf.ThreadPoolExecutor(6) as pool:
    list(pool.map(probe, urls))
