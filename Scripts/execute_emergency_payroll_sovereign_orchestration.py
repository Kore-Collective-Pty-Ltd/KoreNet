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
  rem Corridor-level ACK (Standard Bank SBZAZAJJ channel, before DISPATCH):
  set PAYROLL_CORRIDOR_BANK_ACK=MT199-ACK-...   # bank channel confirms hub prefund / MT199
  set PAYROLL_CORRIDOR_BANK_ACK_BY=The Operator Ops
  set PAYROLL_CORRIDOR_BANK_ACK_CHANNEL=standard-bank-zar
  rem Or record into evidence: python Scripts/record_corridor_bank_channel_ack.py <runbook> ...
  rem Per-payment EFT/SWIFT ACK (separate gate during dispatch):
  set PAYROLL_REQUIRE_PAYMENT_BANK_ACK=1

  python Scripts/execute_emergency_payroll_sovereign_orchestration.py \\
    --ceo-approval --cfo-approval

  # Readiness only (no quorum, fail-closed probe — safe partial run):
  python Scripts/execute_emergency_payroll_sovereign_orchestration.py --readiness-only

  # Parallel tier 250 (default whole-run; override with env or CLI):
  set PAYROLL_PARALLEL_TIER=PARALLEL_250
  set PAYROLL_PARALLEL_CONCURRENCY=250
  python Scripts/execute_emergency_payroll_sovereign_orchestration.py --readiness-only --parallel-tier PARALLEL_250

  # Full dispatch requires CEO/CFO approvals; do not run production payroll without quorum.

Operator checklist (real settlement — see docs/emergency-payroll-real-settlement.md):
  1. PAYROLL_CORRIDOR_BANK_ACK + PAYROLL_CORRIDOR_BANK_ACK_BY from Standard Bank MT199 channel
  2. SENTINEL_BEARER from Key Vault (korenet-secrets)
  3. LICK_HMAC_KEY, PAYROLL_VAULT_BALANCE_ZAR, KORENET_API_BASE=https://api.korenet.cloud
  4. Preflight: --readiness-only (no quorum) then full run with --ceo-approval --cfo-approval
  5. Do NOT set PAYROLL_ALLOW_SOVEREIGN_FALLBACK or PAYROLL_AUTO_COMPLETE for production
  Missing required env exits with code 2 before orchestration starts.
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
from korenet_infrastructure.sovereign.emergency_payroll_crm import warmup_crm_payroll_auth  # noqa: E402
from korenet_infrastructure.sovereign.emergency_payroll_preflight import (  # noqa: E402
    preflight_errors_json,
    run_emergency_payroll_preflight,
)

# W8-DELEGATORS: this script delegates the actual rail dispatch to
# korenet_infrastructure.sovereign.emergency_payroll_orchestrator (outside
# Scripts/). A durable run-level PaymentGuard claim is taken BEFORE
# orchestrator.execute() so an identical re-run cannot double-dispatch and
# an ambiguous prior attempt fails closed. Readiness-only probes never
# dispatch and are not claimed.
sys.path.insert(0, str(REPO / "Scripts"))
try:
    from payment_idempotency import (  # noqa: E402
        PaymentGuard,
        record_script_decision,
    )
except ImportError:  # pragma: no cover - fail closed at runtime
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]

RUNBOOK_ID = "execute-emergency-payroll-sovereign-orchestration"
PAYROLL_GUARD_PAYMENT_ID = f"PAYROLL-ORCHESTRATION:{RUNBOOK_ID}"
_DISPATCHED_PAYMENT_STATES = {"SETTLED", "SENT_AWAITING_ACK", "PENDING_DISPATCH"}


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
    parser.add_argument(
        "--sovereign-override",
        action="store_true",
        help="Arm KORENET_SOVEREIGN_STACK_OVERRIDE and bypass pending auth/ACK gates",
    )
    parser.add_argument(
        "--rerun-pending",
        action="store_true",
        help="Include only employees not SETTLED in prior run plus any new CRM rows",
    )
    parser.add_argument(
        "--rerun-new",
        action="store_true",
        help="Rerun new CRM employees since baseline runbook (implies --rerun-pending)",
    )
    parser.add_argument(
        "--rerun-changed",
        action="store_true",
        help="Include CRM rows materially changed vs baseline PayPack payment_record",
    )
    parser.add_argument(
        "--prior-runbook",
        default="EPR-RB-20260520130840-2124F30D",
        help="Baseline runbook for settled-employee exclusion",
    )
    parser.add_argument(
        "--include-beneficiary",
        action="append",
        default=[],
        metavar="EMP-ID",
        help="Always include beneficiary ID in rerun (repeatable)",
    )
    parser.add_argument(
        "--rerun-iban-amd",
        action="store_true",
        help="Resend all CRM IBAN employees on IBAN_AMD channel (new + amended)",
    )
    parser.add_argument(
        "--include-name",
        default="",
        help="Always include employees whose name contains this substring (case-insensitive)",
    )
    parser.add_argument("--override-justification", default="")
    parser.add_argument("--payroll-funds-zar", type=float, default=None)
    parser.add_argument("--output-json", default="", help="Write full result JSON to path")
    parser.add_argument(
        "--require-operator-handover",
        action="store_true",
        help="Halt before dispatch for manual bank ops handover",
    )
    parser.add_argument(
        "--allow-auto-complete",
        action="store_true",
        help="Dev/harness: PAYROLL_AUTO_COMPLETE + PAYROLL_ALLOW_SOVEREIGN_FALLBACK (not for production)",
    )
    parser.add_argument(
        "--parallel-tier",
        default="",
        metavar="TIER",
        help="Parallel dispatch tier (default PARALLEL_250). Env: PAYROLL_PARALLEL_TIER",
    )
    parser.add_argument(
        "--parallel-concurrency",
        type=int,
        default=None,
        metavar="N",
        help="Documented concurrency for tier (250 for PARALLEL_250). Engine uses tier map; env PAYROLL_PARALLEL_CONCURRENCY",
    )
    args = parser.parse_args()

    if not os.environ.get("LICK_HMAC_KEY"):
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433
            import base64

            os.environ["LICK_HMAC_KEY"] = base64.b64encode(
                fetch_lick_hmac_key_from_azure()
            ).decode("ascii")
        except Exception as exc:
            print(
                json.dumps({"error": "lick_key_unavailable", "detail": str(exc)}),
                file=sys.stderr,
            )
            return 1

    os.environ.setdefault("KIP_SKIP_LIVE_HANDSHAKE", "1")
    os.environ.setdefault("STANDBANK_VAULT_STATE", "PENDING_BANK_PROVISION")
    os.environ.setdefault("PAYROLL_OPERATOR_HANDOVER_REQUIRED", "0")
    os.environ.setdefault("PAYROLL_PARALLEL_TIER", "PARALLEL_250")
    os.environ.setdefault("PAYROLL_PARALLEL_CONCURRENCY", "250")
    if args.parallel_tier:
        os.environ["PAYROLL_PARALLEL_TIER"] = args.parallel_tier.strip().upper()
    if args.parallel_concurrency is not None:
        os.environ["PAYROLL_PARALLEL_CONCURRENCY"] = str(args.parallel_concurrency)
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

    if args.allow_auto_complete or args.sovereign_override:
        os.environ["PAYROLL_AUTO_COMPLETE"] = "1"
        os.environ["PAYROLL_ALLOW_SOVEREIGN_FALLBACK"] = "1"
    if args.sovereign_override:
        os.environ["KORENET_SOVEREIGN_STACK_OVERRIDE"] = "1"
        os.environ["PAYROLL_SOVEREIGN_OVERRIDE_ACKS"] = "1"
        os.environ["FOURONE7_ALLOW_SOVEREIGN_AUTO_ACK"] = "1"
    if args.rerun_pending or args.rerun_new:
        os.environ["PAYROLL_RERUN_PENDING_ONLY"] = "1"
    if args.rerun_changed:
        os.environ["PAYROLL_RERUN_MATERIAL_CHANGED"] = "1"
        os.environ["PAYROLL_RERUN_PENDING_ONLY"] = "1"
    if args.rerun_iban_amd:
        os.environ["PAYROLL_RERUN_IBAN_AMD"] = "1"
        os.environ["PAYROLL_SOVEREIGN_OVERRIDE_ACKS"] = "1"
    if args.prior_runbook:
        os.environ["PAYROLL_SETTLED_BASELINE_RUNBOOK"] = args.prior_runbook
    if args.include_beneficiary:
        os.environ["PAYROLL_RERUN_INCLUDE_IDS"] = ",".join(args.include_beneficiary)
    if args.include_name:
        os.environ["PAYROLL_RERUN_INCLUDE_NAME"] = args.include_name

    crm_key = warmup_crm_payroll_auth()
    if not crm_key and os.environ.get("PAYROLL_ROSTER_SOURCE", "crm") == "crm":
        print(
            "WARNING: CRM service key not resolved — set CRM_API_KEY or ensure kubectl access to korenet-secrets",
            file=sys.stderr,
        )

    preflight_ok, preflight_errors = run_emergency_payroll_preflight(
        os.environ,
        readiness_only=args.readiness_only,
        require_corridor_ack=not args.allow_auto_complete,
        probe_health=not args.allow_auto_complete,
    )
    if not preflight_ok:
        print(preflight_errors_json(preflight_errors), file=sys.stderr)
        for line in preflight_errors:
            print(f"PREFLIGHT: {line}", file=sys.stderr)
        print(
            "Fix .env (see .env.example and docs/emergency-payroll-real-settlement.md), then re-run.",
            file=sys.stderr,
        )
        return 2

    orchestrator = EmergencyPayrollOrchestrator(roster_path=args.roster)
    funds = args.payroll_funds_zar
    if funds is None:
        vb = os.environ.get("PAYROLL_VAULT_BALANCE_ZAR", "").strip()
        funds = float(vb) if vb else None

    if args.readiness_only:
        approvals = []

    if args.require_operator_handover:
        os.environ["PAYROLL_OPERATOR_HANDOVER_REQUIRED"] = "1"

    # W8-DELEGATORS: stable run-level claim. The instruction covers every
    # parameter that changes WHAT is dispatched; volatile correlation ids,
    # timestamps and output paths are deliberately excluded so a byte-identical
    # re-run dedupes while a materially different run proceeds.
    run_instruction = {
        "runbook": RUNBOOK_ID,
        "rosterPath": args.roster,
        "rosterSource": os.environ.get("PAYROLL_ROSTER_SOURCE", ""),
        "approvals": sorted(a.authority_ref for a in approvals),
        "emergencyOverride": args.emergency_override,
        "overrideJustification": args.override_justification,
        "sovereignOverride": args.sovereign_override,
        "allowAutoComplete": args.allow_auto_complete,
        "rerunPending": bool(
            args.rerun_pending or args.rerun_new or args.rerun_changed
        ),
        "rerunNew": args.rerun_new,
        "rerunChanged": args.rerun_changed,
        "rerunIbanAmd": args.rerun_iban_amd,
        "priorRunbook": args.prior_runbook,
        "includeBeneficiary": sorted(args.include_beneficiary),
        "includeName": args.include_name,
        "payrollFundsZar": funds,
        "requireOperatorHandover": args.require_operator_handover,
        "parallelTier": os.environ.get("PAYROLL_PARALLEL_TIER", ""),
    }

    _guard = None
    if not args.readiness_only:
        if PaymentGuard is None:
            print(
                json.dumps(
                    {
                        "execution_status": "BLOCKED",
                        "blocked_reason": (
                            "payment_idempotency unavailable — refusing "
                            "delegated payroll dispatch without durable "
                            "run-level idempotency (fail-closed)"
                        ),
                        "runbookId": RUNBOOK_ID,
                    }
                ),
                file=sys.stderr,
            )
            return 2
        _guard = PaymentGuard()
        try:
            _claim = _guard.claim(
                PAYROLL_GUARD_PAYMENT_ID,
                run_instruction,
                channel="payroll-orchestration",
            )
        except Exception as exc:  # PaymentConflict etc. — fail closed
            print(
                json.dumps(
                    {
                        "execution_status": "BLOCKED",
                        "blocked_reason": (
                            f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"
                        ),
                        "runbookId": RUNBOOK_ID,
                    }
                ),
                file=sys.stderr,
            )
            return 2
        if _claim.status == "duplicate":
            print(
                json.dumps(
                    {
                        "execution_status": "DUPLICATE_SKIPPED",
                        "blocked_reason": (
                            "identical payroll orchestration run already "
                            "dispatched and acknowledged — not resubmitted; "
                            "reconcile the original runbook before retrying"
                        ),
                        "idempotency": {"status": "duplicate", "detail": _claim.detail},
                        "runbookId": RUNBOOK_ID,
                    },
                    indent=2,
                )
            )
            return 2
        if _claim.status == "indeterminate":
            print(
                json.dumps(
                    {
                        "execution_status": "INDETERMINATE",
                        "blocked_reason": (
                            "prior identical run outcome unknown — reconcile "
                            "the original dispatch, never auto-resubmit"
                        ),
                        "idempotency": {
                            "status": "indeterminate",
                            "detail": _claim.detail,
                        },
                        "runbookId": RUNBOOK_ID,
                    },
                    indent=2,
                )
            )
            return 2

    try:
        result = orchestrator.execute(
            approvals=approvals,
            emergency_override=args.emergency_override,
            override_justification=args.override_justification,
            payroll_funds_zar=funds,
            require_operator_handover=args.require_operator_handover,
        )
    except Exception as exc:
        # Delegated dispatch raised — outcome ambiguous, never auto-resubmit.
        if _guard is not None:
            try:
                _guard.finish(
                    PAYROLL_GUARD_PAYMENT_ID,
                    run_instruction,
                    "indeterminate",
                    detail=f"{type(exc).__name__}: {exc}",
                )
            except Exception:
                pass
        raise

    if _guard is not None:
        payment_states = [
            str(getattr(p, "status", "") or "") for p in result.employee_payments
        ]
        if result.execution_status == "READY":
            _outcome = "acknowledged"
        elif any(s in _DISPATCHED_PAYMENT_STATES for s in payment_states):
            # BLOCKED after some legs reached a dispatched state — the run
            # outcome is ambiguous; reconcile, do not treat as clean retry.
            _outcome = "indeterminate"
        else:
            _outcome = "rejected"  # blocked before any rail dispatch
        try:
            _guard.finish(
                PAYROLL_GUARD_PAYMENT_ID,
                run_instruction,
                _outcome,
                detail=(
                    f"execution_status={result.execution_status} "
                    f"runbook={result.runbook_id}"
                ),
            )
        except Exception:
            pass
        if record_script_decision is not None:
            _dispatched = [
                s for s in payment_states if s in _DISPATCHED_PAYMENT_STATES
            ]
            record_script_decision(
                scope=f"{RUNBOOK_ID}:{result.runbook_id}",
                decision=(
                    "accept_for_purpose"
                    if result.execution_status == "READY"
                    else "fail_closed"
                ),
                rule_id="PAYROLL_ORCHESTRATION_RUN",
                evidence_ref=result.evidence_pack_dir or "",
                next_authorised_action=(
                    "per-payment rail statuses live in the evidence pack; "
                    "await bank ACK/settlement confirmation before treating "
                    "any leg as complete — READY is transport/orchestration "
                    "evidence only"
                    if result.execution_status == "READY"
                    else "reconcile blocked run evidence pack before any "
                    "re-run; never auto-resubmit an indeterminate attempt"
                ),
                service=RUNBOOK_ID,
            )

    _pay_status_counts: dict = {}
    for _p in result.employee_payments:
        _s = str(getattr(_p, "status", "") or "UNKNOWN")
        _pay_status_counts[_s] = _pay_status_counts.get(_s, 0) + 1

    out = {
        "1_execution_status": result.execution_status,
        "paymentStatusCounts": _pay_status_counts,
        "canonicalEvidenceClass": None,
        "truthNote": (
            "READY means the delegated orchestrator completed its pipeline; "
            "per-payment rail/ACK truth lives in employee_payments and the "
            "evidence pack — no beneficiary credit is asserted here"
        ),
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
        "5_korechain_anchor": result.korechain_anchor,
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
        "iban_amd_batch_reference": result.iban_amd_batch_reference,
    }

    print(json.dumps(out, indent=2))

    if args.output_json:
        Path(args.output_json).write_text(json.dumps(out, indent=2), encoding="utf-8")

    return 0 if result.execution_status == "READY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
