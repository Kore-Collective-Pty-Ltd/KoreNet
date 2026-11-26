#!/usr/bin/env python3
"""
Execute RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603
=========================================================================

This dispatcher records execution evidence for a fifteen-leg FNB H2H treasury
intra-company liquidity instruction set dated 2026-06-03.

Important safety property:
- raw beneficiary account numbers are never written to repo artifacts
- the committed runbook plan stores only masked accounts + SHA-256 hashes
- runtime transfer inputs, when supplied, are verified against those hashes
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

RUNBOOK_ID = "RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
PLAN_DIR = "fnb_operational_treasury_h2h_intracompany_liquidity_20260603"


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def mask_account(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) < 4:
        raise RuntimeError("Account number must contain at least 4 digits")
    return f"{'*' * max(len(digits) - 4, 0)}{digits[-4:]}"


def bool_flag(parameters: Dict[str, Any], *keys: str) -> bool:
    for key in keys:
        value = parameters.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in {"1", "true", "yes", "y", "on"}:
            return True
    return False


def redact_transfer(transfer: Dict[str, Any]) -> Dict[str, Any]:
    redacted = dict(transfer)
    account_number = transfer.get("accountNumber")
    if isinstance(account_number, str) and account_number.strip():
        redacted["accountMasked"] = mask_account(account_number.strip())
        redacted["accountSha256"] = sha256_hex(account_number.strip())
    redacted.pop("accountNumber", None)
    return redacted


def sanitize_parameters(parameters: Dict[str, Any]) -> Dict[str, Any]:
    sanitized = copy.deepcopy(parameters)
    transfers = sanitized.get("transfers")
    if isinstance(transfers, list):
        sanitized["transfers"] = [
            redact_transfer(item) if isinstance(item, dict) else item for item in transfers
        ]
    return sanitized


def draft_transfers(planned_transfers: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    drafted: List[Dict[str, Any]] = []
    for index, planned in enumerate(planned_transfers, start=1):
        drafted.append(
            {
                "sequence": index,
                "beneficiaryName": planned["beneficiaryName"],
                "accountMasked": planned.get("accountMasked", "REQUIRED_AT_EXECUTION"),
                "accountSha256": planned["accountSha256"],
                "amount": planned["amount"],
                "currency": planned["currency"],
                "valueDate": planned["valueDate"],
                "accountType": planned["accountType"],
                "rail": planned["rail"],
                "feeBearer": planned["feeBearer"],
                "purpose": planned["purpose"],
                "hashVerified": False,
                "accountBinding": "hash-locked" if planned.get("accountSha256") else "operator-supplied-at-execution",
            }
        )
    return drafted


def runtime_transfers_verified(
    planned_transfers: List[Dict[str, Any]],
    provided_transfers: Any,
) -> List[Dict[str, Any]]:
    if not isinstance(provided_transfers, list):
        raise RuntimeError("parameters.transfers must be a JSON array when supplied")
    if len(provided_transfers) != len(planned_transfers):
        raise RuntimeError(
            f"Expected {len(planned_transfers)} transfers, received {len(provided_transfers)}"
        )

    verified: List[Dict[str, Any]] = []
    for index, (planned, provided) in enumerate(zip(planned_transfers, provided_transfers), start=1):
        if not isinstance(provided, dict):
            raise RuntimeError(f"Transfer #{index} must be a JSON object")

        account_number = str(provided.get("accountNumber", "")).strip()
        if not account_number:
            raise RuntimeError(f"Transfer #{index} is missing accountNumber")

        account_hash = sha256_hex(account_number)
        planned_hash = planned.get("accountSha256")
        if planned_hash and account_hash != planned_hash:
            raise RuntimeError(
                f"Transfer #{index} account hash mismatch for {planned['beneficiaryName']}"
            )

        provided_amount = str(provided.get("amount", planned["amount"]))
        if provided_amount != str(planned["amount"]):
            raise RuntimeError(
                f"Transfer #{index} amount mismatch. Expected {planned['amount']}, received {provided_amount}"
            )

        verified.append(
            {
                "sequence": index,
                "beneficiaryName": planned["beneficiaryName"],
                "accountMasked": mask_account(account_number),
                "accountSha256": account_hash,
                "amount": planned["amount"],
                "currency": planned["currency"],
                "valueDate": planned["valueDate"],
                "accountType": planned["accountType"],
                "rail": planned["rail"],
                "feeBearer": planned["feeBearer"],
                "purpose": planned["purpose"],
                "hashVerified": bool(planned_hash),
                "accountBinding": "hash-locked" if planned_hash else "operator-supplied-at-execution",
            }
        )

    return verified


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

    repo_evidence_root = repo_root / "deployments" / "sovereign_evidence" / PLAN_DIR
    runbook_plan_path = repo_evidence_root / "runbook_plan.json"
    runbook_request_path = repo_evidence_root / "runbook_registration_request.json"

    if not runbook_plan_path.exists() or not runbook_request_path.exists():
        raise RuntimeError(
            f"Required runbook artifacts missing under {repo_evidence_root}"
        )

    runbook_plan = load_json(runbook_plan_path)
    runbook_request = load_json(runbook_request_path)
    planned_transfers = runbook_plan.get("transfers")
    if not isinstance(planned_transfers, list) or not planned_transfers:
        raise RuntimeError("runbook_plan.json must contain a non-empty transfers array")

    dry_run = bool_flag(parameters, "dryRun", "dry_run", "validateOnly", "validate_only")
    provided_transfers = parameters.get("transfers")

    if "valueDate" in parameters and str(parameters["valueDate"]) != str(runbook_plan["valueDate"]):
        raise RuntimeError(
            f"valueDate mismatch. Expected {runbook_plan['valueDate']}, received {parameters['valueDate']}"
        )

    if "feeBearer" in parameters and str(parameters["feeBearer"]).upper() != str(runbook_plan["feeBearer"]).upper():
        raise RuntimeError(
            f"feeBearer mismatch. Expected {runbook_plan['feeBearer']}, received {parameters['feeBearer']}"
        )

    if provided_transfers is None:
        if not dry_run:
            raise RuntimeError(
                "Full beneficiary account numbers must be supplied in parameters.transfers unless dryRun=true"
            )
        effective_transfers = draft_transfers(planned_transfers)
        status = "READY"
        note = (
            "Draft validated against the committed redacted plan. Supply full beneficiary "
            "accounts in parameters.transfers for gated submission."
        )
    else:
        effective_transfers = runtime_transfers_verified(planned_transfers, provided_transfers)
        status = "INSTRUCTION_RECORDED"
        note = (
            "Instruction recorded under gate — this script performs NO bank rail "
            "dispatch. Raw account numbers were hash-verified where available and "
            "intentionally not persisted; no transport ack, settlement, or "
            "beneficiary credit exists."
        )

    total_amount = str(runbook_plan["totals"]["amount"])
    exec_seed = f"{RUNBOOK_ID}|{correlation_id}|{total_amount}|{len(effective_transfers)}"
    exec_id = hashlib.sha256(exec_seed.encode("utf-8")).hexdigest()[:16].upper()
    execution_time = datetime.now(timezone.utc)
    execution_stamp = execution_time.strftime("%Y%m%dT%H%M%SZ")

    evidence_root = writable_root / PLAN_DIR
    out_dir = evidence_root / "executions" / f"exec_{execution_stamp}_{exec_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    sanitized_parameters = sanitize_parameters(parameters)
    execution_summary = {
        "success": True,
        "status": status,
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "execId": exec_id,
        "timestamp": now_utc_iso(),
        "operation": runbook_plan["operation"],
        "source": runbook_request["runbook"]["source"],
        "settlement": runbook_request["runbook"]["settlement"],
        "totals": runbook_plan["totals"],
        "transfers": effective_transfers,
        "parameters": sanitized_parameters,
        "canonicalEvidenceClass": None,
        "truthNote": "instruction-recorded only — no transport ack, settlement, or beneficiary credit",
        "interpretationNote": runbook_request["runbook"]["interpretationNote"],
        "note": note,
        "auditTrail": [
            {
                "timestamp": now_utc_iso(),
                "action": "EXECUTE_RECORDED" if status == "INSTRUCTION_RECORDED" else "VALIDATED_DRY_RUN",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "outcome": status,
                "canonicalEvidenceClass": None,
                "truthNote": "instruction-recorded only — no rail dispatch performed by this script",
                "detail": f"Runbook {status.lower()} under execId {exec_id}",
                "operatorId": "unknown",
            }
        ],
    }

    summary_file = out_dir / "execution_summary.json"
    summary_file.write_text(json.dumps(execution_summary, indent=2), encoding="utf-8")

    stdout_payload = {
        "success": True,
        "correlationId": correlation_id,
        "execId": exec_id,
        "runbookId": RUNBOOK_ID,
        "runbookName": "FNB Operational Treasury H2H Intra-company Liquidity ZAR 6.06B",
        "risk": "CRITICAL",
        "status": status,
        "timestamp": now_utc_iso(),
        "totals": runbook_plan["totals"],
        "parameters": sanitized_parameters,
        "scriptResult": {
            "evidenceDir": str(out_dir),
            "summaryFile": str(summary_file),
        },
        "note": note,
        "auditTrail": execution_summary["auditTrail"],
    }

    print(json.dumps(stdout_payload, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(
            f"[execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603] {exc}",
            file=sys.stderr,
        )
        raise SystemExit(1)
