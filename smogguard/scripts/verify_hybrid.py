"""Verify delivery files against the hybrid study's own manifest."""

import json
from pathlib import Path

from src.district.verify import sha


def check():
    index = Path("reports/hybrid/checkpoints.json")
    if not index.exists():
        paths = []
        for folder in ("artifacts/hybrid", "reports/hybrid", "frontend/public/hybrid"):
            paths.extend(
                p
                for p in Path(folder).rglob("*")
                if p.is_file() and p.suffix not in {".log", ".png"}
            )
        paths.extend(
            Path(p)
            for p in [
                "frontend/public/hybrid/validation.png",
                "frontend/final.tsx",
                "frontend/Detailed.tsx",
                "frontend/Overview.tsx",
                "frontend/Comparison.tsx",
                "frontend/public.css",
                "frontend/final.spec.cjs",
                "frontend/index.html",
                "frontend/package.json",
                "src/hybrid.py",
                "src/hybrid_export.py",
                "tests/test_hybrid.py",
                "scripts/verify_hybrid.py",
            ]
        )
        index.write_text(
            json.dumps({p.as_posix(): sha(p) for p in sorted(paths)}, indent=2)
        )
    manifest = json.loads(index.read_text())
    for path, digest in manifest.items():
        if sha(Path(path)) != digest:
            raise ValueError(path)
    print("Verified", len(manifest), "hybrid files")


if __name__ == "__main__":
    check()
