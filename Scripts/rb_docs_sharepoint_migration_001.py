#!/usr/bin/env python3
"""RB-DOCS-SHAREPOINT-MIGRATION-001 — governed wrapper around
Scripts/migrate_static_to_sharepoint.py.

Translates the executor's KORENET_* env contract into the migration script's
argv contract and performs the migration:

  KORENET_RUNBOOK_ID            must equal RB-DOCS-SHAREPOINT-MIGRATION-001
  KORENET_CONFIRMATION_PHRASE   exact phrase (verified again here, fail-closed)
  KORENET_CORRELATION_ID        stamped onto the receipt
  KORENET_RUNBOOK_PARAMETERS    {"execute": bool, "receiptPath": str}

execute=false/absent -> the migration runs in --dry-run mode (plan emitted,
zero writes). execute=true requires receiptPath OUTSIDE the repository
(migration-script invariant) and performs the real Graph upload, writing the
completed receipt to receiptPath. Any failure is terminal — no retry.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-DOCS-SHAREPOINT-MIGRATION-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
MIGRATION_SCRIPT = REPO_ROOT / "Scripts" / "migrate_static_to_sharepoint.py"


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "docs.sharepoint.migration.runbook",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                **extra,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") not in ("", RUNBOOK_ID):
        emit("FAILED", correlation_id, "runbookId binding mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "confirmation phrase mismatch")
        return 2
    if not MIGRATION_SCRIPT.exists():
        emit("FAILED", correlation_id, f"migration script missing: {MIGRATION_SCRIPT}")
        return 2

    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        emit("FAILED", correlation_id, "KORENET_RUNBOOK_PARAMETERS is not JSON")
        return 2

    execute = params.get("execute") is True
    args = [sys.executable, str(MIGRATION_SCRIPT), "--generated-only",
            "--root", str(REPO_ROOT)]
    if not execute:
        args.append("--dry-run")
    else:
        receipt = params.get("receiptPath")
        if not isinstance(receipt, str) or not receipt:
            emit("BLOCKED", correlation_id,
                 "execute=true requires receiptPath outside the repository")
            return 2
        args += ["--receipt", receipt]

    result = subprocess.run(args, capture_output=True, text=True, timeout=1800)
    for line in (result.stdout or "").splitlines():
        print(line, flush=True)
    if result.returncode != 0:
        emit("FAILED", correlation_id, "migration script failed",
             exitCode=result.returncode, stderrTail=(result.stderr or "")[-1500:])
        return 2
    emit("COMPLETED", correlation_id,
         "dry-run plan emitted" if not execute else "migration completed; receipt written",
         receiptPath=params.get("receiptPath") if execute else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
