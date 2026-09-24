#!/usr/bin/env python3
"""Runbook scaffold for RB-CAPITEC-ABSA-1B-SAMOS-T0-001.

This script is intentionally fail-closed by default. It emits a structured
result describing the requested operation and requires explicit non-dryRun
invocation by the runbook executor.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict


RUNBOOK_ID = "RB-CAPITEC-ABSA-1B-SAMOS-T0-001"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def execute(parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Execute runbook payload in a fail-closed manner.

    Real settlement state changes must be performed by approved backend
    executors after confirmation phrase + policy gates pass.
    """
    dry_run = bool(parameters.get("dryRun", True))

    result = {
        "runbookId": RUNBOOK_ID,
        "timestamp": _utc_now(),
        "dryRun": dry_run,
        "status": "DRY_RUN_COMPLETE" if dry_run else "EXECUTE_REQUEST_ACCEPTED",
        "koreId": parameters.get("koreId"),
        "uetr": parameters.get("uetr"),
        "amount": parameters.get("amount"),
        "currency": parameters.get("currency", "ZAR"),
        "notes": [
            "State-changing settlement actions are gated by runbook executor policy.",
            "PNR preflight and confirmation phrase checks are mandatory.",
        ],
    }

    # In non-dry mode we still return orchestration acceptance only. Actual
    # execution is delegated to the governed backend.
    if not dry_run:
        result["status"] = "EXECUTION_DELEGATED_TO_GOVERNED_BACKEND"

    return result


def main() -> None:
    raw = os.getenv("RUNBOOK_PARAMETERS_JSON", "{}")
    try:
        params = json.loads(raw)
    except Exception:
        params = {}

    output = execute(params)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
