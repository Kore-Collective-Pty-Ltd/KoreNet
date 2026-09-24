#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run LIFE ladder Phase 0 probe (Liquidity - Identity - Finality - Evidence)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.life_ladder_probe import (  # noqa: E402
    bootstrap_life_ladder_env,
    run_life_ladder_probe,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="LIFE ladder Phase 0 probe")
    parser.add_argument("--correlation-id", default="")
    parser.add_argument("--output-json", default="")
    parser.add_argument(
        "--allow-amber",
        action="store_true",
        help="Treat AMBER rungs as non-blocking (audit only)",
    )
    args = parser.parse_args()

    if args.allow_amber:
        os.environ["LIFE_ALLOW_AMBER"] = "1"

    os.environ.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )
    os.environ.setdefault("REPO_ROOT", str(REPO))
    bootstrap_life_ladder_env(os.environ)

    result = run_life_ladder_probe(
        correlation_id=args.correlation_id or None,
        seal_evidence=True,
    )
    out = result.to_dict()
    text = json.dumps(out, indent=2)
    print(text)

    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(text, encoding="utf-8")

    return 0 if result.armed_for_cutover else 2


if __name__ == "__main__":
    sys.exit(main())
