"""Screen public S3 prefixes around Hawanama Explorer records, retaining in-district PM rows."""

import csv, gzip, hashlib, threading, time, json, requests
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from shapely.geometry import shape, Point
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

root = Path("data/district")
rep = Path("reports/district")
for p in (root, rep):
    p.mkdir(exist_ok=True, parents=True)
base = "https://openaq-data-archive.s3.amazonaws.com/"
local = threading.local()
lock = threading.Lock()


def fetch(path, url, params=None, md5=None):
    if path.exists():
        b = path.read_bytes()
        if not md5 or hashlib.md5(b).hexdigest() == md5:
            return b
    if not hasattr(local, "http"):
        local.http = requests.Session()
        local.http.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=4,
                    backoff_factor=1,
                    status_forcelist=[429, 500, 502, 503, 504],
                )
            ),
        )
    time.sleep(0.22)
    res = local.http.get(url, params=params, timeout=60)
    res.raise_for_status()
    b = res.content
    if md5 and hashlib.md5(b).hexdigest() != md5:
        raise IOError(path)
    if path.suffix == ".json":
        json.loads(b)
    if path.suffix == ".gz":
        gzip.decompress(b)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(path.suffix + ".partial")
    tmp.write_bytes(b)
    tmp.replace(path)
    with lock, (rep / "sources.jsonl").open("a") as log:
        print(
            json.dumps(
                dict(
                    path=str(path),
                    url=res.url,
                    sha256=hashlib.sha256(b).hexdigest(),
                    bytes=len(b),
                    modified=res.headers.get("Last-Modified"),
                    retrieved=datetime.now(timezone.utc).isoformat(),
                )
            ),
            file=log,
        )
    return b


def archive():
    poly = shape(
        json.loads(Path("data/spatial/district.geojson").read_bytes())["features"][0][
            "geometry"
        ]
    )
    ids = []
    for prefix in ["613529", "61353", "61354", "63467"]:
        doc = ET.fromstring(
            fetch(
                root / "catalog" / f"prefix{prefix}.xml",
                base,
                {
                    "list-type": 2,
                    "prefix": "records/csv.gz/locationid=" + prefix,
                    "delimiter": "/",
                },
            )
        )
        ids.extend(
            int(k.text.strip("/").split("=")[-1])
            for k in doc.findall("{*}CommonPrefixes/{*}Prefix")
            if len(k.text.strip("/").split("=")[-1]) == 7
        )

    def item(node):
        return (
            node.findtext("{*}Key"),
            node.findtext("{*}ETag").strip('"'),
            node.findtext("{*}LastModified"),
        )

    def download(job):
        key, etag, _ = job
        return fetch(root / "archive" / key.split("/")[-1], base + key, md5=etag)

    def screen(sid):
        params = {"list-type": 2, "prefix": f"records/csv.gz/locationid={sid}/"}
        jobs = []
        for n in range(100):
            doc = ET.fromstring(
                fetch(root / "catalog" / f"{sid}-{n}.xml", base, params)
            )
            jobs.extend(
                item(k)
                for k in doc.findall("{*}Contents")
                if k.findtext("{*}Key").endswith(".csv.gz")
            )
            if doc.findtext("{*}IsTruncated") == "false":
                break
            params["continuation-token"] = doc.findtext("{*}NextContinuationToken")
        if not jobs:
            return
        for j in [jobs[-1], jobs[0]]:
            for r in csv.DictReader(gzip.decompress(download(j)).decode().splitlines()):
                if r["parameter"] == "pm25" and r["lon"] and r["lat"]:
                    if poly.covers(Point(float(r["lon"]), float(r["lat"]))):
                        print(
                            sid,
                            r["location"].encode("ascii", "replace"),
                            len(jobs),
                            flush=True,
                        )
                        return sid, jobs
                    return

    with ThreadPoolExecutor(16) as pool:
        accepted = dict(
            r for r in pool.map(screen, [i for i in ids if i != 6135351]) if r
        )
        (root / "selected.json").write_text(json.dumps(accepted))
        print("screened", len(ids) - 1, "selected", len(accepted), flush=True)
        for i, _ in enumerate(
            pool.map(download, [j for jobs in accepted.values() for j in jobs])
        ):
            if i % 500 == 0:
                print(i, flush=True)


if __name__ == "__main__":
    archive()
