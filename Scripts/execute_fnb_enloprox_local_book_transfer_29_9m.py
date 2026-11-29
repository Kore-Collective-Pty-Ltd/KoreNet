#!/usr/bin/env python3
"""
Execute RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601
================================================================

This runbook dispatcher script records execution evidence for the
FNB local-book-transfer lane and emits a deterministic execution summary.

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

RUNBOOK_ID = "RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    repo_root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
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

    repo_evidence_root = (
        repo_root
        / "deployments"
        / "sovereign_evidence"
        / "fnb_enloprox_local_book_transfer_20260601"
    )
    runbook_plan_path = repo_evidence_root / "runbook_plan.json"
    runbook_request_path = repo_evidence_root / "runbook_registration_request.json"

    lane: Dict[str, Any] = {
        "operation": "fnb_local_book_transfer_enloprox_treasury_funding",
        "source_account": "FNB_OPERATIONAL_ACCOUNT",
        "destination_account": "62791811998",
        "destination_entity": "ENLOPROX (PTY) LTD",
        "amount": 29900000.0,
        "currency": "ZAR",
        "rail": "LOCAL_BOOK_TRANSFER",
        "settlement_type": "T+0",
        "settlement_priority": "IMMEDIATE",
        "purpose": "Fuel Investment",
        "reference": "TEST / FUEL INVESTMENT",
        "verification": {
            "bank_stamp": "FNB Electronic Stamp",
            "reference_number": "OD5Z3XWTW4P",
        },
    }
    destination_swift = "FIRNZAJJ"
    destination_branch_code = "220629"

    if runbook_plan_path.exists() and runbook_request_path.exists():
        runbook_plan = load_json(runbook_plan_path)
        runbook_request = load_json(runbook_request_path)
        lane = runbook_plan.get("lanes", [lane])[0]
        destination_swift = (
            runbook_request.get("runbook", {})
            .get("destination", {})
            .get("swift", destination_swift)
        )
        destination_branch_code = (
            runbook_request.get("runbook", {})
            .get("destination", {})
            .get("branchCode", destination_branch_code)
        )
    tx_hash_seed = f"{RUNBOOK_ID}|{correlation_id}|{lane['amount']}|{lane['destination_account']}"
    exec_id = hashlib.sha256(tx_hash_seed.encode("utf-8")).hexdigest()[:16].upper()

    execution_time = datetime.now(timezone.utc)
    execution_stamp = execution_time.strftime("%Y%m%dT%H%M%SZ")
    evidence_root = (
        writable_root / "fnb_enloprox_local_book_transfer_20260601"
    )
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
            "account": lane["source_account"],
        },
        "destination": {
            "entity": lane["destination_entity"],
            "account": lane["destination_account"],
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
        "runbookName": "FNB Enloprox Local Book Transfer ZAR 29.9M",
        "risk": "CRITICAL",
        "status": "INSTRUCTION_RECORDED",
        "timestamp": now_utc_iso(),
        "parameters": parameters,
        "scriptResult": {
            "evidenceDir": str(out_dir),
            "summaryFile": str(out_dir / "execution_summary.json"),
        },
        "note": "Instruction recorded. No dispatch performed — settlement confirmation must come from bank-side evidence, not this script.",
        "canonicalEvidenceClass": None,
        "truthNote": "instruction-recorded only — no rail dispatch performed by this script",
        "auditTrail": execution_summary["auditTrail"],
    }

    print(json.dumps(stdout_payload, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[execute_fnb_enloprox_local_book_transfer_29_9m] {exc}", file=sys.stderr)
        raise SystemExit(1)
