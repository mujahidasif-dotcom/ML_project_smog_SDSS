import json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from backend.main import app, fc, terms, zones
from src.features.build import history
from src.data.audit import aggregate
from src.sdss.priority import score
from src.models.search import data, edges, test as held_start
import pytest

client = TestClient(app)


def test_full_snapshot():
    df = pd.read_csv("reports/audit.csv")
    assert df.files.sum() == len(list(Path("data/raw/openAQ").glob("*.gz")))
    assert df.pm.sum() == df.valid.sum() + df.invalid.sum() + df.duplicates.sum()
    assert df.station.nunique() == 5 and df.valid.sum() > 0


def test_threshold_and_irregular_hours():
    raw = pd.read_parquet("data/interim/hourly.parquet").reset_index()
    d = pd.read_parquet("data/interim/daily.parquet")
    assert d.loc[d.hours < 18, "y"].isna().all()
    assert d.loc[d.hours >= 18, "y"].notna().all()
    assert raw.samples.max() > 1
    assert not raw.duplicated(["hour", "station"]).any()
    assert (raw.pm >= 0).all()


def test_no_early_publication():
    df = pd.read_parquet("data/processed/features.parquet")
    assert not df[["pm_d1", "pm_d2", "pm_d3"]].notna().any().any()
    for _, g in df.groupby("station"):
        g = g.sort_values("date")
        for k in range(5, 19):
            value = g.y.shift(k).where(g.available.shift(k) <= g.date)
            np.testing.assert_allclose(g[f"pm_d{k}"], value, equal_nan=True)


def test_exclusion():
    tr = data()
    assert tr.available.max() <= held_start
    assert 6135351 not in set(tr.station)
    for a, b in zip(edges, edges[1:]):
        t = tr[(tr.date < a) & (tr.available <= a)]
        assert t.date.max() + pd.Timedelta(days=1) <= a
        assert t.available.max() <= a
    assert fc.date.min() >= held_start
    assert len(fc[fc.eligible & (fc.station != 6135351)]) == 635


def test_lock():
    lock = json.loads(Path("configs/locked.json").read_text())
    assert (
        hashlib.sha256(Path("data/processed/features.parquet").read_bytes()).hexdigest()
        == lock["sha256"]
    )
    assert np.allclose(
        terms.sum(axis=1) + float(Path("artifacts/explanations/base.json").read_text()),
        fc.pred,
    )
    assert fc.score.between(0, 1).all()
    assert (fc.alert == (fc.score > lock["cutoff"])).all()
    assert (fc.lower <= fc.pred).all() and (fc.upper >= fc.pred).all()


def test_metrics():
    for name, file in [("test", "test"), ("external", "gcu")]:
        z = pd.read_parquet(f"artifacts/predictions/{file}.parquet").dropna(
            subset=["y"]
        )
        m = json.loads(Path(f"artifacts/metrics/{name}.json").read_text())
        assert len(z) == m["n"]
        assert abs((z.y - z.pred).abs().mean() - m["mae"]) < 1e-6
        assert ((z.y > 150) & ~z.alert).sum() == m["confusion"][1][0]


def test_distinct_areas():
    import shapely as sh

    for s in zones.values():
        a = [sh.geometry.shape(r["geometry"]) for r in s["zones"]]
        assert sum(g.area for g in a) == pytest.approx(sh.union_all(a).area, abs=1e-9)
        assert 0 < s["gap_pct"] < 100


def test_api():
    o = client.get("/api/overview").json()
    assert len(o["stations"]) == 5
    url = "/api/forecast/" + o["dates"][-1]
    z = client.get(url).json()
    for s in z["sites"]:
        assert 0 <= s["priority"] <= 100
        assert score(s, [1, 0, 0, 0])["priority"] == pytest.approx(
            min(s["pred"] / 3, 100)
        )
    assert client.get(url + "?weights=0,0,0,0").status_code == 422
    assert client.get(url + "?weights=nan,1,2,3").status_code == 422
    assert client.get("/api/forecast/1900-01-01").status_code == 404
    for layer in ["roads", "land", "facilities", "district"]:
        assert client.get("/api/layers/" + layer).json()["features"]
    assert client.get("/api/history/8664").status_code == 200


def test_gpu():
    g = json.loads(Path("reports/gpu.json").read_text())
    assert g["matmul"] == 1024 and g["available_cuda"]
    assert g["xgboost"]["device"] == g["catboost"]["device"] == "GPU"


def test_replay_without_seeing_targets():
    from scripts.forecast import issue

    for day in ["2025-12-12", "2026-09-05", "2026-12-21"]:
        direct = issue(day)
        saved = fc[fc.date == pd.Timestamp(day)].sort_values("station")
        for k in ["station", "pred", "score", "lower", "upper"]:
            np.testing.assert_allclose(saved[k], direct[k], rtol=1e-5)
