#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.exp003_commons.validate import main


if __name__ == "__main__":
    default_out = ROOT / "results" / "expected" / "validation-summary.json"
    raise SystemExit(main(["--out", str(default_out)] + sys.argv[1:]))
