import concurrent.futures as cf, xml.etree.ElementTree as ET, hashlib, time, json, gzip, threading, sys
from pathlib import Path
from datetime import datetime, timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from tqdm import tqdm

base = "https://openaq-data-archive.s3.amazonaws.com/"
root = Path("data/raw/openAQ")
root.mkdir(exist_ok=True, parents=True)
local = threading.local()


def get(url, **params):
    if not hasattr(local, "session"):
        local.session = requests.Session()
        local.session.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=5,
                    backoff_factor=0.7,
                    status_forcelist=[429, 500, 502, 503, 504],
                )
            ),
        )
    time.sleep(0.12)
    r = local.session.get(url, params=params, timeout=45)
    r.raise_for_status()
    return r.content


def listing(station):
    params = {"list-type": 2, "prefix": f"records/csv.gz/locationid={station}/"}
    while True:
        doc = ET.fromstring(get(base, **params))
        for item in doc.findall("{*}Contents"):
            key = item.findtext("{*}Key")
            if key.endswith(".csv.gz"):
                yield dict(
                    url=base + key,
                    etag=item.findtext("{*}ETag").strip('"'),
                    size=int(item.findtext("{*}Size")),
                    modified=item.findtext("{*}LastModified"),
                )
        token = doc.findtext("{*}NextContinuationToken")
        if not token:
            break
        params["continuation-token"] = token


def download(row):
    path = root / row["url"].split("/")[-1]
    try:
        if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == row["etag"]:
            return
        b = get(row["url"])
        if len(b) != row["size"] or hashlib.md5(b).hexdigest() != row["etag"]:
            raise IOError("checksum mismatch")
        gzip.decompress(b)
        path.write_bytes(b)
        return dict(**row, retrieved=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        return dict(**row, error=str(e))


ids = sys.argv[1:] or ["8664", "1894641", "4515157", "6125629", "6135351"]
jobs = []
for station in ids:
    rows = list(listing(station))
    print(station, len(rows), flush=True)
    (root / f"{station}.json").write_text(json.dumps(rows, indent=1))
    jobs.extend(rows)
with (
    cf.ThreadPoolExecutor(10) as pool,
    open("reports/openAQ.jsonl", "a", buffering=1) as log,
):
    for result in tqdm(pool.map(download, jobs), total=len(jobs), mininterval=10):
        if result:
            print(json.dumps(result), file=log)
