#!/usr/bin/env python3
"""Scripts/ entrypoint for sovereign-liquidity-production-deploy-v1 (runbook-mcp path)."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_TARGET = _REPO / "scripts" / "execute_sovereign_liquidity_production_deploy_v1.py"

if not _TARGET.is_file():
    raise SystemExit(f"Missing runbook script: {_TARGET}")

sys.path.insert(0, str(_REPO))
runpy.run_path(str(_TARGET), run_name="__main__")
