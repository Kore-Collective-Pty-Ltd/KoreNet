#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Unified ecosystem master orchestrator - LIFE = KoreNet, General Benjii quorum authority.

Full enhancement, cross-integration, unification, activation, validation,
orchestration, monitoring, deployment, and self-healing probe across the
entire sovereign ecosystem under General Benjii allocation.

Dry-run (default): LIFE gate + quorum + ecosystem probes only.
Live (--execute): includes deploy, UETR/UV backfill, bank integrations.

Usage:
  python3 Scripts/execute_unified_ecosystem_master_orchestrator_v1.py \\
    --correlation-id e19d8754-dba6-4388-b485-7bc52e6374e0

  python3 Scripts/execute_unified_ecosystem_master_orchestrator_v1.py \\
    --execute \\
    --correlation-id e19d8754-dba6-4388-b485-7bc52e6374e0
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.unified_ecosystem_master import (  # noqa: E402
    run_unified_ecosystem_master,
    write_master_evidence,
)

ARTIFACTS = REPO / "artifacts" / "unified_ecosystem_master"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="unified-ecosystem-master-v1")
    parser.add_argument(
        "--correlation-id",
        default=os.getenv("CORRELATION_ID", str(uuid.uuid4())),
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--skip-bank-integrations", action="store_true")
    parser.add_argument("--skip-uetr-uv", action="store_true")
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "master-latest.json"),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(REPO / "Scripts"))
    try:
        from sovereign_stack_protocols import apex_sovereign_enhancement_env, APEX_MAXIMUM_SOVEREIGN_STACK  # noqa: WPS433

        if args.execute:
            os.environ.update(apex_sovereign_enhancement_env(list(APEX_MAXIMUM_SOVEREIGN_STACK)))
    except ImportError:
        pass

    report = run_unified_ecosystem_master(
        correlation_id=args.correlation_id,
        execute=args.execute,
        include_bank_integrations=not args.skip_bank_integrations,
        include_uetr_uv=not args.skip_uetr_uv,
    )
    write_master_evidence(report)
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report.get("status") in ("COMPLETED", "PROBE_READY") else 1


if __name__ == "__main__":
    raise SystemExit(main())
