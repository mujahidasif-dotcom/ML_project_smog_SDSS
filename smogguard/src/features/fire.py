import pandas as pd, numpy as np, geopandas as gp
from pathlib import Path
from pyproj import Transformer
from src.features.build import root

proj = Transformer.from_crs(4326, 32643, always_xy=True)


def regional(f):
    out = Path("data/interim") / (f.stem + ".parquet")
    if out.exists():
        return pd.read_parquet(out)
    chunks = []
    for d in pd.read_csv(f, chunksize=80000, low_memory=False):
        d = d.rename(columns=str.lower)
        d = d[d.latitude.between(29, 34) & d.longitude.between(71, 78)].copy()
        chunks.append(d)
    d = pd.concat(chunks)
    d["time"] = pd.to_datetime(
        d.acq_date + " " + d.acq_time.astype(int).astype(str).str.zfill(4),
        format="%Y-%m-%d %H%M",
    ) + pd.Timedelta(hours=5)
    d["x"], d["y_m"] = proj.transform(d.longitude, d.latitude)
    d["source"] = f.stem
    d["confidence"] = d.confidence.astype(str)
    d["version"] = d.version.astype(str)
    d["instrument"] = "VIIRS"
    d = d[
        [
            "time",
            "longitude",
            "latitude",
            "x",
            "y_m",
            "frp",
            "confidence",
            "satellite",
            "instrument",
            "version",
            "source",
        ]
    ]
    d.to_parquet(out, index=False)
    return d


def fires():
    files = sorted(root.glob("fires_*.csv"))
    years = [
        y
        for y in range(2019, 2030)
        if sum(f.stem.startswith(f"fires_{y}_") for f in files) == 2
    ]
    raw = pd.concat(
        [regional(f) for f in files if int(f.stem.split("_")[1]) in years],
        ignore_index=True,
    )
    raw.to_parquet("data/processed/fires.parquet")
    nrt = sorted(root.glob("nrt_*.csv"))
    if nrt:
        regional(nrt[-1]).to_parquet("data/processed/nrt.parquet")
    features = pd.read_parquet("data/processed/features.parquet")
    rows = []
    for s in pd.read_csv("reports/audit.csv").itertuples():
        x, y = proj.transform(s.lon, s.lat)
        dx = raw.x - x
        dy = raw.y_m - y
        dist = np.hypot(dx, dy) / 1000
        df = raw.assign(km=dist, angle=np.arctan2(dx, dy))[dist <= 200].sort_values(
            "time"
        )
        for z in features[
            (features.station == s.station) & features.eligible
        ].itertuples():
            end = z.date - pd.Timedelta(hours=6)
            if (
                end.year not in years
                or (end - pd.Timedelta(hours=72)).year not in years
            ):
                continue
            row = dict(station=s.station, date=z.date)
            for h in (24, 48, 72):
                lo, hi = df.time.searchsorted([end - pd.Timedelta(hours=h), end])
                b = df.iloc[lo:hi]
                for r in (50, 100, 200):
                    row[f"fire_{h}h_{r}km"] = int((b.km <= r).sum())
                row[f"frp_{h}h"] = b.frp.sum()
                row[f"nearest_{h}h"] = b.km.min()
                dot = (
                    np.sin(b.angle) * z.gfs_wind_sin + np.cos(b.angle) * z.gfs_wind_cos
                )
                row[f"upwind_{h}h"] = (
                    (b.frp * dot.clip(lower=0) * np.exp(-b.km / 100)).sum()
                    if np.isfinite(z.gfs_wind_cos)
                    else np.nan
                )
            rows.append(row)
    print(years, len(raw), len(rows))
    pd.DataFrame(rows).to_parquet("data/processed/fire_features.parquet", index=False)


if __name__ == "__main__":
    fires()
