#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = ROOT / "data" / "artifacts"
MANIFEST = ROOT / "data" / "manifest.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    files = []
    for path in sorted(ARTIFACT_DIR.rglob("*")):
        if not path.is_file():
            continue
        files.append({
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })

    payload = {
        "experiment": "EXP-003",
        "title": "Commons stability constraints",
        "scope": "analysis reproducibility from processed artifacts",
        "processedArtifacts": files,
        "rawArchive": {
            "status": "pending",
            "zenodoDoi": "TBD",
            "fallbackUrl": "TBD",
            "notes": "Raw simulation outputs are not committed to this repository.",
        },
        "provenance": {
            "sourceWorkspace": "kairos-spindle",
            "sourceDataPath": "kairos-spindle/data/exp-003",
            "originalEngine": "TypeScript kairos-core",
        },
    }

    MANIFEST.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
