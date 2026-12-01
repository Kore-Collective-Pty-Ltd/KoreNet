#!/usr/bin/env python3
"""
Runbook: RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001

Purpose:
- SECOND LEG of QUEST Hyperledger settlement: dispatch a sealed
  RECORDED_INTENT settlement slip through the real RailDispatcher path and
  verify finality by evidence.

Gate stack (all required, fail-closed):
- confirmation phrase (exact argv[1])
- human ratification: QUEST_SETTLE_RATIFIED=true (set only by a human PR)
- execute flag: EXECUTE=true or --execute (otherwise dry-run)
- PNR preflight: GO-LIVE Armed + kill-switch clear
- sealed slip: exists, seal recomputes, status RECORDED_INTENT, rail declared

Money movement notes:
- idempotencyKey = slipId — a duplicate slip never re-dispatches.
- Unknown final status = QUERY_AND_RECONCILE — never a blind retry.
- This runbook dispatches through bank rails only. Declared KoreChain rails
  (KorePayX/KoreVault/KoreNow) and non-connector schemes are refused.

Confirmation phrase (exact):
  CONFIRM RUNBOOK EXECUTION: RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUTPUT_DIR = ROOT / "docs" / "reports"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Spec-declared bank rails → real BankingRailType. Anything else is refused:
# the dispatcher only speaks bank rails; KoreChain rails need a different leg.
_RAIL_MAP = {
    "SWIFT": "SWIFT_GPI",
    "FEDWIRE": "FEDWIRE",
}

_FINAL_STATUSES = {"COMPLETED", "SETTLED"}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def must_confirm() -> None:
    user_input = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    if user_input != CONFIRMATION_PHRASE:
        raise RuntimeError(
            f"Confirmation mismatch. Expected '{CONFIRMATION_PHRASE}', got '{user_input}'"
        )


def execute_flag() -> bool:
    if "--execute" in sys.argv[2:]:
        return True
    return os.environ.get("EXECUTE", "").strip().lower() == "true"


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _verify_seal(slip: dict) -> bool:
    """Recompute the sovereign seal the generator produced."""
    for currency in {slip["currency"], slip["currency"].lower(), slip["currency"].upper()}:
        material = "|".join(
            [
                slip["slipId"],
                slip["originator"],
                slip["beneficiary"],
                str(slip["amount"]),
                currency,
                slip["rail"],
                slip["issuedUtc"],
            ]
        )
        if hashlib.sha256(material.encode()).hexdigest() == slip["sovereignSeal"]:
            return True
    return False


def main() -> int:
    must_confirm()
    correlation_id = f"{RUNBOOK_ID}-{uuid.uuid4().hex[:12].upper()}"
    print(f"Runbook: {RUNBOOK_ID}")
    print(f"CorrelationId: {correlation_id}")

    from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore
    from korenet_infrastructure.sovereign.quest_hyperledger_quantum import (
        QuestSpecError,
        get_quest_hyperledger_quantum,
    )
    from korenet_infrastructure.api._sovereign_gate import emit_error_event

    def fail(code: str, message: str) -> int:
        emit_error_event(
            code=code,
            message=message,
            category="settlement",
            correlation_id=correlation_id,
            source=RUNBOOK_ID,
            severity="HIGH",
        )
        print(f"REJECTED ({code}): {message}")
        return 2

    # ── Ratification gate (human-only switch) ─────────────────────────────
    if _env("QUEST_SETTLE_RATIFIED") != "true":
        return fail(
            "settle_unratified",
            "QUEST_SETTLE_RATIFIED is not 'true' — the second leg is disabled "
            "until human ratification. Dry-run review is still available via "
            "the diagnostics runbook.",
        )

    execute = execute_flag()
    slip_id = _env("QUEST_SLIP_ID")
    if not slip_id:
        return fail("slip_id_required", "Set QUEST_SLIP_ID to the QSLIP-* artifact to settle")

    # ── Step 1: slip integrity ────────────────────────────────────────────
    slip = ScaffoldStore("quest_hyperledger_settlement_slips").get(slip_id)
    if slip is None:
        return fail("slip_not_found", f"Settlement slip {slip_id} not found")
    if slip.get("status") != "RECORDED_INTENT":
        return fail(
            "slip_not_recorded_intent",
            f"Slip status is {slip.get('status')!r}; only RECORDED_INTENT may be settled (idempotent)",
        )
    if not _verify_seal(slip):
        return fail("slip_seal_mismatch", "sovereignSeal did not recompute — artifact integrity failure")

    try:
        module = get_quest_hyperledger_quantum()
    except QuestSpecError as exc:
        return fail("spec_unavailable", str(exc))

    rail = slip["rail"]
    if not module.rail_declared(rail):
        return fail("rail_not_declared", f"Rail {rail!r} is not declared in the spec")
    if rail.upper() not in _RAIL_MAP:
        return fail(
            "rail_not_dispatchable",
            f"Rail {rail!r} has no bank-rail dispatch path in this runbook "
            f"(supported: {sorted(_RAIL_MAP)}). KoreChain rails need a different leg.",
        )

    # ── Required operator-supplied bank coordinates ───────────────────────
    sender_bic = _env("QUEST_SENDER_BIC")
    sender_account = _env("QUEST_SENDER_ACCOUNT")
    beneficiary_bic = _env("QUEST_BENEFICIARY_BIC")
    beneficiary_account = _env("QUEST_BENEFICIARY_ACCOUNT")
    missing = [
        n
        for n, v in {
            "QUEST_SENDER_BIC": sender_bic,
            "QUEST_SENDER_ACCOUNT": sender_account,
            "QUEST_BENEFICIARY_BIC": beneficiary_bic,
            "QUEST_BENEFICIARY_ACCOUNT": beneficiary_account,
        }.items()
        if not v
    ]
    if missing:
        return fail(
            "bank_coordinates_missing",
            f"Missing required env: {', '.join(missing)} — amounts/accounts are never inferred",
        )

    print(f"- slip {slip_id}: {slip['amount']} {slip['currency']} via {rail} seal verified")
    print(f"Mode: {'EXECUTE' if execute else 'DRY-RUN'}")

    # ── Step 2: PNR preflight (execute mode only; dry-run reports what would run) ──
    if execute:
        from korenet_infrastructure.api._sovereign_gate import pnr_preflight

        try:
            pnr_preflight(correlation_id=correlation_id, source=RUNBOOK_ID)
        except Exception as exc:  # noqa: BLE001
            return fail("pnr_preflight_failed", str(exc))
        print("- PNR preflight: PASS")

    # ── Step 3: dispatch leg ──────────────────────────────────────────────
    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestamp": now_iso(),
        "executed": execute,
        "slipId": slip_id,
        "rail": rail,
    }

    if not execute:
        result["dryRun"] = {
            "wouldDispatch": {
                "senderBic": sender_bic,
                "beneficiaryBic": beneficiary_bic,
                "amount": slip["amount"],
                "currency": slip["currency"],
                "railType": _RAIL_MAP[rail.upper()],
                "idempotencyKey": slip_id,
            }
        }
        out = OUTPUT_DIR / f"quest-hyperledger-settle-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"- dry-run: no dispatch. Result written: {out}")
        return 0

    from korenet_infrastructure.banking_rails import RailDispatcher
    from korenet_infrastructure.banking_rails.base import (
        BankingRailType,
        PaymentRequest,
        PaymentStatus,
    )

    dispatcher = RailDispatcher()
    dispatcher.initialize(
        credentials={
            "client_id": os.environ.get("KORENET_CLIENT_ID", "korenet-api"),
            "client_secret": os.environ.get("KORENET_CLIENT_SECRET"),
        }
    )

    request = PaymentRequest(
        kore_id=slip["reference"],
        uetr=str(uuid.uuid4()),
        idempotency_key=slip_id,
        sender_name=slip["originator"],
        sender_account=sender_account,
        sender_bic=sender_bic,
        beneficiary_name=slip["beneficiary"],
        beneficiary_account=beneficiary_account,
        beneficiary_bic=beneficiary_bic,
        beneficiary_branch=_env("QUEST_BENEFICIARY_BRANCH"),
        beneficiary_bank=_env("QUEST_BENEFICIARY_BANK"),
        amount=float(slip["amount"]),
        currency=slip["currency"],
        payment_reference=slip_id,
        rail_type=BankingRailType[_RAIL_MAP[rail.upper()]],
        urgency=_env("QUEST_URGENCY") or "normal",
        metadata={"runbook": RUNBOOK_ID, "correlationId": correlation_id, "slipId": slip_id},
    )

    response = dispatcher.dispatch_payment(request)
    result["dispatch"] = {
        "status": response.status.value,
        "railType": response.rail_type.value,
        "railPaymentId": getattr(response, "rail_payment_id", None),
        "errorCode": getattr(response, "error_code", None),
        "errorMessage": getattr(response, "error_message", None),
    }
    print(f"- dispatch: {response.status.value} rail_payment_id={result['dispatch']['railPaymentId']}")

    if response.status in (PaymentStatus.FAILED, PaymentStatus.REJECTED):
        result["outcome"] = "FAILED"
        out = OUTPUT_DIR / f"quest-hyperledger-settle-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return fail(
            "dispatch_rejected",
            f"{result['dispatch']['errorCode']}: {result['dispatch']['errorMessage']} "
            f"(evidence: {out})",
        )

    # ── Step 4: finality by evidence — never assumed, never blind-retried ──
    rail_payment_id = result["dispatch"]["railPaymentId"]
    if rail_payment_id:
        status_resp = dispatcher.get_payment_status(sender_bic, rail_payment_id)
        final_status = status_resp.status.value
    else:
        final_status = response.status.value

    if final_status in _FINAL_STATUSES:
        result["outcome"] = "SETTLED"
        # Mark the slip settled so a replay refuses at the status gate.
        slip["status"] = "SETTLED"
        slip["settledCorrelationId"] = correlation_id
        slip["railPaymentId"] = rail_payment_id
        slip["settledUtc"] = now_iso()
        ScaffoldStore("quest_hyperledger_settlement_slips").upsert(slip_id, slip)
        print(f"- finality: SETTLED ({rail_payment_id})")
    else:
        # Unknown/intermediate status — record for reconciliation, do not retry.
        result["outcome"] = "QUERY_AND_RECONCILE"
        result["lastRailStatus"] = final_status
        print(f"- finality: {final_status} → QUERY_AND_RECONCILE (no blind retry)")

    out = OUTPUT_DIR / f"quest-hyperledger-settle-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Result written: {out}")
    return 0 if result["outcome"] == "SETTLED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
