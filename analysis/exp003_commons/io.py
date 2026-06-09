from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def artifact_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "data" / "artifacts"


def load_json(relative_path: str, root: Path | None = None) -> Any:
    path = artifact_dir(root) / relative_path
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_csv(relative_path: str, root: Path | None = None) -> list[dict[str, str]]:
    path = artifact_dir(root) / relative_path
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
