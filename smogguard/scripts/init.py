from pathlib import Path

for path in (
    "data/raw",
    "data/interim",
    "data/spatial",
    "data/processed",
    "artifacts/models",
    "artifacts/explanations",
    "artifacts/predictions",
    "artifacts/figures",
    "artifacts/metrics",
    "reports",
):
    Path(path).mkdir(exist_ok=True, parents=True)
