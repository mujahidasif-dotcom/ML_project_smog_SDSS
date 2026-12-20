"""Retrieve only missing model cells. Preserve the original central-city inputs."""

import itertools, json, time
import pandas as pd, numpy as np
from src.district.acquire import fetch, root, rep
from src.features.build import ambient

issue = "2026-12-21"


def batch(kind, points, fields, begin, end, suffix):
    if kind == "cams":
        site = "air-quality-api.open-meteo.com/v1/air-quality"
        opts = dict(domains="cams_global")
    else:
        site = "previous-runs-api.open-meteo.com/v1/forecast"
        opts = dict(models="gfs_global")
        fields = [x + "_previous_day2" for x in fields]
    params = dict(
        latitude=",".join(str(x) for x, y in points),
        longitude=",".join(str(y) for x, y in points),
        timezone="Asia/Karachi",
        hourly=",".join(fields),
        start_date=begin,
        end_date=end,
        **opts,
    )
    data = json.loads(
        fetch(root / (kind + "_" + suffix + ".json"), "https://" + site, params)
    )
    if isinstance(data, dict):
        data = [data]
    assert len(data) == len(points)
    return data


def process(d, kind):
    assert d["utc_offset_seconds"] == 18000
    z = pd.DataFrame(d["hourly"])
    z.index = pd.to_datetime(z.pop("time"))
    z.columns = z.columns.str.replace("_previous_day2", "")
    z = z.apply(pd.to_numeric, errors="coerce")
    if "wind_direction_10m" in z:
        a = np.deg2rad(z.pop("wind_direction_10m"))
        z["wind_cos"] = np.cos(a)
        z["wind_sin"] = np.sin(a)
    g = z.resample("D")
    m = g.mean().where(g.count() >= 18)
    if "precipitation" in z:
        m["precipitation"] = g.precipitation.sum(min_count=18)
    if kind == "cams":
        m.index += pd.Timedelta(days=3)
    return m.add_prefix(kind + "_").assign(lat=d["latitude"], lon=d["longitude"])


def collect():
    if not (root / "cams_issue.json").exists() and pd.Timestamp.now(
        tz="Asia/Karachi"
    ) >= pd.Timestamp(issue, tz="Asia/Karachi"):
        raise RuntimeError(
            "Restore the saved pre-issue CAMS snapshot. A later retrieval cannot reproduce that vintage."
        )
    ref = list(itertools.product([31.2, 31.6], [73.9, 74.3, 74.7]))
    batch("cams", ref, ["pm2_5"], issue, issue, "issue")
    groups = {
        "cams": (
            [p for p in ref if p != (31.6, 74.3)],
            ["pm2_5", "pm10", "dust", "nitrogen_dioxide", "aerosol_optical_depth"],
            "2025-11-10",
            "2026-12-18",
        ),
        "gfs": (
            [
                (a, b)
                for a, b in itertools.product(
                    [31.25, 31.36, 31.47, 31.58, 31.69],
                    [74.05, 74.18, 74.31, 74.44, 74.57],
                )
                if (a, b) != (31.58, 74.31)
            ],
            [
                "temperature_2m",
                "relative_humidity_2m",
                "wind_speed_10m",
                "wind_direction_10m",
                "precipitation",
                "shortwave_radiation",
                "surface_pressure",
            ],
            "2025-11-13",
            issue,
        ),
    }
    for kind, (points, fields, begin, end) in groups.items():
        dst = root / (kind + ".parquet")
        if dst.exists():
            continue
        frames = []
        for i in range(0, len(points), 4):
            blocks = batch(
                kind, points[i : i + 4], fields, begin, end, "archive" + str(i)
            )
            for d in blocks:
                frames.append(process(d, kind))
            print(kind, i, flush=True)
            time.sleep(3)
        city = json.loads((root.parent / "raw" / (kind + "_2025.json")).read_bytes())
        center = (
            ambient(kind)
            .loc["2025-11-13":issue]
            .assign(lat=city["latitude"], lon=city["longitude"])
        )
        frames.append(center[frames[0].columns])
        df = pd.concat(frames).rename_axis("date").reset_index()
        df["cell"] = df.groupby(["lat", "lon"]).ngroup()
        assert not df.duplicated(["date", "cell"]).any()
        df.to_parquet(dst, index=False)
        df.groupby("cell").agg(
            {"lat": "first", "lon": "first", "date": "size", df.columns[1]: "count"}
        ).to_csv(rep / (kind + "_cells.csv"))


if __name__ == "__main__":
    collect()
