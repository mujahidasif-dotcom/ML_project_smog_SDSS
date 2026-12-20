"""Release checks on the final development study and static map API."""

import json

import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from backend.main import app
from src.hybrid import cut, eligible, metrics, out, rep, temporal, web


def test_spacetime_blocks():
    folds = [json.loads(x) for x in (rep / "folds.jsonl").read_text().splitlines()]
    assert len(folds) == 33
    for f in folds:
        held = f["tag"].split("_")[1]
        assert held not in f["train"] + f["anchors"]
        assert pd.Timestamp(f["release"]) <= pd.Timestamp(f["start"]) < cut
        anchors = pd.read_parquet(out / (f["tag"] + "_anchors.parquet"))
        joined = anchors.merge(eligible, on=["station", "date"], validate="1:1")
        assert len(anchors) == len(joined) and held not in set(joined.cell)
        assert joined.release.le(joined.date).all() and joined["count"].min() >= 10


def test_selection():
    v = pd.read_parquet(out / "validation.parquet").dropna(subset=["idw_wide"])
    assert v.date.max() < cut and v.groupby(["station", "date"]).size().eq(2).all()
    assert not v.duplicated(["station", "date", "split"]).any()
    chosen = json.loads((out / "selection.json").read_text())["selected"]
    assert chosen == "wide_0.5"
    for _, g in v.groupby("split"):
        assert len(g) == 3322
        a, b = metrics(g, "E1"), metrics(g, chosen)
        assert b["mae"] < a["mae"] and b["local"] < a["local"]
        assert b["local"] > b["zero"]


def test_release_station_replay():
    latest = eligible[eligible.date == "2026-12-21"]
    a = pd.read_csv(rep / "eligibility.csv")
    assert len(a) == 52 and a.station_pred.count() == 28 and len(latest) == 26
    forecast = joblib.load(out / "station.joblib").predict(latest[temporal])
    assert np.allclose(
        forecast, a.set_index("station").loc[latest.station, "station_pred"]
    )
    assert a.query('reason=="under 10 days"')["count"].tolist() == [4]


def test_all_hybrid_maps():
    client = TestClient(app)
    rows = pd.read_csv(rep / "maps.csv")
    assert len(rows) == 82
    for r in rows.itertuples():
        filename = r.date + ".geojson"
        response = client.get("/hybrid/" + filename)
        assert response.content == (web / filename).read_bytes()
        data = response.json()
        assert len(data["forecasts"]) == r.anchors
        assert len(data["features"]) == 90
        for item in data["features"]:
            p = item["properties"]
            assert p["lower"] <= p["pred"] == p["E3"] <= p["upper"]
            assert p["issue"].startswith(r.date)
            if p["anchors"] == 0:
                assert p["E2"] is None and p["E1"] == p["E3"]
    assert client.get("/hybrid/2026-12-22.geojson").status_code == 404
