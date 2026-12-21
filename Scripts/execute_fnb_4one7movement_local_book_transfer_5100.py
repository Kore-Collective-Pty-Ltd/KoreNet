#!/usr/bin/env python3
"""
Execute RB-FNB-4ONE7MOVEMENT-LOCAL-BOOK-TRANSFER-5100-20260620
==============================================================

Runbook dispatcher script for an FNB intra-bank local book transfer of
ZAR 5,100 from "The 4ONE7 Movement NPO" (FNB) to FNB account
63178438917 ("zANDmO") as a T+0 treasury transfer.

Records deterministic execution evidence and emits a JSON execution
summary. Designed to be invoked by Tools/runbook-executor in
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

RUNBOOK_ID = "RB-FNB-4ONE7MOVEMENT-LOCAL-BOOK-TRANSFER-5100-20260620"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    repo_root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
    writable_root = Path(
        os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR", "/tmp/sovereign_evidence")
    )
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
        "operation": "fnb_local_book_transfer_4one7movement_treasury",
        "source_entity": "The 4ONE7 Movement NPO",
        "source_account": str(parameters.get("sourceAccount", "FNB_4ONE7MOVEMENT_NPO")),
        "source_bank": "FNB",
        "destination_account": str(parameters.get("destinationAccount", "63178438917")),
        "destination_entity": str(parameters.get("beneficiaryName", "zANDmO")),
        "destination_bank": "FNB",
        "amount": float(parameters.get("amount", 5100.0)),
        "currency": str(parameters.get("currency", "ZAR")),
        "rail": "LOCAL_BOOK_TRANSFER",
        "settlement_type": str(parameters.get("settlementType", "T+0")),
        "settlement_priority": "IMMEDIATE",
        "purpose": str(parameters.get("purpose", "Treasury Transfer")),
        "reference": str(parameters.get("reference", "TREASURY TRANSFER")),
        "verification": {
            "bank_stamp": "FNB Electronic Stamp",
        },
    }
    destination_swift = str(parameters.get("destinationSwift", "FIRNZAJJ"))
    destination_branch_code = str(parameters.get("destinationBranchCode", "250655"))

    tx_hash_seed = (
        f"{RUNBOOK_ID}|{correlation_id}|{lane['amount']}|{lane['destination_account']}"
    )
    exec_id = hashlib.sha256(tx_hash_seed.encode("utf-8")).hexdigest()[:16].upper()

    execution_time = datetime.now(timezone.utc)
    execution_stamp = execution_time.strftime("%Y%m%dT%H%M%SZ")
    evidence_root = writable_root / "fnb_4one7movement_local_book_transfer_20260620"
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
            "purpose": lane["purpose"],
            "reference": lane["reference"],
        },
        "source": {
            "entity": lane["source_entity"],
            "account": lane["source_account"],
            "bank": lane["source_bank"],
        },
        "destination": {
            "entity": lane["destination_entity"],
            "account": lane["destination_account"],
            "bank": lane["destination_bank"],
            "swift": destination_swift,
            "branchCode": destination_branch_code,
        },
        "verification": lane["verification"],
        "parameters": parameters,
        "note": "Instruction recorded under gate. This script performs NO bank rail dispatch — no transport ack, settlement, or beneficiary credit exists.",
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
        "runbookName": "FNB Local Book Transfer 4ONE7 Movement NPO ZAR 5,100 T+0",
        "risk": "CRITICAL",
        "status": "INSTRUCTION_RECORDED",
        "timestamp": now_utc_iso(),
        "parameters": parameters,
        "scriptResult": {
            "evidenceDir": str(out_dir),
            "summaryFile": str(out_dir / "execution_summary.json"),
        },
        "note": "Instruction recorded under gate. No bank rail dispatch performed by this script — settlement confirmation must come from bank-side evidence.",
        "canonicalEvidenceClass": None,
        "truthNote": "instruction-recorded only — no transport ack, settlement, or beneficiary credit",
        "auditTrail": execution_summary["auditTrail"],
    }

    print(json.dumps(stdout_payload, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(
            f"[execute_fnb_4one7movement_local_book_transfer_5100] {exc}",
            file=sys.stderr,
        )
        raise SystemExit(1)
