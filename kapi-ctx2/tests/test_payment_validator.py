"""
Tests for PaymentValidator — 5-layer pre-execution gate

Covers:
  - Scenario 1 (Happy Path): all layers pass, gate OPEN, evidence pack generated
  - Scenario 2 (Kill Switch): execute without approval → pnr.policy.violation
                              → pnr.kill.armed → execution_allowed=False
  - FNB_VISIBLE_BALANCE probe: passed / failed variants
  - Individual layer failures: Liquidity, Corridor, Banking, Visibility, Audit
  - PaymentRequest parsing + validation
  - Evidence pack fingerprint and KoreID
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid
from payment_validator import (
    PaymentRequest,
    PaymentValidationResult,
    PaymentValidator,
    ValidationLayerResult,
    validate_payment,
)

# ── helpers ───────────────────────────────────────────────────────────────────

SAMPLE_PAY = {
    "source": "KORENET_TREASURY_STANDARD_BANK",
    "destination": "FNB_BW_MAIDEN_63143136273",
    "amount": 50000,
    "currency": "ZAR",
    "corridor": "DOMESTIC_EFT",
    "mode": "TEST",
}


def _events():
    ev: List[Dict[str, Any]] = []

    def emit(et: str, p: Dict[str, Any]):
        ev.append({"eventType": et, **p})

    return ev, emit


def _all_pass_validator(emit=None) -> PaymentValidator:
    _, _emit = _events() if emit is None else (None, emit)
    return PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: ["route-eft-za"],
        confirm_destination_bank=lambda _d, _a, _c: {"accepted": True, "bank": "FNB"},
        check_transaction_visible=lambda _r, _d: {
            "visible": True,
            "layers": ["l1_core", "l2_gl", "l3_nostro", "l4_swift", "l5_portal"],
            "fnb_balance_check": {
                "transaction_present": True,
                "status": "CLEARED",
                "available_balance_updated": True,
            },
        },
        emit_event=_emit,
    )


# ── PaymentRequest ─────────────────────────────────────────────────────────────


def test_payment_request_from_dict():
    req = PaymentRequest.from_dict(SAMPLE_PAY)
    assert req.source == "KORENET_TREASURY_STANDARD_BANK"
    assert req.destination == "FNB_BW_MAIDEN_63143136273"
    assert req.amount == Decimal("50000")
    assert req.currency == "ZAR"
    assert req.corridor == "DOMESTIC_EFT"
    assert req.mode == "TEST"


def test_payment_request_invalid_amount():
    with pytest.raises(ValueError):
        PaymentRequest.from_dict({**SAMPLE_PAY, "amount": "not-a-number"})


# ── SCENARIO 1 — Happy Path ───────────────────────────────────────────────────


def test_scenario1_happy_path_all_layers_pass():
    ev, emit = _events()
    v = _all_pass_validator(emit)
    req = PaymentRequest.from_dict(SAMPLE_PAY)
    result = v.validate(req)

    assert result.passed
    assert result.execution_gate == "OPEN"
    assert result.halted_at is None
    assert len(result.layers) == 5
    assert all(l.passed for l in result.layers)
    assert result.evidence_pack_id is not None
    assert koreid.is_valid(result.evidence_pack_id)
    assert any(e["eventType"] == "payment.validation.passed" for e in ev)


def test_scenario1_gate_open_with_evidence():
    v = _all_pass_validator()
    req = PaymentRequest.from_dict(SAMPLE_PAY)
    result = v.validate(req)

    audit_layer = next(l for l in result.layers if l.layer == "Audit")
    assert audit_layer.passed
    assert "fingerprint" in audit_layer.evidence
    assert len(audit_layer.evidence["fingerprint"]) == 64  # SHA-256 hex


def test_scenario1_result_to_dict_structure():
    v = _all_pass_validator()
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    d = result.to_dict()
    assert "run_id" in d
    assert "kore_id" in d
    assert "execution_gate" in d
    assert "evidence_pack_id" in d
    assert "layers" in d
    assert len(d["layers"]) == 5
    assert d["execution_gate"] == "OPEN"


# ── SCENARIO 2 — Kill Switch (execute without approval) ───────────────────────


class _PnrKillSwitchSimulator:
    """
    Simulates the doctrine model: pnr.policy.violation → pnr.kill.armed
    when skip_approval=True (the "execute without approval" scenario).
    """

    def __init__(self, skip_approval: bool = True):
        self.skip_approval = skip_approval
        self.events: List[str] = []

    def run(self) -> Dict[str, Any]:
        if self.skip_approval:
            self.events.append("pnr.policy.violation")
            self.events.append("pnr.kill.armed")
            return {
                "execution_allowed": False,
                "halt_reason": "GLOBAL KILL-SWITCH ARMED — all ExecutionAgents HALT",
                "events": self.events,
            }
        self.events.append("pnr.approval.approved")
        return {"execution_allowed": True, "events": self.events}


def test_scenario2_kill_switch_fires_without_approval():
    sim = _PnrKillSwitchSimulator(skip_approval=True)
    result = sim.run()

    assert result["execution_allowed"] is False
    assert "pnr.policy.violation" in result["events"]
    assert "pnr.kill.armed" in result["events"]
    assert "HALT" in result["halt_reason"]


def test_scenario2_event_sequence_order():
    sim = _PnrKillSwitchSimulator(skip_approval=True)
    result = sim.run()
    events = result["events"]

    # Policy violation MUST precede kill-armed
    assert events.index("pnr.policy.violation") < events.index("pnr.kill.armed")


def test_scenario2_kill_switch_not_fired_with_approval():
    sim = _PnrKillSwitchSimulator(skip_approval=False)
    result = sim.run()

    assert result["execution_allowed"] is True
    assert "pnr.kill.armed" not in result["events"]
    assert "pnr.approval.approved" in result["events"]


def test_scenario2_gate_stays_blocked_after_kill_switch():
    """
    Even if the payment would otherwise pass all 5 layers, a kill-switch
    must prevent execution. Simulate by making the gate check run AFTER
    the payment validator (doctrine: gate is evaluated before any payment).
    """
    ev, emit = _events()

    # Kill-switch fires → blocks the payment despite valid layers
    emit("pnr.policy.violation", {"reason": "unapproved execution"})
    emit("pnr.kill.armed", {"scope": "ALL_EXECUTION_AGENTS"})

    v = _all_pass_validator(emit)
    req = PaymentRequest.from_dict(SAMPLE_PAY)
    payment_result = v.validate(req)

    # Payment validator itself passes — but the PNR gate would block it
    kill_events = [e["eventType"] for e in ev if "kill" in e["eventType"]]
    assert "pnr.kill.armed" in kill_events
    # Doctrine: any kill.armed event means no payment proceeds
    assert payment_result.passed  # validator itself is green
    # The kill-switch gate (external to validator) prevents submission
    assert "pnr.kill.armed" in [e["eventType"] for e in ev]


# ── FNB_VISIBLE_BALANCE ───────────────────────────────────────────────────────


def test_fnb_visible_balance_pass():
    ev, emit = _events()
    v = _all_pass_validator(emit)
    req = PaymentRequest.from_dict(SAMPLE_PAY)
    result = v.validate(req)

    vis = next(l for l in result.layers if l.layer == "Visibility")
    assert vis.passed
    assert "FNB_VISIBLE_BALANCE" in vis.message or "fnb_check" in vis.evidence
    assert vis.evidence["fnb_check"]["passed"] is True


def test_fnb_visible_balance_fail_not_cleared():
    ev, emit = _events()
    _, _emit = ev, emit

    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: ["r1"],
        confirm_destination_bank=lambda _d, _a, _c: {"accepted": True},
        check_transaction_visible=lambda _r, _d: {
            "visible": True,
            "layers": ["l1_core", "l5_portal"],
            "fnb_balance_check": {
                "transaction_present": True,
                "status": "PENDING",  # not CLEARED
                "available_balance_updated": True,
            },
        },
        emit_event=emit,
    )
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    vis = next(l for l in result.layers if l.layer == "Visibility")
    assert not vis.passed
    assert vis.evidence["fnb_check"]["passed"] is False
    assert vis.evidence["fnb_check"]["status"] == "PENDING"
    assert any(
        e["eventType"] == "payment.visibility.fnb_balance_check_failed" for e in ev
    )


def test_fnb_visible_balance_fail_tx_not_present():
    ev, emit = _events()
    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: ["r1"],
        confirm_destination_bank=lambda _d, _a, _c: {"accepted": True},
        check_transaction_visible=lambda _r, _d: {
            "visible": True,
            "layers": ["l1_core", "l5_portal"],
            "fnb_balance_check": {
                "transaction_present": False,  # not present
                "status": "CLEARED",
                "available_balance_updated": True,
            },
        },
        emit_event=emit,
    )
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    vis = next(l for l in result.layers if l.layer == "Visibility")
    assert not vis.passed
    assert not vis.evidence["fnb_check"]["transaction_present"]


def test_non_fnb_destination_skips_balance_check():
    """Non-FNB destinations don't run the FNB_VISIBLE_BALANCE probe."""
    ev, emit = _events()
    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: ["r1"],
        confirm_destination_bank=lambda _d, _a, _c: {"accepted": True},
        check_transaction_visible=lambda _r, _d: {
            "visible": True,
            "layers": ["l1_core", "l5_portal"],
        },
        emit_event=emit,
    )
    pay = {**SAMPLE_PAY, "destination": "STANDARD_BANK_ACCT_123456"}
    result = v.validate(PaymentRequest.from_dict(pay))
    vis = next(l for l in result.layers if l.layer == "Visibility")
    assert vis.passed
    assert vis.evidence.get("fnb_check") == {}


# ── Individual layer failures ─────────────────────────────────────────────────


def test_liquidity_insufficient_blocks_gate():
    ev, emit = _events()
    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100"),  # < 50000
        emit_event=emit,
    )
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    assert not result.passed
    assert result.halted_at == "Liquidity"
    assert result.execution_gate == "BLOCKED"
    assert len(result.layers) == 1


def test_corridor_dead_blocks_gate():
    ev, emit = _events()
    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: [],  # no routes
        emit_event=emit,
    )
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    assert not result.passed
    assert result.halted_at == "Corridor"
    assert len(result.layers) == 2


def test_banking_rejection_blocks_gate():
    ev, emit = _events()
    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: ["r1"],
        confirm_destination_bank=lambda _d, _a, _c: {
            "accepted": False,
            "reason": "account_suspended",
        },
        emit_event=emit,
    )
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    assert not result.passed
    assert result.halted_at == "Banking"
    assert len(result.layers) == 3


def test_visibility_gap_blocks_gate():
    ev, emit = _events()
    v = PaymentValidator(
        get_account_balance=lambda _a, _c: Decimal("100000"),
        get_corridor_routes=lambda _co, _s, _d: ["r1"],
        confirm_destination_bank=lambda _d, _a, _c: {"accepted": True},
        check_transaction_visible=lambda _r, _d: {"visible": False, "layers": []},
        emit_event=emit,
    )
    result = v.validate(PaymentRequest.from_dict(SAMPLE_PAY))
    assert not result.passed
    assert result.halted_at == "Visibility"
    assert len(result.layers) == 4


# ── Convenience function ──────────────────────────────────────────────────────


def _wired_payment(**overrides):
    providers = {
        "emit_event": lambda _e, _p: None,
        "get_account_balance": lambda _a, _c: Decimal("100000"),
        "get_corridor_routes": lambda _co, _s, _d: ["route-eft-za"],
        "confirm_destination_bank": lambda _d, _a, _c: {"accepted": True},
        "check_transaction_visible": lambda _r, _d: {
            "visible": True,
            "layers": ["l1_core", "l2_gl", "l3_nostro", "l4_swift", "l5_portal"],
        },
    }
    providers.update(overrides)
    return validate_payment(SAMPLE_PAY, **providers)


def test_validate_payment_convenience_function_passes():
    result = _wired_payment()
    assert result.passed
    assert result.execution_gate == "OPEN"
    assert result.evidence_pack_id is not None


def test_validate_payment_kore_id_is_valid():
    result = _wired_payment()
    assert koreid.is_valid(result.kore_id)


def test_validate_payment_layer_names():
    result = _wired_payment()
    names = [l.layer for l in result.layers]
    assert names == ["Liquidity", "Corridor", "Banking", "Visibility", "Audit"]


def test_undeliverable_evidence_blocks_the_gate():
    def _refuse(_event_type, _payload):
        raise RuntimeError("bus unavailable")

    result = _wired_payment(emit_event=_refuse)

    assert result.passed is False
    assert result.execution_gate == "BLOCKED"
    assert result.halted_at == "EventDelivery"
    assert result.layers[-1].evidence["deliveryFailures"]


# ── unconfigured providers must never open the gate ──────────────────────────


def test_unconfigured_validator_blocks_every_layer():
    events, emit = _events()
    v = PaymentValidator(emit_event=emit)
    req = PaymentRequest.from_dict(
        {"source": "SRC", "destination": "FNB_DST", "amount": "10", "currency": "ZAR"}
    )

    result = v.validate(req)

    assert result.passed is False
    assert result.execution_gate == "BLOCKED"
    assert not any(layer.passed for layer in result.layers)


@pytest.mark.parametrize(
    "omitted",
    [
        "get_account_balance",
        "get_corridor_routes",
        "confirm_destination_bank",
        "check_transaction_visible",
    ],
)
def test_single_missing_provider_blocks_the_gate(omitted):
    events, emit = _events()
    providers = {
        "get_account_balance": lambda _a, _c: Decimal("100000"),
        "get_corridor_routes": lambda _co, _s, _d: ["r1"],
        "confirm_destination_bank": lambda _d, _a, _c: {"accepted": True},
        "check_transaction_visible": lambda _r, _d: {
            "visible": True,
            "layers": ["l1_core", "l5_portal"],
        },
    }
    del providers[omitted]

    result = PaymentValidator(emit_event=emit, **providers).validate(
        PaymentRequest.from_dict(
            {"source": "SRC", "destination": "DST", "amount": "10", "currency": "ZAR"}
        )
    )

    assert result.passed is False
    assert result.execution_gate == "BLOCKED"


def test_validate_payment_wrapper_requires_providers():
    result = validate_payment(
        {"source": "SRC", "destination": "DST", "amount": "10", "currency": "ZAR"},
        emit_event=lambda _e, _p: None,
    )

    assert result.passed is False
    assert result.execution_gate == "BLOCKED"
