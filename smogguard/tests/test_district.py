import json, hashlib
from pathlib import Path
import numpy as np, pandas as pd
from fastapi.testclient import TestClient
from backend.main import app
from src.district.grid import cfg, root, out, rep, static, utm, district, sh, rio, gp
from src.district.models import (
    cache,
    cols,
    features,
    names,
    development,
    matrix,
    windows,
    cut,
)
from src.district.export import maps

client = TestClient(app)
latest = cfg["snapshot"]


def test_station_lock_preserved():
    for path, digest in json.loads(
        Path("reports/checkpoints.json").read_text()
    ).items():
        p = Path(path)
        if p.parts[0] in ["artifacts", "configs", "src"]:
            assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
    assert (
        hashlib.sha256(Path("data/processed/features.parquet").read_bytes()).hexdigest()
        == json.loads(Path("configs/locked.json").read_text())["sha256"]
    )


def test_archive():
    d = pd.read_parquet(root / "daily.parquet")
    s = pd.read_csv(rep / "stations.csv")
    assert s.files.sum() == 12040
    assert len(s) == 47 and d[d.y.notna()].station.nunique() == 44
    assert d[d.y.notna()].hours.min() >= 18
    assert not d.duplicated(["date", "station"]).any()
    assert not set(s.station) & set(pd.read_csv("reports/audit.csv").station)
    assert set(s.license) == {"CC BY 4.0"}


def test_no_ground_predictors():
    z = pd.read_parquet(root / "design.parquet")
    assert not z.duplicated(["cell", "date"]).any()
    for name in names:
        assert set(features(name)) <= set(z)
        assert not any(
            k.startswith("pm_") or k in ("station", "y", "prior", "latest", "available")
            for k in features(name)
        )
    assert z[cols].notna().all().all()
    a = development(matrix())
    assert a.date.max() < cut and a.available.max() <= cut
    for t, v in windows(a):
        assert t.available.max() <= v.date.min() and v.date.max() < cut


def test_exclusions():
    z = matrix()
    a = development(z)
    for item in cache.glob("*.json"):
        if item.stem == "inputs":
            continue
        m = json.loads(item.read_text())
        assert set(m["training_sites"]) == set(a.station) - {m["excluded"]}
        assert m["model"] == min(
            m["validation"], key=lambda k: m["validation"][k]["mae"]
        )
    for run in map(json.loads, (rep / "fits.jsonl").read_text().splitlines()):
        sid = run["tag"].split("/")[0]
        if sid.isdigit():
            assert int(sid) not in run["training_sites"]
        assert pd.Timestamp(run["last_release"]) <= cut
    t = pd.read_parquet(out / "independent.parquet")
    assert t.date.min() >= cut
    assert not t.duplicated(["station", "date", "split"]).any()
    for group, g in t.groupby("split"):
        assert len(g) == len(z[z.date >= cut])
        assert (g.pred >= 0).all() and g.pred.between(g.lower, g.upper).all()


def test_geometry():
    g = static()
    assert len(g) == 90 and g.crs.to_epsg() == utm
    assert g.geometry.union_all().symmetric_difference(district).area < 1
    assert abs(g.geometry.area.sum() - district.area) < 1
    assert g.schools.sum() + g.hospitals.sum() == len(
        gp.read_file("data/spatial/facilities.geojson")
    )
    cams = gp.read_file(out / ("cams-" + latest + ".geojson"))
    assert len(cams) == 6 and cams.pm25.notna().all()
    assert pd.to_datetime(cams.received, utc=True).max() < pd.Timestamp(
        latest, tz="Asia/Karachi"
    )


def test_every_export():
    summaries = pd.read_csv(rep / "dates.csv")
    assert len(summaries) == 82
    for stamp in summaries.date:
        folder = maps / stamp
        z = json.loads((folder / "cells.geojson").read_bytes())["features"]
        assert len(z) == 90 and all(
            f["properties"]["issue"].startswith(stamp) for f in z
        )
        with rio.open(folder / "forecast.tif") as src:
            assert src.count == 7 and src.tags()["issue"] == stamp + "T00:00:00+05:00"
            assert src.crs.to_epsg() == utm
            p, l, h, w, near, gap, status = src.read(masked=True)
            assert p.mask.any() and p.count() > 0
            assert np.allclose((h - l).compressed(), w.compressed(), atol=0.001)
            assert np.all((near + gap).compressed() == 1)
            assert set(np.unique(status.compressed())) <= {0, 1, 2}


def test_map_api():
    url = "/api/district/" + latest
    assert client.get(url + "/tif").content[:2] == b"II"
    assert client.get("/api/district/2026-10-02/cams").status_code == 404
    assert client.get("/api/district/2026-09-05").status_code == 404
    assert client.get(url + "?weights=nan,0,0,1").status_code == 422
    r = client.get(url + "?weights=100,0,0,0").json()
    assert r["summary"]["sites"] == 29
    assert len(r["sites"]) == 52
    assert len(r["cams"]["features"]) == 6
    for cell in r["grid"]["features"]:
        p = cell["properties"]
        assert p["priority"] == round(min(p["pred"] / 3, 100), 2)
        assert p["near_people"] <= p["people"]
    assert client.get("/api/district/metrics").json()["summary"]
