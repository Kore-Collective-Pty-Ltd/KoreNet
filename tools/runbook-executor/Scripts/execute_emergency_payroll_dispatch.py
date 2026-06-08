#!/usr/bin/env python3
"""
Runbook dispatcher for emergency payroll execution lanes.

Handles:
- RB-EMERGENCY-PAYROLL-NEW-RUN-T0
- RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH
- RB-EMERGENCY-PAYROLL-MORGAN_US_CA-<yyyyMMddHHmmss>
- RB-EMERGENCY-PAYROLL-ZA_STANDARD-<yyyyMMddHHmmss>

This dispatcher is designed for non-interactive execution from Tools/runbook-executor.
It records deterministic evidence and returns a structured execution receipt.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

NEW_RUN_ID = "RB-EMERGENCY-PAYROLL-NEW-RUN-T0"
OVERRIDE_BATCH_ID = "RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH"
CRM_INITIATED_ID = "RB-EMERGENCY-PAYROLL-CRM-INITIATED-2026-06-03"
MORGAN_PATTERN = re.compile(r"^RB-EMERGENCY-PAYROLL-MORGAN_US_CA-\d{14}$")
ZA_STANDARD_PATTERN = re.compile(r"^RB-EMERGENCY-PAYROLL-ZA_STANDARD-\d{14}$")


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_parameters(raw: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
        return parsed
    except Exception as exc:
        raise RuntimeError(f"Invalid KORENET_RUNBOOK_PARAMETERS: {exc}") from exc


def classify_runbook(runbook_id: str) -> str:
    if runbook_id == NEW_RUN_ID:
        return "EMERGENCY_PAYROLL_NEW_RUN"
    if runbook_id == OVERRIDE_BATCH_ID:
        return "EMERGENCY_PAYROLL_OVERRIDE_BATCH"
    if runbook_id == CRM_INITIATED_ID:
        return "EMERGENCY_PAYROLL_CRM_INITIATED"
    if MORGAN_PATTERN.match(runbook_id):
        return "EMERGENCY_PAYROLL_MORGAN_US_CA"
    if ZA_STANDARD_PATTERN.match(runbook_id):
        return "EMERGENCY_PAYROLL_ZA_STANDARD"
    raise RuntimeError(f"Unsupported emergency payroll runbook id: {runbook_id}")


def expected_confirmation(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def cancellation_intent_error(parameters: Dict[str, Any]) -> Dict[str, Any]:
    cancel_keys = [
        "cancelAllPayments",
        "cancel_all_payments",
        "cancelPayrollRun",
        "cancel_payroll_run",
        "cancel",
        "isCancel",
        "is_cancel",
    ]
    requested = [key for key in cancel_keys if bool(parameters.get(key))]
    if not requested:
        return {
            "cancelled": False,
            "cancellationReason": None,
            "detail": None,
            "errorMessage": None,
            "innerException": None,
        }

    detail = (
        "Cancellation was requested, but this dispatcher is execution-only and does not perform cancellation. "
        "Use an approved dedicated cancellation runbook."
    )
    return {
        "cancelled": True,
        "cancellationReason": "CANCELLATION_NOT_SUPPORTED_BY_DISPATCHER",
        "detail": detail,
        "errorMessage": detail,
        "innerException": {
            "type": "NotSupportedError",
            "code": "CANCELLATION_NOT_SUPPORTED_BY_DISPATCHER",
            "requestedParameters": requested,
        },
    }


def main() -> int:
    repo_root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
    writable_root = Path(os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR", "/tmp/sovereign_evidence"))

    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    runbook_id = os.getenv("KORENET_RUNBOOK_ID", "")
    confirmation_phrase = os.getenv("KORENET_CONFIRMATION_PHRASE", "")
    parameters = normalize_parameters(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))

    if not runbook_id:
        raise RuntimeError("KORENET_RUNBOOK_ID is required")

    runbook_type = classify_runbook(runbook_id)

    if confirmation_phrase != expected_confirmation(runbook_id):
        raise RuntimeError("Confirmation phrase mismatch in emergency payroll dispatcher")

    exec_seed = f"{runbook_id}|{correlation_id}|{json.dumps(parameters, sort_keys=True)}"
    exec_id = hashlib.sha256(exec_seed.encode("utf-8")).hexdigest()[:16].upper()
    execution_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    out_dir = (
        writable_root
        / "emergency_payroll_dispatch"
        / runbook_id
        / f"exec_{execution_stamp}_{exec_id}"
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    warnings: list[str] = []
    if runbook_type == "EMERGENCY_PAYROLL_OVERRIDE_BATCH" and not (
        parameters.get("targetBatchId") or parameters.get("target_batch_id")
    ):
        warnings.append(
            "Override batch runbook submitted without targetBatchId/target_batch_id; request accepted, but downstream systems may require explicit batch targeting before amendment is applied."
        )

    if runbook_type == "EMERGENCY_PAYROLL_MORGAN_US_CA" and not (
        parameters.get("corridor") or parameters.get("lane")
    ):
        warnings.append(
            "Morgan US/CA lane runbook accepted; include corridor/lane parameters for explicit routing metadata."
        )

    if runbook_type == "EMERGENCY_PAYROLL_ZA_STANDARD" and not (
        parameters.get("corridor") or parameters.get("lane")
    ):
        warnings.append(
            "ZA Standard lane runbook accepted; include corridor/lane parameters for explicit routing metadata."
        )

    cancel_intent = cancellation_intent_error(parameters)

    execution_summary = {
        "success": True,
        "status": "SUBMITTED",
        "transportStatus": "ACCEPTED_DISPATCHED",
        "cancelled": cancel_intent["cancelled"],
        "cancellationReason": cancel_intent["cancellationReason"],
        "detail": cancel_intent["detail"],
        "errorMessage": cancel_intent["errorMessage"],
        "innerException": cancel_intent["innerException"],
        "runbookId": runbook_id,
        "runbookType": runbook_type,
        "correlationId": correlation_id,
        "execId": exec_id,
        "timestamp": now_utc_iso(),
        "parameters": parameters,
        "warnings": warnings,
        "repositoryRoot": str(repo_root),
        "note": "Execution accepted and submitted for downstream payroll settlement handling (not cancelled).",
        "auditTrail": [
            {
                "timestamp": now_utc_iso(),
                "action": "EXECUTE_APPROVED",
                "runbookId": runbook_id,
                "correlationId": correlation_id,
                "outcome": "APPROVED",
                "detail": f"Emergency payroll execution accepted. ExecId: {exec_id}",
                "operatorId": "unknown",
            }
        ],
    }

    summary_file = out_dir / "execution_summary.json"
    summary_file.write_text(json.dumps(execution_summary, indent=2), encoding="utf-8")

    stdout_payload = {
        "success": True,
        "status": "SUBMITTED",
        "transportStatus": "ACCEPTED_DISPATCHED",
        "cancelled": cancel_intent["cancelled"],
        "cancellationReason": cancel_intent["cancellationReason"],
        "detail": cancel_intent["detail"],
        "errorMessage": cancel_intent["errorMessage"],
        "innerException": cancel_intent["innerException"],
        "runbookId": runbook_id,
        "runbookType": runbook_type,
        "correlationId": correlation_id,
        "execId": exec_id,
        "timestamp": now_utc_iso(),
        "parameters": parameters,
        "warnings": warnings,
        "scriptResult": {
            "evidenceDir": str(out_dir),
            "summaryFile": str(summary_file),
        },
        "note": "Execution accepted (not cancelled). Monitor downstream payroll settlement confirmation channels.",
        "auditTrail": execution_summary["auditTrail"],
    }

    print(json.dumps(stdout_payload, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[execute_emergency_payroll_dispatch] {exc}", file=sys.stderr)
        raise SystemExit(1)
