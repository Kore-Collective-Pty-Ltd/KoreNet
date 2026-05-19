#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Execute emergency payroll sovereign orchestration (fail-closed).

Runs automated dispatch/settlement/reconcile/audit by default (no operator handover).
Use --require-operator-handover to halt before bank submission. Generates audit trail,
text/PDF payslips, payment proof pack, and KoreChain anchor via KIP PROOF_OF_TRUTH.

Usage:
  set LICK_HMAC_KEY=<hex>
  set PAYROLL_VAULT_BALANCE_ZAR=1000000
  set KORELEDGER_BALANCE_ZAR=1000000
  set KIP_SKIP_LIVE_HANDSHAKE=1

  python Scripts/execute_emergency_payroll_sovereign_orchestration.py \\
    --ceo-approval --cfo-approval

  # Readiness only (no quorum):
  python Scripts/execute_emergency_payroll_sovereign_orchestration.py --readiness-only
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

# Stub sovereign package so heavy __init__.py (fastapi/eventbus) is not loaded
import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (  # noqa: E402
    CFO_AUTHORITY,
    CEO_AUTHORITY,
    EmergencyPayrollOrchestrator,
    HumanApproval,
    REQUIRED_APPROVAL_STATEMENT,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    parser = argparse.ArgumentParser(description="Emergency payroll sovereign orchestration")
    parser.add_argument(
        "--roster",
        default=str(REPO / "artifacts" / "emergency_payroll" / "roster-proceed.json"),
        help="Roster JSON path (ignored when PAYROLL_ROSTER_SOURCE=crm)",
    )
    parser.add_argument(
        "--roster-source",
        choices=("crm", "file"),
        default="",
        help="crm = load ACTIVE employees from crm.korenet.cloud Payroll module",
    )
    parser.add_argument("--readiness-only", action="store_true", help="KIP + vault probe without quorum")
    parser.add_argument("--ceo-approval", action="store_true", help="Simulate CEO quorum signature")
    parser.add_argument("--cfo-approval", action="store_true", help="Simulate CFO quorum signature")
    parser.add_argument("--emergency-override", action="store_true")
    parser.add_argument("--override-justification", default="")
    parser.add_argument("--payroll-funds-zar", type=float, default=None)
    parser.add_argument("--output-json", default="", help="Write full result JSON to path")
    parser.add_argument(
        "--require-operator-handover",
        action="store_true",
        help="Halt before dispatch for manual bank ops handover",
    )
    args = parser.parse_args()

    if not os.environ.get("LICK_HMAC_KEY"):
        os.environ.setdefault("LICK_HMAC_KEY", "0x" + "ab" * 32)
        print(
            "NOTE: LICK_HMAC_KEY not set - using dev-only key for evidence sealing",
            file=sys.stderr,
        )

    os.environ.setdefault("KIP_SKIP_LIVE_HANDSHAKE", "1")
    os.environ.setdefault("STANDBANK_VAULT_STATE", "PENDING_BANK_PROVISION")
    os.environ.setdefault("PAYROLL_OPERATOR_HANDOVER_REQUIRED", "0")
    os.environ.setdefault("PAYROLL_AUTO_COMPLETE", "1")
    os.environ.setdefault("PAYROLL_PARALLEL_TIER", "PARALLEL_40")
    os.environ.setdefault("PAYROLL_REQUIRE_CRM", "1")
    os.environ.setdefault("CRM_PAYROLL_API_BASE", "https://crm.korenet.cloud")
    if not os.environ.get("PAYROLL_ROSTER_SOURCE"):
        os.environ.setdefault("PAYROLL_ROSTER_SOURCE", "crm")
    if args.roster_source:
        os.environ["PAYROLL_ROSTER_SOURCE"] = args.roster_source
    os.environ.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )

    approvals: list[HumanApproval] = []
    if args.ceo_approval:
        approvals.append(
            HumanApproval(
                authority_ref=CEO_AUTHORITY,
                approval_statement=REQUIRED_APPROVAL_STATEMENT,
                approved_at_utc=_utc_now(),
            )
        )
    if args.cfo_approval:
        approvals.append(
            HumanApproval(
                authority_ref=CFO_AUTHORITY,
                approval_statement=REQUIRED_APPROVAL_STATEMENT,
                approved_at_utc=_utc_now(),
            )
        )

    orchestrator = EmergencyPayrollOrchestrator(roster_path=args.roster)
    funds = args.payroll_funds_zar
    if funds is None:
        vb = os.environ.get("PAYROLL_VAULT_BALANCE_ZAR", "").strip()
        funds = float(vb) if vb else None

    if args.readiness_only:
        approvals = []

    if args.require_operator_handover:
        os.environ["PAYROLL_OPERATOR_HANDOVER_REQUIRED"] = "1"

    result = orchestrator.execute(
        approvals=approvals,
        emergency_override=args.emergency_override,
        override_justification=args.override_justification,
        payroll_funds_zar=funds,
        require_operator_handover=args.require_operator_handover,
    )

    out = {
        "1_execution_status": result.execution_status,
        "2_vault_pairing_chain": result.vault_pairing_chain,
        "3_standard_bank_vault_status": result.standard_bank_vault_status,
        "4_employee_payment_summary": [
            {
                "beneficiary_id": p.beneficiary_id,
                "amount": p.amount,
                "currency": p.currency,
                "status": p.status,
                "rail": p.rail,
            }
            for p in result.employee_payments
        ],
        "5_evidence_pack": result.evidence_pack_dir,
        "6_runbook_id": result.runbook_id,
        "6_audit_reference": result.audit_reference,
        "blocked_reason": result.blocked_reason,
        "kip_session_id": result.kip_session_id,
        "korechain_anchor": result.korechain_anchor,
        "phases_completed": result.phases_completed,
        "waypoints_completed": result.waypoints_completed,
        "human_bank_submission_required": result.human_bank_submission_required,
        "eft_batch_reference": result.eft_batch_reference,
        "mt199_reference": result.mt199_reference,
        "parallel_tier": result.parallel_tier,
        "parallel_batch_id": result.parallel_batch_id,
        "crm_case_id": result.crm_case_id,
        "crm_employees_synced": result.crm_employees_synced,
        "crm_payroll_total": result.crm_payroll_total,
        "crm_roster_source": result.crm_roster_source,
        "pasa_batch_reference": result.pasa_batch_reference,
        "swift_mx_batch_reference": result.swift_mx_batch_reference,
    }

    print(json.dumps(out, indent=2))

    if args.output_json:
        Path(args.output_json).write_text(json.dumps(out, indent=2), encoding="utf-8")

    return 0 if result.execution_status == "READY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
