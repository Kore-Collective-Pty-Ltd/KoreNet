#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""End-to-end production orchestrator - LIFE = KoreNet under General Benjii quorum.

Dry-run (default): PNR + LIFE + quorum + manifest TLS lint/fix + payroll readiness probe.
Live (--execute): full remaining runbooks + cluster TLS apply + optional payroll live.

Usage:
  python3 Scripts/execute_e2e_production_orchestrator_v1.py

  python3 Scripts/execute_e2e_production_orchestrator_v1.py \\
    --execute --include-payroll-live \\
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

from korenet_infrastructure.sovereign.e2e_production_orchestrator import (  # noqa: E402
    run_e2e_production_orchestrator,
    write_e2e_evidence,
)

ARTIFACTS = REPO / "artifacts" / "e2e_production_orchestration"


def main() -> int:
    parser = argparse.ArgumentParser(description="e2e-production-orchestrator-v1")
    parser.add_argument(
        "--correlation-id",
        default=os.getenv("CORRELATION_ID", str(uuid.uuid4())),
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument(
        "--include-payroll-live",
        action="store_true",
        help="With --execute: dispatch new employee payroll (requires corridor ACK + vault balances)",
    )
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "orchestration-latest.json"),
    )
    args = parser.parse_args()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    if args.execute:
        sys.path.insert(0, str(REPO / "Scripts"))
        try:
            from sovereign_stack_protocols import (  # noqa: WPS433
                APEX_MAXIMUM_SOVEREIGN_STACK,
                apex_sovereign_enhancement_env,
            )

            os.environ.update(apex_sovereign_enhancement_env(list(APEX_MAXIMUM_SOVEREIGN_STACK)))
        except ImportError:
            pass

    report = run_e2e_production_orchestrator(
        correlation_id=args.correlation_id,
        execute=args.execute,
        include_payroll_live=args.include_payroll_live,
    )
    write_e2e_evidence(report)
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report.get("status") in ("COMPLETED", "PROBE_READY") else 1


if __name__ == "__main__":
    raise SystemExit(main())
