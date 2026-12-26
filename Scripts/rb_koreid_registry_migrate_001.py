#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-KOREID-REGISTRY-MIGRATE-001 — apply the KoreID lookup registry (idempotent).

Dispatched by the runbook executor (Tools/runbook-executor). Reads its inputs from
the standard environment-variable contract:

    KORENET_RUNBOOK_ID            -> must equal "RB-KOREID-REGISTRY-MIGRATE-001"
    KORENET_CORRELATION_ID        -> trace id (echoed in structured output)
    KORENET_CONFIRMATION_PHRASE   -> must equal the exact gate phrase
    KORENET_RUNBOOK_PARAMETERS    -> JSON object of parameters

What it does:
  Applies, in dependency order and IDEMPOTENTLY, the KoreID lookup registry by
  delegating to the reviewed, merged apply script:

      Scripts/migrations/apply-koreid-registry.sh

  That script is DRY-RUN by default and only writes when passed --apply. This
  runbook mirrors that: it stays in dry-run unless parameters carry
  {"execute": true}.

Safety contract (fail-closed):
  * Dry-run by DEFAULT. A live apply only runs when parameters carry
    {"execute": true} (or "execute_flag": true).
  * The confirmation phrase must match exactly or the script exits non-zero
    before doing anything.
  * REFERENCE-DATA ONLY — additive lookup tables (kore_* + KoreID Tier-2).
    No payment, settlement, ledger, nostro, treasury, or customer-visible state
    is touched. movesMoney=false, setsCustomerVisible=false.
  * The underlying SQL is idempotent (CREATE TABLE IF NOT EXISTS /
    INSERT ... ON CONFLICT DO NOTHING); re-running is safe.

Database access:
  MANAGED Postgres only. The apply script reaches the KoreNet database via the
  libpq connection string in KORENET_SQL_CONNECTION_STRING (Key Vault / Workload
  Identity injected in the executor environment). There is NO in-cluster pod and
  no kubectl target. Fails closed if the connection string is absent.

Parameters (all optional):
  execute (bool)     : perform the live apply. Default False (dry-run).
  no_snapshot (bool) : skip the pre-apply pg_dump snapshot. Default False.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-KOREID-REGISTRY-MIGRATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))
APPLY_SCRIPT = REPO_ROOT / "Scripts" / "migrations" / "apply-koreid-registry.sh"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(report: dict) -> None:
    print(json.dumps(report, indent=2, default=str))


def _truthy(value) -> bool:
    return value is True or str(value).strip().lower() in {"1", "true", "yes", "on"}


def main() -> int:
    corr = os.environ.get("KORENET_CORRELATION_ID", "")
    rid = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}") or "{}")
    except json.JSONDecodeError as exc:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "FAILED",
                "reason": f"KORENET_RUNBOOK_PARAMETERS is not valid JSON: {exc}",
                "timestamp": _utcnow(),
            }
        )
        return 2

    # --- fail-closed gates ---
    if rid != RUNBOOK_ID:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "REJECTED",
                "reason": f"runbook id mismatch: got '{rid}'",
                "timestamp": _utcnow(),
            }
        )
        return 3
    if phrase != EXPECTED_PHRASE:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "REJECTED",
                "reason": "confirmation phrase mismatch",
                "timestamp": _utcnow(),
            }
        )
        return 4
    if not APPLY_SCRIPT.is_file():
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "FAILED",
                "reason": f"apply script not found: {APPLY_SCRIPT}",
                "timestamp": _utcnow(),
            }
        )
        return 5

    execute = _truthy(params.get("execute", params.get("execute_flag", False)))
    no_snapshot = _truthy(params.get("no_snapshot", False))

    env = dict(os.environ)
    # Managed Postgres only — fail closed if the connection string is not present.
    if not env.get("KORENET_SQL_CONNECTION_STRING"):
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "REJECTED",
                "reason": "KORENET_SQL_CONNECTION_STRING is not set; this runbook targets the "
                "managed Azure PostgreSQL only (no in-cluster pod).",
                "timestamp": _utcnow(),
            }
        )
        return 6

    args = ["bash", str(APPLY_SCRIPT)]
    if execute:
        args.append("--apply")
        if no_snapshot:
            args.append("--no-snapshot")

    report = {
        "runbookId": RUNBOOK_ID,
        "correlationId": corr,
        "mode": "APPLY" if execute else "DRY-RUN",
        "movesMoney": False,
        "setsCustomerVisible": False,
        "command": " ".join(args),
        "timestamp": _utcnow(),
    }

    proc = subprocess.run(
        args, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True
    )
    report["exitCode"] = proc.returncode
    report["stdoutTail"] = (proc.stdout or "")[-8000:]
    report["stderrTail"] = (proc.stderr or "")[-3000:]
    report["status"] = "COMPLETED" if proc.returncode == 0 else "FAILED"
    _emit(report)
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
