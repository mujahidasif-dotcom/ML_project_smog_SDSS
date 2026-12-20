"""Build a new feature snapshot. Never overwrite the locked primary experiment."""

from pathlib import Path
from src.data.audit import audit
from src.features.build import build

if __name__ == "__main__":
    if Path("configs/locked.json").exists():
        raise SystemExit(
            "Snapshot locked. Use a new working copy for a different experiment."
        )
    audit()
    build()
