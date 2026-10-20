#!/usr/bin/env python3
"""RB-CSRB-INSTRUCTION-POSTING-001 — post the sealed CSRB emission to the
vault ledger.

Re-emits the sealed-register disbursement plan in-process via
rb_csrb_disbursement_001.py (same seal chain, same pairing manifest, same
fail-closed verification), then inserts one row per executable instruction
into fabric.vault_forced_credits (Azure SQL / MSSQL):

  status='PENDING'  classification='CSRB_DISBURSEMENT'  is_spendable=0
  correlation_id = '<sourceCorrelationId>:<allocationId>'  (UNIQUE -> replay-safe)

These rows are ledger records of emitted instructions — NOT settled funds and
NOT bank transmission. Bank-side acceptance remains a separate stage.

Fail-closed rules:
  - parameters.execute must be true and parameters.sourceCorrelationId present
  - plan emission subprocess must succeed and return mode EXECUTE
  - amounts exceeding DECIMAL(18,2) capacity are skipped and reported, never
    truncated
  - any seal/merge failure in the emission aborts before a single insert

Persistence is MSSQL-only: KORENET_SQL_CONNECTION_STRING (or an Azure-SQL
KORENET_VAULT_DB_DSN) resolved by korenet_mssql with AAD token auth.
PostgreSQL DSNs are not honoured.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from post_csrb_disbursement_instructions import (  # noqa: E402
    INSERT_SQL,
    insert_params,
    to_row,
)
import korenet_mssql  # noqa: E402

RUNBOOK_ID = "RB-CSRB-INSTRUCTION-POSTING-001"
REQUESTED_ACTION = "POST_CSRB_INSTRUCTIONS"
EMITTER = Path(__file__).resolve().parent / "rb_csrb_disbursement_001.py"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))

DECIMAL_18_2_MAX = 10**16 - 1  # integer digits <= 16


def _emit_plan(source_corr: str, anchor: str) -> dict:
    env = dict(os.environ)
    env["KORENET_RUNBOOK_PARAMETERS"] = json.dumps(
        {"execute": True, "genesisAnchor": anchor}
    )
    env["KORENET_CORRELATION_ID"] = source_corr
    proc = subprocess.run(
        [sys.executable, str(EMITTER)],
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
        cwd=str(Path(__file__).resolve().parent.parent),
    )
    if proc.returncode != 0:
        raise SystemExit(
            f"FAIL-CLOSED: plan emission failed: " f"{proc.stderr.strip()[-2000:]}"
        )
    plan = json.loads(proc.stdout)
    if plan.get("mode") != "EXECUTE":
        raise SystemExit("FAIL-CLOSED: emitted plan is not EXECUTE mode")
    if plan.get("correlationId") != source_corr:
        raise SystemExit("FAIL-CLOSED: emitted plan correlation mismatch")
    return plan


def main() -> int:
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    run_corr = os.environ.get("KORENET_CORRELATION_ID", "unknown")
    intent = parameters.get("executionIntentObject") or {}
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
        or intent.get("movesMoney") is not True
    ):
        raise SystemExit(
            "FAIL-CLOSED: executionIntentObject does not bind this posting"
        )
    if parameters.get("execute") is not True:
        print(
            json.dumps(
                {
                    "runbook": RUNBOOK_ID,
                    "correlationId": run_corr,
                    "status": "DRY_RUN",
                    "posted": 0,
                }
            )
        )
        return 0

    source_corr = str(parameters.get("sourceCorrelationId") or "").strip()
    if not source_corr:
        raise SystemExit("FAIL-CLOSED: parameters.sourceCorrelationId required")
    anchor = str(parameters.get("genesisAnchor") or "")

    plan = _emit_plan(source_corr, anchor)
    instructions = plan.get("plan") or []
    if not instructions:
        raise SystemExit("FAIL-CLOSED: emitted plan contains no instructions")

    rows, oversize = [], []
    for instr in instructions:
        amt = str(instr.get("amount", "")).replace(",", "")
        if amt.isdigit() and int(amt) > DECIMAL_18_2_MAX:
            oversize.append(instr.get("allocationId"))
            continue
        row = to_row(source_corr, instr)
        if row:
            rows.append(row)

    inserted, conflicts, failed = 0, 0, []
    conn = korenet_mssql.connect()
    try:
        cur = conn.cursor()
        for row in rows:
            try:
                cur.execute(INSERT_SQL, insert_params(row))
                if cur.fetchone():
                    inserted += 1
                else:
                    conflicts += 1
            except Exception as exc:  # per-row failure -> abort whole txn
                failed.append({"correlationId": row[1], "error": str(exc)[:400]})
                raise
        conn.commit()
    finally:
        conn.close()

    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": run_corr,
        "sourceCorrelationId": source_corr,
        "genesisAnchor": anchor or "UNBOUND",
        "emittedPlanSha256": hashlib.sha256(json.dumps(plan).encode()).hexdigest(),
        "instructionsEmitted": len(instructions),
        "rowsPrepared": len(rows),
        "inserted": inserted,
        "alreadyPosted": conflicts,
        "oversizeSkipped": oversize,
        "failed": failed,
        "status": "PENDING",
        "isSpendable": False,
        "postedAt": datetime.now(timezone.utc).isoformat(),
    }
    out = json.dumps(result, indent=2)
    print(out)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(out.encode()).hexdigest()
    (EVIDENCE_DIR / f"{digest}.json").write_text(out, encoding="utf-8")
    print(f"[evidence] {digest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
