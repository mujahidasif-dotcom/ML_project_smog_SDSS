"""Read-only district snapshot and configurable screening scenarios."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pathlib import Path
import json, math, re
from functools import lru_cache
from datetime import date
import pandas as pd
from src.sdss.priority import DEFAULT

router = APIRouter(prefix="/api/district")
base = Path("artifacts/district")
reports = Path("reports/district")


def folder(day):
    if (
        not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)
        or not (base / "maps" / day / "summary.json").is_file()
    ):
        raise HTTPException(404, "No district estimate for this date")
    return base / "maps" / day


@lru_cache(maxsize=40)
def read(path):
    return json.loads(path.read_bytes())


def scenario(p, w):
    if p["status"] == 0:
        return None
    parts = [
        p["pred"] / 300,
        p["people"] / 500000,
        (p["schools"] + p["hospitals"]) / 75,
        max(p["gap"], p["uncertainty"] / 320),
    ]
    return round(100 * sum(min(1, max(0, x)) * k for k, x in zip(w, parts)) / sum(w), 2)


@router.get("/metrics")
def info():
    def records(name):
        f = reports / (name + ".csv")
        if not f.exists():
            return []
        return json.loads(pd.read_csv(f).to_json(orient="records"))

    return dict(
        network=records("stations"),
        summary=records("independent"),
        spatial=records("anomalies"),
        scale=records("scale"),
        dates=records("dates"),
        sites=records("site_errors"),
    )


@router.get("/{day}/{layer}")
def download(day: str, layer: str):
    target = folder(day)
    choices = {
        "tif": target / "forecast.tif",
        "cells": target / "cells.geojson",
        "coverage": target / "coverage.geojson",
        "cams": base / ("cams-" + day + ".geojson"),
    }
    if layer not in choices or not choices[layer].exists():
        raise HTTPException(404, "Layer unavailable for this issue time")
    return FileResponse(
        choices[layer],
        media_type="image/tiff" if layer == "tif" else "application/geo+json",
        filename="Lahore-" + day + "-" + choices[layer].name,
    )


@router.get("/{day}")
def district(day: str, weights: str = "40,30,20,10"):
    target = folder(day)
    try:
        w = list(map(float, weights.split(",")))
    except ValueError:
        raise HTTPException(422, "Invalid weights")
    if (
        len(w) != 4
        or any(not math.isfinite(v) or v < 0 or v > 100 for v in w)
        or not sum(w)
    ):
        raise HTTPException(422, "Invalid weights")
    meta = read(target / "summary.json")
    geo = read(target / "cells.geojson")
    cells = []
    for f in geo["features"]:
        p = f["properties"]
        cells.append(
            dict(
                f,
                properties=dict(
                    p, priority=scenario(p, w), baseline=scenario(p, DEFAULT)
                ),
            )
        )
    return dict(
        summary=meta,
        grid=dict(type="FeatureCollection", features=cells),
        sites=read(target / "stations.json"),
        areas=read(target / "coverage.geojson"),
        cams=read(base / ("cams-" + day + ".geojson")) if meta["cams"] else None,
    )
