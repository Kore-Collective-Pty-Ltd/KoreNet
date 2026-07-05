#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Execute live salary disbursement with CEO/CFO quorum approvals."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (  # noqa: E402
    EmergencyPayrollOrchestrator,
)
from korenet_infrastructure.sovereign.emergency_payroll_preflight import (  # noqa: E402
    preflight_errors_json,
    run_emergency_payroll_preflight,
)
from korenet_infrastructure.sovereign.payroll_funding_attestation import (  # noqa: E402
    attest_payroll_funding,
    verify_payroll_funding_attestation,
)
from korenet_infrastructure.sovereign.payroll_quorum_approval import (  # noqa: E402
    build_quorum_approvals,
    load_dotenv,
    record_payroll_quorum_approvals,
    to_human_approvals,
)
from korenet_infrastructure.sovereign.vault_pairing_resolver import (  # noqa: E402
    resolve_all_vault_pairings,
)

ARTIFACTS = REPO / "artifacts" / "emergency_payroll"
DEFAULT_PRIOR = "EPR-RB-20260607211128-BCB3D24B"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_lick_key() -> None:
    if os.environ.get("LICK_HMAC_KEY"):
        return
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure
    import base64

    os.environ["LICK_HMAC_KEY"] = base64.b64encode(fetch_lick_hmac_key_from_azure()).decode("ascii")


def _bootstrap_secrets() -> dict:
    try:
        scripts = REPO / "Scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))
        from load_pnr_env_from_koreconfigsa import load_pnr_env_from_koreconfigsa

        status = load_pnr_env_from_koreconfigsa()
        return {"status": "OK", "detail": status}
    except Exception as exc:
        return {"status": "WARN", "detail": str(exc)}


def _ensure_crm_auth() -> tuple[bool, str]:
    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        EmergencyPayrollCrmClient,
        resolve_crm_service_key,
        warmup_crm_payroll_auth,
    )

    def _probe() -> bool:
        client = EmergencyPayrollCrmClient(dict(os.environ))
        ok, _, _ = client._http_get(
            "/api/payroll?status=ACTIVE&limit=1&page=1",
            base=client.payroll_api_base(),
        )
        return ok

    warmup_crm_payroll_auth()
    if _probe():
        return True, resolve_crm_service_key()

    for key in ("CRM_API_KEY", "PAYROLL_CRM_API_KEY", "KORENET_SERVICE_SECRET", "CRM-API-KEY"):
        os.environ.pop(key, None)
    os.environ.pop("PAYROLL_CRM_SKIP_KUBECTL", None)
    key = warmup_crm_payroll_auth()
    if key and _probe():
        return True, key
    return False, key or ""


def execute_quorum_live_disbursement(
    *,
    correlation_id: str,
    prior_runbook: str,
    rerun_new: bool,
    rerun_pending: bool,
) -> dict:
    load_dotenv()
    secrets = _bootstrap_secrets()
    _resolve_lick_key()
    if not os.environ.get("LICK_HMAC_KEY") and os.environ.get("KORE_LICK_HMAC_KEY"):
        os.environ["LICK_HMAC_KEY"] = os.environ["KORE_LICK_HMAC_KEY"]

    crm_ok, _crm_key = _ensure_crm_auth()
    if not crm_ok:
        return {
            "ok": False,
            "correlationId": correlation_id,
            "runbookId": "execute-payroll-quorum-live-disbursement-v1",
            "executedAt": _utcnow(),
            "blockedReason": "CRM payroll auth failed after Key Vault and kubectl fallback",
            "secretsBootstrap": secrets,
        }

    os.environ.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(REPO / "evidence" / "customer-visible-go-live"))
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")
    os.environ.setdefault("PAYROLL_ROSTER_SOURCE", "crm")
    os.environ.setdefault("KIP_SKIP_LIVE_HANDSHAKE", "1")
    os.environ.setdefault("STANDBANK_VAULT_STATE", "PROVISIONED")
    os.environ.setdefault("PAYROLL_REQUIRE_LIVE_API", "1")
    os.environ.setdefault("PAYROLL_DRY_RUN", "0")
    os.environ.setdefault("PAYROLL_PARALLEL_TIER", "PARALLEL_250")

    if not os.environ.get("PAYROLL_VAULT_PAIRINGS_RESOLVED", "").strip().lower() in ("1", "true", "yes"):
        pairing_report = resolve_all_vault_pairings(
            correlation_id=f"{correlation_id}-vault-pairings",
            env=dict(os.environ),
            skip_api=False,
        )
        if not pairing_report.ok:
            return {
                "ok": False,
                "correlationId": correlation_id,
                "runbookId": "execute-payroll-quorum-live-disbursement-v1",
                "executedAt": _utcnow(),
                "blockedReason": "Vault pairings not resolved",
                "vaultPairingFailures": pairing_report.failures,
                "vaultPairingEvidence": pairing_report.evidence_pack_dir,
            }
        os.environ["PAYROLL_VAULT_PAIRINGS_RESOLVED"] = "1"
        os.environ["PAYROLL_VAULT_PAIRING_RESOLUTION_ID"] = pairing_report.correlation_id

    funding_ok, funding_errors = verify_payroll_funding_attestation()
    if not funding_ok:
        funding = attest_payroll_funding(correlation_id=f"{correlation_id}-funding", update_env=True)
        funding_ok = funding.ok
        funding_errors = funding.failures

    quorum = record_payroll_quorum_approvals(correlation_id=f"{correlation_id}-quorum")

    preflight_ok, preflight_errors = run_emergency_payroll_preflight(os.environ, require_corridor_ack=True)
    if not preflight_ok:
        return {
            "ok": False,
            "correlationId": correlation_id,
            "runbookId": "execute-payroll-quorum-live-disbursement-v1",
            "executedAt": _utcnow(),
            "fundingOk": funding_ok,
            "fundingErrors": funding_errors,
            "quorum": quorum,
            "preflightErrors": preflight_errors,
        }

    if prior_runbook:
        os.environ["PAYROLL_SETTLED_BASELINE_RUNBOOK"] = prior_runbook
    if rerun_new or rerun_pending:
        os.environ["PAYROLL_RERUN_PENDING_ONLY"] = "1"

    approvals = to_human_approvals(build_quorum_approvals())
    orchestrator = EmergencyPayrollOrchestrator(env=dict(os.environ))
    funds = os.environ.get("PAYROLL_VAULT_BALANCE_ZAR")
    payroll_funds = float(funds) if funds else None

    result = orchestrator.execute(
        approvals=approvals,
        payroll_funds_zar=payroll_funds,
    )

    summary = {
        "ok": result.execution_status == "READY",
        "correlationId": correlation_id,
        "runbookId": "execute-payroll-quorum-live-disbursement-v1",
        "executedAt": _utcnow(),
        "fundingOk": funding_ok,
        "quorum": {
            "evidencePath": quorum.get("evidencePath"),
            "quorumSatisfied": quorum.get("quorumSatisfied"),
            "approvals": quorum.get("approvals"),
        },
        "eprRunbookId": result.runbook_id,
        "executionStatus": result.execution_status,
        "blockedReason": result.blocked_reason,
        "kipSessionId": result.kip_session_id,
        "standardBankVaultStatus": result.standard_bank_vault_status,
        "korechainAnchor": result.korechain_anchor,
        "phasesCompleted": result.phases_completed,
        "waypointsCompleted": result.waypoints_completed,
        "eftBatchReference": result.eft_batch_reference,
        "mt199Reference": result.mt199_reference,
        "pasaBatchReference": result.pasa_batch_reference,
        "swiftMxBatchReference": result.swift_mx_batch_reference,
        "crmEmployeesSynced": result.crm_employees_synced,
        "employeePayments": [
            {
                "beneficiaryId": p.beneficiary_id,
                "amount": p.amount,
                "currency": p.currency,
                "status": p.status,
                "rail": p.rail,
                "bankAck": p.bank_ack,
            }
            for p in result.employee_payments
        ],
        "evidencePack": result.evidence_pack_dir,
    }

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    out_path = ARTIFACTS / "quorum-live-disbursement-latest.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    sealed = REPO / "evidence" / "payroll-quorum-live-disbursement" / f"disbursement-{correlation_id}.json"
    sealed.parent.mkdir(parents=True, exist_ok=True)
    sealed.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    summary["artifactPath"] = str(out_path)
    summary["evidencePath"] = str(sealed)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="execute-payroll-quorum-live-disbursement-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--prior-runbook", default=os.getenv("PAYROLL_SETTLED_BASELINE_RUNBOOK", DEFAULT_PRIOR))
    parser.add_argument("--rerun-new", action="store_true", default=True)
    parser.add_argument("--rerun-all-pending", action="store_true")
    args = parser.parse_args()

    report = execute_quorum_live_disbursement(
        correlation_id=args.correlation_id,
        prior_runbook=args.prior_runbook,
        rerun_new=args.rerun_new and not args.rerun_all_pending,
        rerun_pending=args.rerun_all_pending or args.rerun_new,
    )
    print(json.dumps(report, indent=2))
    if report.get("preflightErrors"):
        print(preflight_errors_json(report["preflightErrors"]), file=sys.stderr)
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
