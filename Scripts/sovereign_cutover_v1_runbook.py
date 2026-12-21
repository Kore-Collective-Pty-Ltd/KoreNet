#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Execute sovereign-cutover-v1 runbook (fail-closed).

Requires exact phrase:
  CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1

Usage:
  # Phase 0 LIFE probe only
  python Scripts/sovereign_cutover_v1_runbook.py --phase0-only

  # Full seal (Phase 0 + 1) after quorum flags
  python Scripts/sovereign_cutover_v1_runbook.py \\
    --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1" \\
    --ceo-approval --cfo-approval \\
    --genesis-block-hash "<hash>"

  # Phase 2 severance record (still no payment execution)
  python Scripts/sovereign_cutover_v1_runbook.py ... --execute-phase2
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.sovereign_cutover_v1 import (  # noqa: E402
    REQUIRED_CONFIRMATION,
    RUNBOOK_ID,
    execute_sovereign_cutover_v1,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Runbook {RUNBOOK_ID}")
    parser.add_argument("--correlation-id", default="")
    parser.add_argument(
        "--confirmation-phrase",
        default="",
        help=f'Exact: "{REQUIRED_CONFIRMATION}"',
    )
    parser.add_argument("--phase0-only", action="store_true")
    parser.add_argument(
        "--execute-phase2",
        action="store_true",
        help="Record Phase 2 severance (no payment execution)",
    )
    parser.add_argument(
        "--execute-phase3",
        action="store_true",
        help="Run Phase 3 fleet re-anchor after Phase 2",
    )
    parser.add_argument(
        "--phase3-only",
        action="store_true",
        help="Phase 3 only (requires prior Phase 2 evidence + quorum)",
    )
    parser.add_argument("--ceo-approval", action="store_true")
    parser.add_argument("--cfo-approval", action="store_true")
    parser.add_argument("--genesis-block-hash", default="")
    parser.add_argument("--output-json", default="")
    args = parser.parse_args()

    os.environ.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )
    os.environ.setdefault("REPO_ROOT", str(REPO))
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")

    if not os.environ.get("LICK_HMAC_KEY"):
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433
            import base64

            os.environ["LICK_HMAC_KEY"] = base64.b64encode(
                fetch_lick_hmac_key_from_azure()
            ).decode("ascii")
        except Exception as exc:
            print(json.dumps({"error": "lick_key_unavailable", "detail": str(exc)}))
            return 1

    result = execute_sovereign_cutover_v1(
        confirmation_phrase=args.confirmation_phrase,
        correlation_id=args.correlation_id or None,
        phase0_only=args.phase0_only,
        execute_phase2=args.execute_phase2,
        execute_phase3=args.execute_phase3,
        phase3_only=args.phase3_only,
        ceo_approval=args.ceo_approval,
        cfo_approval=args.cfo_approval,
        genesis_block_hash=args.genesis_block_hash,
    )

    out = result.to_dict()
    print(json.dumps(out, indent=2))

    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(json.dumps(out, indent=2), encoding="utf-8")

    if result.execution_status in ("BLOCKED",):
        return 2
    if result.execution_status in ("PHASE0_GREEN", "SEALED_AWAITING_PHASE2", "CUTOVER_COMPLETE", "CUTOVER_FULLY_COMPLETE", "PHASE3_PARTIAL"):
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
