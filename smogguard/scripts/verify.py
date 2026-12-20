"""Verify the local snapshot without re-downloading or re-running model selection."""

import hashlib, json
from pathlib import Path


def verify():
    rows = [
        json.loads(x) for x in Path("reports/regional.jsonl").read_text().splitlines()
    ]
    files = {r["name"]: r for r in rows if "sha256" in r}
    for f, r in files.items():
        with (Path("data/raw") / f).open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == r["sha256"], f
    count = 0
    for listing in Path("data/raw/openAQ").glob("*.json"):
        for r in json.loads(listing.read_bytes()):
            path = listing.parent / r["url"].split("/")[-1]
            assert hashlib.md5(path.read_bytes()).hexdigest() == r["etag"], path
            count += 1
    print(f"{count} ground files and {len(files)} regional files verified")


if __name__ == "__main__":
    verify()
