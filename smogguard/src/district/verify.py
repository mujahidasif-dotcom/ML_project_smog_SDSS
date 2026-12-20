"""Verify immutable source and station hashes, then record district checkpoints separately."""

from pathlib import Path
import hashlib, json


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify():
    rep = Path("reports/district")
    rows = [
        json.loads(line) for line in (rep / "sources.jsonl").read_text().splitlines()
    ]
    for row in rows:
        path = Path(row["path"].replace("\\", "/"))
        assert sha(path) == row["sha256"], path
    original = json.loads(Path("reports/checkpoints.json").read_text())
    unchanged = 0
    for filename, digest in original.items():
        path = Path(filename.replace("\\", "/"))
        if path.parts[0] in ("artifacts", "configs", "src"):
            assert sha(path) == digest, path
            unchanged += 1
    paths = [
        p
        for folder in ["artifacts/district", "src/district", "reports/district"]
        for p in Path(folder).rglob("*")
        if p.is_file()
        and p.suffix not in [".pyc", ".pid", ".log"]
        and p.name not in ("checkpoints.json", "dashboard.png", "mobile.png")
    ]
    paths += [
        Path(f)
        for f in [
            "backend/main.py",
            "backend/district.py",
            "configs/district.json",
            "frontend/src.tsx",
            "frontend/District.tsx",
            "frontend/Map.tsx",
            "frontend/style.css",
            "frontend/browser.spec.cjs",
            "tests/test_district.py",
        ]
    ]
    paths.extend(
        Path("data/district") / name
        for name in [
            "grid.parquet",
            "daily.parquet",
            "design.parquet",
            "gfs.parquet",
            "cams.parquet",
            "selected.json",
        ]
    )
    index = rep / "checkpoints.json"
    if index.exists():
        for name, digest in json.loads(index.read_text()).items():
            assert sha(Path(name)) == digest, name
    else:
        index.write_text(
            json.dumps({p.as_posix(): sha(p) for p in sorted(paths)}, indent=2)
        )
    print(
        "Verified",
        len(rows),
        "new source hashes and",
        unchanged,
        "frozen artifact, configuration and src hashes",
    )


if __name__ == "__main__":
    verify()
