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
FINAL_RUN_ID = "RB-EMERGENCY-PAYRUN-FINAL-001"
MORGAN_PATTERN = re.compile(r"^RB-EMERGENCY-PAYROLL-MORGAN_US_CA-\d{14}$")
ZA_STANDARD_PATTERN = re.compile(r"^RB-EMERGENCY-PAYROLL-ZA_STANDARD-\d{14}$")

# Canonical KoreID and card-backed payroll debit rules live in the CRM policy
# module, so this dispatcher never defines a second identity or funding rule.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "crm-portal"))
from payroll_card_vault_policy import (  # noqa: E402
    normalize_employee_kore_id,
    resolve_payroll_source_account,
)

REQUIRED_TREATY_GATEWAYS = ("eternal-gateway", "sovereign-gateway", "fastpass")
PAYROLL_TEMPLATE_NAME = "Payslip_Template.docx"
PAYRUN_ORCHESTRATOR = "bob-the-builder"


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
    if runbook_id == FINAL_RUN_ID:
        return "EMERGENCY_PAYRUN_FINAL"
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


def _load_trial_roster() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    fixture = os.getenv("PAYROLL_TRIAL_ROSTER_FILE", "").strip()
    if fixture:
        path = Path(fixture)
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("all_employees") or data.get("employees") or []
        return list(rows), {"source": "explicit_trial_fixture", "path": str(path)}

    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        EmergencyPayrollCrmClient,
        warmup_crm_payroll_auth,
    )

    warmup_crm_payroll_auth()
    result = EmergencyPayrollCrmClient().fetch_payroll_roster_from_crm(
        status=os.getenv("PAYROLL_CRM_STATUS", "ACTIVE"),
        payable_only=False,
    )
    return list(result.get("all_employees") or []), dict(result.get("meta") or {})


def _canonical_koreid(employee: dict[str, Any]) -> str:
    for key in ("canonicalKoreId", "canonical_kore_id", "koreId", "kore_id"):
        value = str(employee.get(key) or "").strip()
        if value:
            return value
    return ""


def _koreid_valid(kore_id: str) -> bool:
    try:
        normalize_employee_kore_id(kore_id)
    except ValueError:
        return False
    return True


def _registration_present(employee: dict[str, Any], *keys: str) -> bool:
    for key in keys:
        value = employee.get(key)
        if isinstance(value, dict):
            if str(value.get("status") or "").upper() in {
                "REGISTERED",
                "ACTIVE",
                "ENROLLED",
            }:
                return True
            continue
        if isinstance(value, bool):
            if value:
                return True
            continue
        if str(value or "").strip():
            return True
    return False


def _identity_gate(roster: list[dict[str, Any]]) -> dict[str, Any]:
    """Phase zero over the WHOLE roster: KoreID, passport, biometrics, eSIM, treaties."""
    gaps: dict[str, list[str]] = {
        "canonicalKoreId": [],
        "passport": [],
        "biometrics": [],
        "esim": [],
        **{f"treaty:{gateway}": [] for gateway in REQUIRED_TREATY_GATEWAYS},
    }
    for row in roster:
        employee_id = (
            str(
                row.get("beneficiaryId")
                or row.get("employeeId")
                or row.get("employee_id")
                or ""
            ).strip()
            or "UNKNOWN"
        )
        if not _koreid_valid(_canonical_koreid(row)):
            gaps["canonicalKoreId"].append(employee_id)
        if not _registration_present(
            row, "passport", "enterprisePassport", "passport_number"
        ):
            gaps["passport"].append(employee_id)
        if not _registration_present(
            row, "biometrics", "biometricEnrolment", "biometric_status"
        ):
            gaps["biometrics"].append(employee_id)
        if not _registration_present(row, "esim", "esimProfile", "esim_status"):
            gaps["esim"].append(employee_id)
        raw = row.get("treatyRegistrations") or row.get("treaty_registrations") or {}
        registrations = raw if isinstance(raw, dict) else {}
        for gateway in REQUIRED_TREATY_GATEWAYS:
            if str(registrations.get(gateway, "")).strip().upper() != "REGISTERED":
                gaps[f"treaty:{gateway}"].append(employee_id)

    return {
        "rosterCount": len(roster),
        "compliant": not any(gaps.values()),
        "gapCounts": {key: len(ids) for key, ids in gaps.items()},
        "gapEmployeeIds": {key: sorted(ids)[:50] for key, ids in gaps.items() if ids},
        "note": (
            "Registration evidence is read from CRM only; this trial never issues a KoreID, "
            "passport, biometric enrolment, eSIM, or treaty registration."
        ),
    }


def _funding_source(parameters: Dict[str, Any]) -> dict[str, Any]:
    """Payroll debit must originate from the card-backed vault."""
    raw = parameters.get("cardsVault")
    vault = raw if isinstance(raw, dict) else {}
    account = resolve_payroll_source_account(
        str(parameters.get("currency") or "ZAR"),
        vault or None,
        usd_fallback="",
        default_fallback="",
        is_ssi_ref=lambda ref: ref.upper().startswith("KORE-STD-SETTLEMENT"),
    )
    return {
        "required": "CARDS_VAULT",
        "vaultId": str(vault.get("vault_id") or "").strip(),
        "resolvedSource": account,
        "resolved": bool(account),
        "masterSynced": bool(parameters.get("vaultMasterSynced")),
        "pairedAndMirrored": bool(parameters.get("vaultPairingsResolved")),
    }


def _redacted_employee(employee: dict[str, Any]) -> dict[str, Any]:
    employee_id = str(
        employee.get("beneficiaryId")
        or employee.get("employeeId")
        or employee.get("employee_id")
        or ""
    ).strip()
    koreid = _canonical_koreid(employee)
    return {
        "employeeId": employee_id,
        "employeeNumber": str(
            employee.get("employeeNumber")
            or employee.get("employee_number")
            or employee.get("empno")
            or employee_id
        ).strip(),
        "canonicalKoreId": koreid,
        "canonicalKoreIdValid": _koreid_valid(koreid),
        "currency": str(employee.get("currency") or "").upper(),
        "amountPresent": float(employee.get("amount") or 0) > 0,
        "emailPresent": bool(employee.get("email")),
        "accountPresent": bool(
            employee.get("destinationAccountNumber")
            or employee.get("account_number")
            or employee.get("localAccountNumber")
        ),
        "bicPresent": bool(employee.get("bic") or employee.get("swift_bic")),
    }


def _final_trial_plan(
    *,
    repo_root: Path,
    writable_root: Path,
    runbook_id: str,
    correlation_id: str,
    parameters: Dict[str, Any],
) -> dict[str, Any]:
    if parameters.get("trialRun") is not True:
        raise RuntimeError(
            "Emergency Payrun Final is trial-only until trialRun=true is supplied"
        )
    if parameters.get("execute") is True:
        raise RuntimeError(
            "Emergency Payrun Final live execution is not implemented; refusing execute=true"
        )

    employee_ids = parameters.get("employeeIds") or ["EMP-001"]
    if employee_ids != ["EMP-001"]:
        raise RuntimeError(
            "Initial Emergency Payrun Final trial is restricted to EMP-001"
        )

    route = str(parameters.get("paymentRoute") or "CHOICE_REQUIRED").strip().upper()
    if route not in {"CHOICE_REQUIRED", "KOREID", "ACCOUNT"}:
        raise RuntimeError("paymentRoute must be CHOICE_REQUIRED, KOREID, or ACCOUNT")

    roster, crm_meta = _load_trial_roster()
    roster_digest = hashlib.sha256(
        json.dumps(roster, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    trial_rows = [
        row
        for row in roster
        if str(
            row.get("beneficiaryId")
            or row.get("employeeId")
            or row.get("employee_id")
            or ""
        ).strip()
        == "EMP-001"
    ]
    if len(trial_rows) != 1:
        raise RuntimeError(
            f"CRM roster must contain exactly one EMP-001 row; found {len(trial_rows)}"
        )

    employee = _redacted_employee(trial_rows[0])
    identity = _identity_gate(roster)
    funding = _funding_source(parameters)
    template_path = Path(
        str(
            parameters.get("payrollTemplatePath")
            or os.getenv("PAYROLL_TEMPLATE_PATH")
            or ""
        ).strip()
        or repo_root / PAYROLL_TEMPLATE_NAME
    )
    topology_ready = bool(parameters.get("topologyHydrationEvidence"))
    pathways_clear = bool(parameters.get("pathwaysClear"))

    blockers: list[str] = []
    if not topology_ready:
        blockers.append(
            "Topology orchestrator + hydration evidence is required up front"
        )
    if not pathways_clear:
        blockers.append("Pathways are not confirmed clear")
    if not identity["compliant"]:
        blockers.append(
            "Roster identity gate failed (KoreID/passport/biometrics/eSIM/treaty registrations)"
        )
    if not funding["resolved"]:
        blockers.append("Payroll funding source must resolve to the cards vault")
    if not funding["masterSynced"]:
        blockers.append("Cards vault is not confirmed synced with master")
    if not funding["pairedAndMirrored"]:
        blockers.append("Vaults are not confirmed paired and mirrored")
    if not employee["canonicalKoreIdValid"]:
        blockers.append("EMP-001 canonical KoreID missing or invalid")
    if employee["employeeNumber"] != "EMP-001":
        blockers.append(
            "EMP-001 employee number is not the approved display employee number"
        )
    if not employee["amountPresent"]:
        blockers.append("EMP-001 salary amount missing or zero")
    if route == "ACCOUNT" and not employee["accountPresent"]:
        blockers.append("EMP-001 destination account missing for ACCOUNT route")
    if route == "ACCOUNT" and not employee["bicPresent"]:
        blockers.append("EMP-001 beneficiary BIC missing for ACCOUNT route")

    if not template_path.is_file():
        blockers.append(f"KoreNet payroll template not found at {template_path}")
    if not str(parameters.get("bopCode") or "").strip():
        blockers.append("Approved BOP code is required")
    if not str(parameters.get("purposeCode") or "").strip():
        blockers.append("Approved salary purpose code is required")
    if not str(parameters.get("emp201Prn") or "").strip():
        blockers.append("EMP201 payment reference number is required")
    if not parameters.get("employmentContractRegistrationEvidence"):
        blockers.append(
            "Department of Employment and Labour contract registration evidence is required"
        )

    phases = [
        {
            "name": "topology_orchestrator_and_hydration",
            "status": "READY" if topology_ready and pathways_clear else "BLOCKED",
            "order": "UP_FRONT",
            "pathwaysClear": pathways_clear,
        },
        {"name": "crm_sync_and_full_roster", "status": "READY", "mutates": False},
        {
            "name": "roster_identity_and_treaty_registration",
            "status": "READY" if identity["compliant"] else "BLOCKED",
            "requires": [
                "canonicalKoreId",
                "passport",
                "biometrics",
                "esim",
                *REQUIRED_TREATY_GATEWAYS,
            ],
            "scope": "ALL_EMPLOYEES",
        },
        {
            "name": "cards_vault_funding_and_vault_mirror",
            "status": (
                "READY"
                if funding["resolved"]
                and funding["masterSynced"]
                and funding["pairedAndMirrored"]
                else "BLOCKED"
            ),
            "fundingSource": "CARDS_VAULT",
        },
        {
            "name": "canonical_koreid_and_empno",
            "status": "BLOCKED" if not employee["canonicalKoreIdValid"] else "READY",
            "mutates": False,
        },
        {
            "name": "route_choice",
            "status": "CHOICE_REQUIRED" if route == "CHOICE_REQUIRED" else "READY",
            "choices": ["KOREID", "ACCOUNT"],
        },
        {
            "name": "emp201_sars_uif_sdl",
            "status": "PLANNED",
            "runbook": "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1",
        },
        {"name": "employment_contract_registration", "status": "EVIDENCE_REQUIRED"},
        {
            "name": "payslip_bordereaux_paypack_recon",
            "status": "BLOCKED" if not template_path.is_file() else "PLANNED",
            "payPackVersion": "7.7.7",
            "template": PAYROLL_TEMPLATE_NAME,
        },
        {
            "name": "account_iso20022_lane",
            "status": (
                "PLANNED" if route in {"ACCOUNT", "CHOICE_REQUIRED"} else "NOT_SELECTED"
            ),
            "corridor": "STANDARD_BANK",
            "preflight": [
                "corridor_clear",
                "payment_method_clear",
                "iso20022_rail_clear",
            ],
            "sequence": [
                "declare_sovereign_salary_with_payslip",
                "pain.001.001.09",
                "pain.002_bank_ack",
                "pacs.008.001.08",
                "pacs.002_bank_status",
                "pacs.028_status_request",
                "camt_ingestion_and_reconciliation",
            ],
            "fallback": "SAMOS only through a separately approved bank runbook",
            "identifierRequirements": [
                "persistent_searchable_TRN",
                "RFC4122_UETR",
                "bank_registered_references",
            ],
        },
        {
            "name": "koreid_card_lane",
            "status": (
                "PLANNED" if route in {"KOREID", "CHOICE_REQUIRED"} else "NOT_SELECTED"
            ),
            "endpoint": "https://banking.korenet.cloud",
            "destination": "canonical KoreID/card",
        },
        {
            "name": "deliver_employee_and_operator_packs",
            "status": "PLANNED",
            "recipients": ["employee", "bryan@korenet.cloud"],
        },
        {
            "name": "final_payrun_reconciliation",
            "status": "PLANNED",
            "recipients": ["bryan@korenet.cloud", "buddy@korenet.cloud"],
        },
        {"name": "sentinel_krpt_monitoring", "status": "PLANNED", "escalation": True},
        {
            "name": "close_out_payrun_record_audit_trail_then_crm_resync",
            "status": "PLANNED",
            "order": "ON_CONCLUSION",
            "sequence": ["add_payroll_run", "write_audit_trail", "resync_crm"],
        },
    ]

    exec_seed = f"{runbook_id}|{correlation_id}|{roster_digest}|{route}"
    exec_id = hashlib.sha256(exec_seed.encode("utf-8")).hexdigest()[:16].upper()
    output_dir = (
        writable_root / "emergency_payroll_dispatch" / runbook_id / f"trial_{exec_id}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    result = {
        "success": not blockers and route != "CHOICE_REQUIRED",
        "status": (
            "TRIAL_READY"
            if not blockers and route != "CHOICE_REQUIRED"
            else "TRIAL_BLOCKED"
        ),
        "executionStatus": "NOT_EXECUTED",
        "instructionStatus": "NOT_SUBMITTED",
        "bankInstructionSent": False,
        "paymentOrSettlementTriggered": False,
        "statutoryPaymentTriggered": False,
        "runbookId": runbook_id,
        "runbookType": "EMERGENCY_PAYRUN_FINAL",
        "correlationId": correlation_id,
        "execId": exec_id,
        "timestamp": now_utc_iso(),
        "trialEmployeeIds": ["EMP-001"],
        "paymentRoute": route,
        "orchestrator": PAYRUN_ORCHESTRATOR,
        "identityGate": identity,
        "fundingSource": funding,
        "payrollTemplate": {
            "name": PAYROLL_TEMPLATE_NAME,
            "path": str(template_path),
            "present": template_path.is_file(),
        },
        "crmRoster": {
            "source": crm_meta.get("source") or "crm.korenet.cloud",
            "total": len(roster),
            "sha256": roster_digest,
            "crmMeta": crm_meta,
        },
        "employee": employee,
        "messageNormalization": {
            "requested": "pacs.008.009",
            "supported": "pacs.008.001.08",
            "note": "No message is legally compliant merely because XML was generated; schema, scheme, bank, BOP, purpose, mandate, and approval validation remain mandatory.",
        },
        "phases": phases,
        "blockers": blockers
        + (["paymentRoute choice is required"] if route == "CHOICE_REQUIRED" else []),
    }
    summary_file = output_dir / "trial_plan.json"
    summary_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["scriptResult"] = {
        "evidenceDir": str(output_dir),
        "summaryFile": str(summary_file),
    }
    return result


def main() -> int:
    repo_root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))
    writable_root = Path(
        os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR", "/tmp/sovereign_evidence")
    )

    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    runbook_id = os.getenv("KORENET_RUNBOOK_ID", "")
    confirmation_phrase = os.getenv("KORENET_CONFIRMATION_PHRASE", "")
    parameters = normalize_parameters(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))

    if not runbook_id:
        raise RuntimeError("KORENET_RUNBOOK_ID is required")

    runbook_type = classify_runbook(runbook_id)

    if confirmation_phrase != expected_confirmation(runbook_id):
        raise RuntimeError(
            "Confirmation phrase mismatch in emergency payroll dispatcher"
        )

    if runbook_type == "EMERGENCY_PAYRUN_FINAL":
        result = _final_trial_plan(
            repo_root=repo_root,
            writable_root=writable_root,
            runbook_id=runbook_id,
            correlation_id=correlation_id,
            parameters=parameters,
        )
        print(json.dumps(result, indent=2))
        return 3 if result["status"] == "TRIAL_READY" else 2

    raise RuntimeError(
        "No downstream payroll settlement adapter is bound to this dispatcher. "
        "Refusing to report SUBMITTED or ACCEPTED_DISPATCHED without a real payroll, "
        "bank, statutory-remittance, payslip, and evidence-pack execution path."
    )

    exec_seed = (
        f"{runbook_id}|{correlation_id}|{json.dumps(parameters, sort_keys=True)}"
    )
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
