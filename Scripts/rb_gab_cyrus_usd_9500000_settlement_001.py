#!/usr/bin/env python3
"""
Execute RB-GAB-CYRUS-USD-9500000-001
================================================================

Local-book-transfer lane handler for the Cyrus Technology settlement.
Owner instruction: the settlement is a LOCAL BOOK TRANSFER.

This runbook dispatcher script records execution evidence for the
local-book-transfer lane and emits a deterministic execution summary.

It is designed to be called by Tools/runbook-executor and to run in
non-interactive production automation.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

RUNBOOK_ID = "RB-GAB-CYRUS-USD-9500000-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    writable_root = Path(os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR", "/tmp/sovereign_evidence"))
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    runbook_id = os.getenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    confirmation_phrase = os.getenv("KORENET_CONFIRMATION_PHRASE", "")

    if runbook_id != RUNBOOK_ID:
        raise RuntimeError(f"Unexpected runbook id: {runbook_id}")

    if confirmation_phrase != EXPECTED_CONFIRMATION:
        raise RuntimeError("Confirmation phrase mismatch in dispatcher script")

    parameters_raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parameters = json.loads(parameters_raw)
        if not isinstance(parameters, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    except Exception as exc:
        raise RuntimeError(f"Invalid KORENET_RUNBOOK_PARAMETERS: {exc}") from exc

    lane: Dict[str, Any] = {
        "operation": "gab_cyrus_usd_local_book_transfer",
        "amount": 9500000.0,
        "currency": "USD",
        "rail": "LOCAL_BOOK_TRANSFER",
        "settlement_type": "T+0",
        "settlement_priority": "IMMEDIATE",
        "beneficiary_entity": "Cyrus Technology (Pty) Ltd",
        "beneficiary_registration": "2015/160624/07",
        "beneficiary_bank": "Capitec Bank Limited",
        "beneficiary_ledger_reference": "GAB-LGR-CYRUS-USD-201516062407",
        "external_reference": "KORE-CYRUS-USD-9500000-20261102-01",
        "idempotency_key": "KORE_CYRUS_USD_9500000_20261102_01",
    }

    tx_hash_seed = f"{RUNBOOK_ID}|{correlation_id}|{lane['amount']}|{lane['beneficiary_ledger_reference']}"
    exec_id = hashlib.sha256(tx_hash_seed.encode("utf-8")).hexdigest()[:16].upper()

    execution_time = datetime.now(timezone.utc)
    execution_stamp = execution_time.strftime("%Y%m%dT%H%M%SZ")
    evidence_root = writable_root / "gab_cyrus_usd_9500000"
    out_dir = evidence_root / "executions" / f"exec_{execution_stamp}_{exec_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    execution_summary = {
        "success": True,
        "status": "INSTRUCTION_RECORDED",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "execId": exec_id,
        "timestamp": now_utc_iso(),
        "operation": lane["operation"],
        "settlement": {
            "rail": lane["rail"],
            "settlement_type": lane["settlement_type"],
            "priority": lane["settlement_priority"],
        },
        "transaction": {
            "amount": lane["amount"],
            "currency": lane["currency"],
            "externalReference": lane["external_reference"],
            "idempotencyKey": lane["idempotency_key"],
        },
        "beneficiary": {
            "entity": lane["beneficiary_entity"],
            "registration": lane["beneficiary_registration"],
            "bank": lane["beneficiary_bank"],
            "ledgerReference": lane["beneficiary_ledger_reference"],
        },
        "parameters": parameters,
        "note": "Instruction recorded under gate. This script performs NO bank rail dispatch - no transport ack, settlement, or beneficiary credit exists.",
        "canonicalEvidenceClass": None,
        "truthNote": "instruction-recorded only; downstream settlement handling is not evidenced by this script",
        "auditTrail": [
            {
                "timestamp": now_utc_iso(),
                "action": "EXECUTE_RECORDED",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "outcome": "RECORDED",
                "detail": f"Runbook instruction recorded (no rail dispatch). ExecId: {exec_id}",
                "operatorId": "unknown",
            }
        ],
    }

    (out_dir / "execution_summary.json").write_text(
        json.dumps(execution_summary, indent=2), encoding="utf-8"
    )

    stdout_payload = {
        "success": True,
        "correlationId": correlation_id,
        "execId": exec_id,
        "runbookId": RUNBOOK_ID,
        "runbookName": "GAB Cyrus USD 9.5M Local Book Transfer",
        "risk": "CRITICAL",
        "status": "INSTRUCTION_RECORDED",
        "timestamp": now_utc_iso(),
        "parameters": parameters,
        "scriptResult": {
            "evidenceDir": str(out_dir),
            "summaryFile": str(out_dir / "execution_summary.json"),
        },
        "note": "Instruction recorded. No dispatch performed - settlement confirmation must come from bank-side evidence, not this script.",
        "canonicalEvidenceClass": None,
        "truthNote": "instruction-recorded only - no rail dispatch performed by this script",
        "auditTrail": execution_summary["auditTrail"],
    }

    print(json.dumps(stdout_payload, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[rb_gab_cyrus_usd_9500000_settlement_001] {exc}", file=sys.stderr)
        raise SystemExit(1)
