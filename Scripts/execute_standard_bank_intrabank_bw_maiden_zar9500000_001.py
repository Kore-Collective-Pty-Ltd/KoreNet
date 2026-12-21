#!/usr/bin/env python3
"""
Execute RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR9500000-001
=========================================================

Single-leg Standard Bank intra-bank book transfer: ZAR 9,500,000.00 from the
Standard Bank treasury account to the BW Maiden Signature account, dispatched
LIVE via KoreNet API /standardbank/iso20022/h2h/liquidity-batch (ISO 20022
pain.001, PaymentType INTRA, channel HOST_TO_HOST).

This is a REAL bank submission — not an instruction record. Outcome is
confirmed only by bank pain.002/pacs.002 acknowledgement.

Safety properties (same model as the 15-leg liquidity runbook, plus):
- raw beneficiary and source account numbers are never written to artifacts
- both accounts are SHA-256 hash-locked in the committed runbook plan
- amount/currency/beneficiary name are byte-bound to the plan
- if the plan carries a supersedesManualInstruction block,
  parameters.acknowledgeSupersededManualInstruction must name its UETR so a
  live dispatch cannot coexist with a pending manual placement (double-pay
  guard); this plan has none — it is a distinct owner-directed payment
- dryRun (no parameters.transfers) validates the plan only; skipDispatch /
  evidenceOnly verify and record without any bank call
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

# W8-PACS008: durable idempotency for the pain.001 H2H dispatch leg.
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
try:
    from payment_idempotency import (  # noqa: E402
        PaymentGuard,
        record_script_decision,
    )
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]

RUNBOOK_ID = "RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR9500000-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
PLAN_DIR = "standard_bank_intrabank_bw_maiden_zar9500000"
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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


def sanitize_parameters(parameters: Dict[str, Any]) -> Dict[str, Any]:
    sanitized = copy.deepcopy(parameters)
    transfers = sanitized.get("transfers")
    if isinstance(transfers, list):
        clean = []
        for item in transfers:
            if isinstance(item, dict):
                redacted = dict(item)
                acct = str(redacted.get("accountNumber", "")).strip()
                if acct:
                    redacted["accountMasked"] = mask_account(acct)
                    redacted["accountSha256"] = sha256_hex(acct)
                redacted.pop("accountNumber", None)
                clean.append(redacted)
            else:
                clean.append(item)
        sanitized["transfers"] = clean
    if sanitized.get("sourceAccount"):
        src = str(sanitized["sourceAccount"]).strip()
        sanitized["sourceAccountMasked"] = mask_account(src)
        sanitized["sourceAccountSha256"] = sha256_hex(src)
        sanitized.pop("sourceAccount", None)
    return sanitized


def verify_source_account(plan: Dict[str, Any], provided: Any) -> str:
    source = str(provided or "").strip()
    if not source:
        raise RuntimeError("parameters.sourceAccount is required")
    expected_hash = plan["sourceAccount"]["accountSha256"]
    if sha256_hex(source) != expected_hash:
        raise RuntimeError(
            "sourceAccount hash mismatch — refusing to debit an account that is "
            "not the bound treasury account"
        )
    return source


def verify_transfers(
    planned_transfers: List[Dict[str, Any]],
    provided_transfers: Any,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    if not isinstance(provided_transfers, list):
        raise RuntimeError("parameters.transfers must be a JSON array when supplied")
    if len(provided_transfers) != len(planned_transfers):
        raise RuntimeError(
            f"Expected {len(planned_transfers)} transfer(s), received {len(provided_transfers)}"
        )

    verified: List[Dict[str, Any]] = []
    dispatch_legs: List[Dict[str, Any]] = []
    for index, (planned, provided) in enumerate(zip(planned_transfers, provided_transfers), start=1):
        if not isinstance(provided, dict):
            raise RuntimeError(f"Transfer #{index} must be a JSON object")

        account_number = str(provided.get("accountNumber", "")).strip()
        if not account_number:
            raise RuntimeError(f"Transfer #{index} is missing accountNumber")

        if sha256_hex(account_number) != planned["accountSha256"]:
            raise RuntimeError(
                f"Transfer #{index} account hash mismatch for {planned['beneficiaryName']}"
            )

        bound_name = str(provided.get("beneficiaryName", planned["beneficiaryName"]))
        if bound_name != planned["beneficiaryName"]:
            raise RuntimeError(
                f"Transfer #{index} beneficiaryName must be '{planned['beneficiaryName']}'"
            )
        if str(provided.get("amount", planned["amount"])) != str(planned["amount"]):
            raise RuntimeError(
                f"Transfer #{index} amount mismatch. Bound amount is {planned['amount']}"
            )
        if str(provided.get("currency", planned["currency"])) != planned["currency"]:
            raise RuntimeError(
                f"Transfer #{index} currency mismatch. Bound currency is {planned['currency']}"
            )

        verified.append(
            {
                "sequence": index,
                "beneficiaryName": planned["beneficiaryName"],
                "accountMasked": mask_account(account_number),
                "accountSha256": sha256_hex(account_number),
                "amount": planned["amount"],
                "currency": planned["currency"],
                "accountType": planned["accountType"],
                "rail": planned["rail"],
                "paymentType": planned.get("paymentType", "INTRA"),
                "feeBearer": planned["feeBearer"],
                "purpose": planned["purpose"],
                "hashVerified": True,
                "accountBinding": "hash-locked",
            }
        )
        dispatch_legs.append(
            {
                "sequence": index,
                "beneficiaryName": planned["beneficiaryName"],
                "accountNumber": account_number,
                "amount": planned["amount"],
                "currency": planned["currency"],
                "accountType": planned["accountType"],
                "purpose": planned["purpose"],
                "branchCode": planned.get("beneficiaryBranchCode"),
            }
        )

    return verified, dispatch_legs


def dispatch_live(
    *,
    correlation_id: str,
    source_account: str,
    source_vault_id: str,
    value_date: str,
    fee_bearer: str,
    dispatch_legs: List[Dict[str, Any]],
    parameters: Dict[str, Any],
    out_dir: Path,
) -> Dict[str, Any]:
    live = os.getenv("STANDARD_BANK_ISO20022_LIVE", "").strip().lower() in ("1", "true", "yes", "on")
    if not live:
        raise RuntimeError(
            "STANDARD_BANK_ISO20022_LIVE=1 required for live H2H dispatch (fail-closed)."
        )

    # Repo-root helpers live beside Scripts/ in the executor image; the script
    # itself runs from <root>/Scripts, so make the root importable.
    repo_root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
        API_V1,
        api_post,
        warmup_sovereign_api_auth,
    )
    from korenet_infrastructure.sovereign._evidence import seal_phase  # noqa: WPS433

    legs = [
        {
            "sequence": leg["sequence"],
            "beneficiaryName": leg["beneficiaryName"],
            "accountNumber": leg["accountNumber"],
            "amount": str(leg["amount"]),
            "currency": leg["currency"],
            "valueDate": value_date,
            "accountType": leg["accountType"],
            "purpose": leg["purpose"],
            "branchCode": leg.get("branchCode"),
        }
        for leg in dispatch_legs
    ]

    payload = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "sourceAccount": source_account,
        "sourceAccountName": "Kore Collective Pty Ltd",
        "sourceVaultId": source_vault_id,
        "feeBearer": fee_bearer,
        "transfers": legs,
        "waitForAcks": (
            bool_flag(parameters, "waitForAcks", "wait_for_acks")
            if any(k in parameters for k in ("waitForAcks", "wait_for_acks"))
            else True
        ),
        "ackTimeoutSeconds": int(parameters.get("ackTimeoutSeconds", 300)),
        "pollIntervalSeconds": int(parameters.get("pollIntervalSeconds", 5)),
    }

    hmac_key = warmup_sovereign_api_auth()

    # W8-PACS008: durable idempotency on the pain.001 H2H dispatch leg.
    # Claim on the hash-locked instruction identity — per-leg accountSha256
    # (NEVER the raw account number), amount, currency, value date, fee
    # bearer — so a rerun of the same approved batch dedupes while the
    # volatile correlation id and timestamps stay out of the claim. A
    # duplicate is refused (nothing re-sent); an indeterminate prior
    # outcome fails closed for reconciliation, never auto-resubmit.
    _guard = PaymentGuard() if PaymentGuard is not None else None
    _stable_legs = [
        {
            "sequence": leg["sequence"],
            "accountSha256": sha256_hex(str(leg["accountNumber"])),
            "amount": str(leg["amount"]),
            "currency": leg["currency"],
            "accountType": leg["accountType"],
            "purpose": leg["purpose"],
        }
        for leg in dispatch_legs
    ]
    _pid_instruction = {
        "runbookId": RUNBOOK_ID,
        "channel": "STANDARD_BANK_H2H",
        "paymentType": "INTRA",
        "messageFormat": "pain.001",
        "sourceVaultId": source_vault_id,
        "valueDate": value_date,
        "feeBearer": fee_bearer,
        "legs": _stable_legs,
    }
    _pid_digest = sha256_hex(
        json.dumps(_pid_instruction, sort_keys=True, default=str)
    )[:24]
    _pid = f"{RUNBOOK_ID}:H2H:{_pid_digest}"
    if _guard is not None:
        try:
            _claim = _guard.claim(_pid, _pid_instruction, channel="standardbank-h2h-api")
        except Exception as exc:
            raise RuntimeError(f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}") from exc
        if _claim.status == "duplicate":
            raise RuntimeError(
                "ALREADY_DISPATCHED: identical pain.001 H2H batch was "
                "acknowledged on a prior run — refusing duplicate dispatch"
            )
        if _claim.status == "indeterminate":
            raise RuntimeError(
                "IDEMPOTENCY_GUARD IndeterminateSubmission: prior pain.001 "
                "H2H dispatch outcome unknown — reconcile the original "
                "attempt, never auto-resubmit"
            )

    try:
        status, body = api_post(
            f"{API_V1}/standardbank/iso20022/h2h/liquidity-batch",
            payload,
            phase="standardbank-h2h-intrabank-bw-maiden",
            lick_key=hmac_key,
            use_lick=True,
            require_ok=False,
            extra_headers={
                "X-Correlation-Id": correlation_id,
                "X-Runbook-Id": RUNBOOK_ID,
                "X-Dispatch-Channel": "STANDARD_BANK_H2H",
            },
        )
    except Exception as exc:
        if _guard is not None:
            try:
                _guard.finish(
                    _pid, _pid_instruction, "indeterminate",
                    detail=f"{type(exc).__name__}:{exc}",
                )
            except Exception:
                pass
        raise

    success = status < 400 and isinstance(body, dict) and bool(body.get("success"))
    _dedupe_skipped = isinstance(body, dict) and bool(body.get("dedupeSkipped"))
    if _guard is not None:
        try:
            # Definitive 4xx = rejected (safe to retry later); success or a
            # dedupe-skip = acknowledged; timeouts/5xx/transport = ambiguous,
            # recorded indeterminate — never auto-resubmit.
            _outcome = (
                "acknowledged"
                if success
                else "rejected"
                if 400 <= status < 500
                else "indeterminate"
            )
            _guard.finish(
                _pid,
                _pid_instruction,
                _outcome,
                detail=(
                    f"http={status} "
                    f"legs={body.get('completedLegs') if isinstance(body, dict) else '?'}"
                    f"/{body.get('totalLegs') if isinstance(body, dict) else '?'}"
                ),
            )
        except Exception:
            pass
        if success and not _dedupe_skipped and record_script_decision is not None:
            record_script_decision(
                scope=f"{RUNBOOK_ID}:{_pid_digest}",
                decision="accept_for_purpose",
                rule_id="PAIN001_H2H_BATCH_ACK",
                evidence_ref=(
                    f"h2h-ack:{correlation_id}:"
                    f"{body.get('completedLegs') if isinstance(body, dict) else '?'}"
                    f"/{body.get('totalLegs') if isinstance(body, dict) else '?'}-legs"
                ),
                next_authorised_action=(
                    "await bank-issued pain.002/pacs.002 acknowledgement — "
                    "the H2H batch API ack is instruction-acceptance "
                    "evidence only, not settlement"
                ),
                service=RUNBOOK_ID,
            )
    result = {
        "success": success,
        "http_status": status,
        "runbook_id": RUNBOOK_ID,
        "correlation_id": correlation_id,
        "channel": "STANDARD_BANK_H2H",
        "payment_type": "INTRA",
        "api_response": body,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "h2h_batch_dispatch.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    seal_phase(
        hmac_key,
        out_dir,
        "standardbank-h2h-intrabank-dispatch",
        {
            "runbook_id": RUNBOOK_ID,
            "correlation_id": correlation_id,
            "success": success,
            "http_status": status,
            "total_legs": body.get("totalLegs") if isinstance(body, dict) else len(legs),
            "completed_legs": body.get("completedLegs") if isinstance(body, dict) else 0,
            "failed_legs": body.get("failedLegs") if isinstance(body, dict) else 0,
        },
    )

    if not success:
        error = body.get("error") if isinstance(body, dict) else str(body)
        raise RuntimeError(f"Standard Bank H2H intra-bank dispatch failed: {error}")

    return result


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
        raise RuntimeError(f"Required runbook artifacts missing under {repo_evidence_root}")

    runbook_plan = load_json(runbook_plan_path)
    runbook_request = load_json(runbook_request_path)
    planned_transfers = runbook_plan.get("transfers")
    if not isinstance(planned_transfers, list) or len(planned_transfers) != 1:
        raise RuntimeError("runbook_plan.json must contain exactly one transfer leg")

    dry_run = bool_flag(parameters, "dryRun", "dry_run", "validateOnly", "validate_only")
    skip_dispatch = bool_flag(parameters, "skipDispatch", "skip_dispatch", "evidenceOnly", "evidence_only")
    provided_transfers = parameters.get("transfers")

    value_date = str(parameters.get("valueDate", "")).strip()
    if not ISO_DATE.match(value_date):
        raise RuntimeError("parameters.valueDate is required (YYYY-MM-DD, execution value date)")

    fee_bearer = str(parameters.get("feeBearer", runbook_plan.get("feeBearer", "OUR"))).upper()
    if fee_bearer != str(runbook_plan["feeBearer"]).upper():
        raise RuntimeError(f"feeBearer mismatch. Expected {runbook_plan['feeBearer']}")

    dispatch_legs: List[Dict[str, Any]] = []
    if provided_transfers is None:
        if not dry_run:
            raise RuntimeError(
                "Full beneficiary account numbers must be supplied in parameters.transfers unless dryRun=true"
            )
        effective_transfers = [
            {
                "sequence": 1,
                "beneficiaryName": planned_transfers[0]["beneficiaryName"],
                "accountMasked": planned_transfers[0]["accountMasked"],
                "accountSha256": planned_transfers[0]["accountSha256"],
                "amount": planned_transfers[0]["amount"],
                "currency": planned_transfers[0]["currency"],
                "accountType": planned_transfers[0]["accountType"],
                "rail": planned_transfers[0]["rail"],
                "paymentType": planned_transfers[0].get("paymentType", "INTRA"),
                "feeBearer": planned_transfers[0]["feeBearer"],
                "purpose": planned_transfers[0]["purpose"],
                "hashVerified": False,
                "accountBinding": "hash-locked",
            }
        ]
        status = "READY"
        note = (
            "Draft validated against the committed hash-locked plan. Supply "
            "parameters.transfers + sourceAccount for gated live dispatch."
        )
    else:
        superseded = runbook_plan.get("supersedesManualInstruction") or {}
        expected_uetr = superseded.get("uetr", "")
        ack = str(parameters.get("acknowledgeSupersededManualInstruction", "")).strip()
        if expected_uetr and ack != expected_uetr:
            raise RuntimeError(
                "Live dispatch requires parameters.acknowledgeSupersededManualInstruction "
                f"set to '{expected_uetr}' — affirming the pending manual-placement "
                "instruction for this leg is superseded and MUST NOT also be placed "
                "(double-pay guard)."
            )

        source_account = verify_source_account(runbook_plan, parameters.get("sourceAccount"))
        effective_transfers, dispatch_legs = verify_transfers(planned_transfers, provided_transfers)
        status = "SUBMITTED"
        note = (
            "Execution accepted. Hash-verified intra-bank leg submitted for Standard Bank "
            "H2H pain.001 dispatch. Raw account numbers intentionally not persisted."
        )

    total_amount = str(runbook_plan["totals"]["amount"])
    exec_seed = f"{RUNBOOK_ID}|{correlation_id}|{total_amount}|{len(effective_transfers)}"
    exec_id = hashlib.sha256(exec_seed.encode("utf-8")).hexdigest()[:16].upper()
    execution_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    out_dir = writable_root / PLAN_DIR / "executions" / f"exec_{execution_stamp}_{exec_id}"
    out_dir.mkdir(parents=True, exist_ok=True)

    h2h_dispatch_result: Dict[str, Any] | None = None
    if status == "SUBMITTED" and not skip_dispatch:
        h2h_dispatch_result = dispatch_live(
            correlation_id=correlation_id,
            source_account=source_account,
            source_vault_id=str(runbook_plan.get("sourceVaultId", "")),
            value_date=value_date,
            fee_bearer=fee_bearer,
            dispatch_legs=dispatch_legs,
            parameters=parameters,
            out_dir=out_dir,
        )
        status = "DISPATCHED"
        api_resp = h2h_dispatch_result.get("api_response") or {}
        note = (
            f"Standard Bank H2H intra-bank dispatch: "
            f"{api_resp.get('completedLegs', '?')}/{api_resp.get('totalLegs', '?')} "
            f"legs complete. Bank acknowledgement (pain.002/pacs.002) is the only "
            f"authoritative outcome."
        )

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
        "supersedesManualInstruction": runbook_plan.get("supersedesManualInstruction"),
        "transfers": effective_transfers,
        "parameters": sanitized_parameters,
        "note": note,
        "h2hDispatch": h2h_dispatch_result,
        "auditTrail": [
            {
                "timestamp": now_utc_iso(),
                "action": status,
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "outcome": status,
                "detail": f"Runbook {status.lower()} under execId {exec_id}",
            }
        ],
    }

    summary_file = out_dir / "execution_summary.json"
    summary_file.write_text(json.dumps(execution_summary, indent=2), encoding="utf-8")

    print(json.dumps({
        "success": True,
        "correlationId": correlation_id,
        "execId": exec_id,
        "runbookId": RUNBOOK_ID,
        "risk": "CRITICAL",
        "status": status,
        "timestamp": now_utc_iso(),
        "totals": runbook_plan["totals"],
        "parameters": sanitized_parameters,
        "scriptResult": {
            "evidenceDir": str(out_dir),
            "summaryFile": str(summary_file),
            "h2hDispatch": h2h_dispatch_result,
        },
        "note": note,
        "auditTrail": execution_summary["auditTrail"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(
            "[execute_standard_bank_intrabank_bw_maiden_zar9500000_001] "
            f"{exc}",
            file=sys.stderr,
        )
        raise SystemExit(1)
