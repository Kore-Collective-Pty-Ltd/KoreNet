"""Tests for the Settlement Modernization engine (Top-50 #21–#30).

Covers: the fail-closed lifecycle state machine (#23), queue management (#21),
governance release orchestration (#22), netting/funding optimization (#27),
gridlock resolution (#25), multi-party split (#26), finality certification (#28),
exposure monitoring (#29) and SLA management (#30). Pure, deterministic, offline.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import settlement_modernization as sm  # noqa: E402
from kore_pipeline_integration import (  # noqa: E402
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)
from settlement_modernization import (  # noqa: E402
    Decision,
    ExposureBreach,
    GovernanceGate,
    GovernanceRejected,
    IllegalTransition,
    PreRoutingBlocked,
    Priority,
    SettlementEngine,
    SettlementError,
    SettlementState,
    SettlementStateMachine,
)


def _kid(tag: str) -> str:
    return koreid.mint("PTY", "STLE", {"p": tag})


class _Clock:
    """Deterministic, monotonically-advancing clock for tests."""

    def __init__(self) -> None:
        self.now = datetime(2026, 7, 21, 12, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def _engine() -> SettlementEngine:
    return SettlementEngine(clock=_Clock())


def _initiate(engine: SettlementEngine, *, amount="100.00", priority="NORMAL", **kw):
    return engine.initiate(
        debtor=kw.get("debtor", _kid("debtor")),
        creditor=kw.get("creditor", _kid("creditor")),
        amount=amount,
        currency=kw.get("currency", "USD"),
        corridor=kw.get("corridor", "ZA-US"),
        rail=kw.get("rail", "SWIFT"),
        priority=priority,
    )


def _pass_gate() -> GovernanceGate:
    return GovernanceGate(
        funding=Decision("funding", True),
        compliance=Decision("compliance", True),
        risk=Decision("risk", True),
    )


def _happy_path(engine: SettlementEngine, sid: str) -> None:
    engine.clear(sid, actor="ops", clearing_id="CLR-1")
    engine.reserve(sid, actor="ops", reservation_id="RSV-1")
    engine.release_to_funded(sid, _pass_gate(), actor="ops", funding_id="FND-1")
    engine.settle(sid, actor="ops", settlement_id="STL-1")
    engine.reconcile(sid, actor="ops", reconciliation_id="RCN-1")


# ------------------------------------------------------------------- #23 machine
def test_initiate_validates_koreids_and_money():
    engine = _engine()
    with pytest.raises(SettlementError):
        engine.initiate(
            debtor="not-a-koreid",
            creditor=_kid("c"),
            amount="1.00",
            currency="USD",
            corridor="ZA-US",
            rail="SWIFT",
        )
    with pytest.raises(SettlementError):
        _initiate(engine, amount="-5")
    with pytest.raises(SettlementError):
        engine.initiate(
            debtor=_kid("d"),
            creditor=_kid("c"),
            amount="1.00",
            currency="US",
            corridor="ZA-US",
            rail="SWIFT",
        )


def test_full_lifecycle_reaches_finalized():
    engine = _engine()
    inst = _initiate(engine)
    assert inst.state is SettlementState.INITIATED
    _happy_path(engine, inst.id)
    assert engine.machine.get(inst.id).state is SettlementState.RECONCILED
    cert = engine.finalize(inst.id, actor="ops")
    assert engine.machine.get(inst.id).state is SettlementState.FINALIZED
    assert cert.settlement_id == inst.id


def test_clearing_before_settlement_enforced():
    engine = _engine()
    inst = _initiate(engine)
    # Cannot jump straight to SETTLED from INITIATED.
    with pytest.raises(IllegalTransition):
        engine.settle(inst.id, actor="ops", settlement_id="STL-x")


def test_required_evidence_reference_enforced():
    engine = _engine()
    inst = _initiate(engine)
    with pytest.raises(IllegalTransition):
        engine.machine.advance(
            inst.id, SettlementState.CLEARED, actor="ops", reason="no-ref"
        )


def test_ledger_posting_guard_before_settled():
    engine = _engine()
    inst = _initiate(engine)
    engine.clear(inst.id, actor="ops", clearing_id="CLR-1")
    with pytest.raises(IllegalTransition):
        engine.machine.assert_ledger_postable(inst.id)
    engine.reserve(inst.id, actor="ops", reservation_id="RSV-1")
    engine.release_to_funded(inst.id, _pass_gate(), actor="ops", funding_id="FND-1")
    engine.settle(inst.id, actor="ops", settlement_id="STL-1")
    assert (
        engine.machine.assert_ledger_postable(inst.id).state is SettlementState.SETTLED
    )


def test_history_chain_verifies_and_detects_tamper():
    engine = _engine()
    inst = _initiate(engine)
    _happy_path(engine, inst.id)
    assert engine.machine.verify_chain(inst.id) is True
    # Tamper with a history event's recorded state.
    stored = engine.machine.get(inst.id)
    tampered = stored.history[2]
    object.__setattr__(tampered, "reason", "mutated")
    assert engine.machine.verify_chain(inst.id) is False


def test_terminal_states_reject_further_transitions():
    engine = _engine()
    inst = _initiate(engine)
    engine.reject(inst.id, actor="ops", reason="sanctions")
    assert engine.machine.get(inst.id).state is SettlementState.REJECTED
    with pytest.raises(IllegalTransition):
        engine.clear(inst.id, actor="ops", clearing_id="CLR-1")


# --------------------------------------------------------------------- #22 release
def test_release_denied_when_governance_fails():
    engine = _engine()
    inst = _initiate(engine)
    engine.clear(inst.id, actor="ops", clearing_id="CLR-1")
    engine.reserve(inst.id, actor="ops", reservation_id="RSV-1")
    gate = GovernanceGate(
        funding=Decision("funding", True),
        compliance=Decision("compliance", False, "sanctions hit"),
        risk=Decision("risk", True),
    )
    with pytest.raises(GovernanceRejected):
        engine.release_to_funded(inst.id, gate, actor="ops", funding_id="FND-1")
    # Remains RESERVED — fail-closed, not advanced.
    assert engine.machine.get(inst.id).state is SettlementState.RESERVED


# ----------------------------------------------------------------------- #21 queue
def test_queue_priority_and_hold_release_order():
    engine = _engine()
    low = _initiate(engine, priority="LOW")
    crit = _initiate(engine, priority="CRITICAL")
    normal = _initiate(engine, priority="NORMAL")
    order = engine.queue.releasable_order()
    assert order == [crit.id, normal.id, low.id]
    engine.queue.hold(crit.id, reason="manual review")
    assert engine.queue.releasable_order() == [normal.id, low.id]
    engine.queue.resume(crit.id)
    assert engine.queue.releasable_order()[0] == crit.id


def test_finalize_removes_from_queue_and_exposure():
    engine = _engine()
    inst = _initiate(engine)
    assert engine.queue.contains(inst.id)
    _happy_path(engine, inst.id)
    engine.finalize(inst.id, actor="ops")
    assert not engine.queue.contains(inst.id)


# ------------------------------------------------------------------- #27 funding
def test_funding_optimization_reduces_liquidity():
    engine = _engine()
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    i1 = engine.initiate(
        debtor=a, creditor=b, amount="100", currency="USD", corridor="X", rail="RTP"
    )
    i2 = engine.initiate(
        debtor=b, creditor=c, amount="100", currency="USD", corridor="X", rail="RTP"
    )
    i3 = engine.initiate(
        debtor=c, creditor=a, amount="100", currency="USD", corridor="X", rail="RTP"
    )
    result = engine.funding.optimize([i1, i2, i3])
    # Perfect circular obligations net to zero.
    assert result.net_total == Decimal("0")
    assert result.liquidity_saved == Decimal("300")


def test_funding_optimization_rejects_mixed_currency():
    engine = _engine()
    i1 = _initiate(engine, currency="USD")
    i2 = _initiate(engine, currency="EUR")
    with pytest.raises(SettlementError):
        engine.funding.optimize([i1, i2])


# ---------------------------------------------------------------- #25 gridlock
def test_gridlock_resolves_with_sequencing():
    engine = _engine()
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    obligations = [
        ("O1", a, b, "100"),
        ("O2", b, c, "100"),
        ("O3", c, a, "100"),
    ]
    liquidity = {a: "100", b: "0", c: "0"}
    report = engine.gridlock.resolve(obligations, liquidity)
    assert report.resolved is True
    assert len(report.release_sequence) == 3
    assert report.blocked == ()


def test_gridlock_residual_when_insufficient():
    engine = _engine()
    a, b = _kid("a"), _kid("b")
    # A owes B but nobody has liquidity and it doesn't net out.
    obligations = [("O1", a, b, "100")]
    liquidity = {a: "0", b: "0"}
    report = engine.gridlock.resolve(obligations, liquidity, apply_netting=False)
    assert report.resolved is False
    assert report.blocked == ("O1",)


# ------------------------------------------------------------- #26 multi-party
def test_multiparty_split_conserves_amount():
    engine = _engine()
    parent = _initiate(engine, amount="100.00")
    engine.clear(parent.id, actor="ops", clearing_id="CLR-1")
    b1, b2 = _kid("m1"), _kid("m2")
    children = engine.multiparty.split(
        engine.machine.get(parent.id),
        [{"creditor": b1, "amount": "60.00"}, {"creditor": b2, "amount": "40.00"}],
    )
    assert len(children) == 2
    assert sum(c.amount for c in children) == Decimal("100.00")
    assert all(c.parent_id == parent.id for c in children)


def test_multiparty_split_rejects_non_conserving():
    engine = _engine()
    parent = _initiate(engine, amount="100.00")
    engine.clear(parent.id, actor="ops", clearing_id="CLR-1")
    with pytest.raises(SettlementError):
        engine.multiparty.split(
            engine.machine.get(parent.id),
            [{"creditor": _kid("m1"), "amount": "60.00"}],
        )


def test_multiparty_split_requires_cleared_parent():
    engine = _engine()
    parent = _initiate(engine, amount="100.00")
    with pytest.raises(IllegalTransition):
        engine.multiparty.split(
            engine.machine.get(parent.id),
            [{"creditor": _kid("m1"), "amount": "100.00"}],
        )


# --------------------------------------------------------------- #28 finality
def test_finality_requires_reconciled():
    engine = _engine()
    inst = _initiate(engine)
    engine.clear(inst.id, actor="ops", clearing_id="CLR-1")
    with pytest.raises(IllegalTransition):
        engine.finalize(inst.id, actor="ops")


def test_finality_is_idempotent():
    engine = _engine()
    inst = _initiate(engine)
    _happy_path(engine, inst.id)
    c1 = engine.finalize(inst.id, actor="ops")
    c2 = engine.finalize(inst.id, actor="ops")
    assert c1.id == c2.id


def test_finality_certificates_chain():
    engine = _engine()
    a = _initiate(engine)
    b = _initiate(engine)
    _happy_path(engine, a.id)
    _happy_path(engine, b.id)
    ca = engine.finalize(a.id, actor="ops")
    cb = engine.finalize(b.id, actor="ops")
    assert ca.prev_cert == koreid.GENESIS_ROOT
    assert cb.prev_cert == ca.id


# --------------------------------------------------------------- #29 exposure
def test_exposure_limit_breach_blocks_initiation():
    engine = _engine()
    debtor = _kid("bigdebtor")
    engine.exposure.set_limit(f"participant:{debtor}", "150")
    engine.initiate(
        debtor=debtor,
        creditor=_kid("c1"),
        amount="100",
        currency="USD",
        corridor="X",
        rail="RTP",
    )
    with pytest.raises(ExposureBreach):
        engine.initiate(
            debtor=debtor,
            creditor=_kid("c2"),
            amount="100",
            currency="USD",
            corridor="X",
            rail="RTP",
        )


def test_exposure_released_on_finalize():
    engine = _engine()
    debtor = _kid("d")
    key = f"participant:{debtor}"
    engine.exposure.set_limit(key, "150")
    inst = engine.initiate(
        debtor=debtor,
        creditor=_kid("c"),
        amount="100",
        currency="USD",
        corridor="X",
        rail="RTP",
    )
    assert engine.exposure.exposure(key) == Decimal("100")
    _happy_path(engine, inst.id)
    engine.finalize(inst.id, actor="ops")
    assert engine.exposure.exposure(key) == Decimal("0")


# --------------------------------------------------------------------- #30 SLA
def test_sla_met_and_breached():
    clock = _Clock()
    engine = SettlementEngine(clock=clock)
    engine.sla.register("priority:NORMAL", SettlementState.SETTLED, max_seconds=10)
    inst = _initiate(engine)
    _happy_path(engine, inst.id)
    evals = engine.sla.evaluate(engine.machine.get(inst.id))
    normal = [e for e in evals if e.scope == "priority:NORMAL"]
    assert normal and normal[0].met is True

    # A tight 1-second SLA is breached by the multi-step happy path.
    engine.sla.register("corridor:ZA-US", SettlementState.SETTLED, max_seconds=1)
    inst2 = _initiate(engine)
    _happy_path(engine, inst2.id)
    evals2 = engine.sla.evaluate(engine.machine.get(inst2.id))
    corr = [e for e in evals2 if e.scope == "corridor:ZA-US"]
    assert corr and corr[0].breached is True


def test_sla_register_rejects_non_positive():
    engine = _engine()
    with pytest.raises(SettlementError):
        engine.sla.register("*", SettlementState.FINALIZED, max_seconds=0)


# ------------------------------------------------ pre-routing AML gate wiring
def _aml_obj(**over):
    """A clean CoreID/AML object whose tx is 1000.00 USD (matches gated initiate)."""
    base = {
        "coreId": "KID-ENT-001",
        "entityType": "org",
        "legalName": "Acme Trading Ltd",
        "jurisdiction": "ZA",
        "account": {"bankCoreId": "KID-BANK-9", "vaultType": "nostro"},
        "transaction": {
            "transactionId": "TX-1",
            "amount": "1000.00",
            "currency": "USD",
            "timestamp": "2026-07-10T10:30:00Z",
            "sourceCoreId": "KID-SRC-1",
            "destinationCoreId": "KID-DST-1",
        },
        "routing": {
            "koreRouteId": "KID-ROUTE-1",
            "path": ["kore", "vault", "settlement"],
        },
        "risk": {"riskScore": "low", "expectedBehavior": "trade-settlement"},
        "compliance": {
            "sanctionsStatus": "clear",
            "pepStatus": False,
            "countryRisk": "low",
        },
    }
    base.update(over)
    return base


def _gated_engine(**gate_kw) -> SettlementEngine:
    return SettlementEngine(
        clock=_Clock(), pre_routing_gate=SettlementPreRoutingGate(**gate_kw)
    )


def _ginit(engine: SettlementEngine, *, amount="1000.00", aml_object=None, **kw):
    """initiate() that forwards aml_object (the shared _initiate helper drops it)."""
    return engine.initiate(
        debtor=kw.get("debtor", _kid("debtor")),
        creditor=kw.get("creditor", _kid("creditor")),
        amount=amount,
        currency=kw.get("currency", "USD"),
        corridor=kw.get("corridor", "ZA-US"),
        rail=kw.get("rail", "SWIFT"),
        priority=kw.get("priority", "NORMAL"),
        aml_object=aml_object,
    )


def test_gated_initiate_cleared_routes_and_stamps_anchor():
    engine = _gated_engine()
    inst = _ginit(engine, amount="1000.00", aml_object=_aml_obj())
    # instruction created + enqueued + exposed
    assert engine.machine.get(inst.id).id == inst.id
    assert len(engine.queue) == 1
    stamp = inst.metadata["pre_routing_gate"]
    assert stamp["outcome"] == "CLEARED"
    assert stamp["anchor"].startswith("KID-PREGATE-PIPE-")
    assert stamp["aml_anchor"]


def test_gated_initiate_requires_aml_object():
    engine = _gated_engine()
    with pytest.raises(PreRoutingBlocked) as exc:
        _ginit(engine, amount="1000.00", aml_object=None)  # no aml_object
    assert "un-screened" in str(exc.value)
    # nothing was created
    assert engine.machine.all() == []


def test_gated_initiate_blocks_on_declared_sanctions_and_creates_nothing():
    engine = _gated_engine()
    obj = _aml_obj(
        compliance={
            "sanctionsStatus": "flagged",
            "pepStatus": False,
            "countryRisk": "low",
        }
    )
    with pytest.raises(PreRoutingBlocked) as exc:
        _ginit(engine, amount="1000.00", aml_object=obj)
    assert exc.value.gate_result is not None
    assert exc.value.gate_result.outcome.value == "BLOCKED"
    assert engine.machine.all() == []  # fail-closed: no instruction, no queue entry


def test_gated_initiate_holds_for_review_is_fail_closed():
    engine = _gated_engine()
    obj = _aml_obj(
        compliance={
            "sanctionsStatus": "clear",
            "pepStatus": True,
            "countryRisk": "low",
        }
    )
    with pytest.raises(PreRoutingBlocked) as exc:
        _ginit(engine, amount="1000.00", aml_object=obj)
    assert exc.value.gate_result.outcome.value == "HOLD_FOR_REVIEW"
    assert engine.machine.all() == []


def test_gated_initiate_amount_mismatch_holds():
    engine = _gated_engine()
    # aml tx is 1000.00 but we initiate 500.00 -> discrepancy -> HOLD -> blocked route
    with pytest.raises(PreRoutingBlocked):
        _ginit(engine, amount="500.00", aml_object=_aml_obj())
    assert engine.machine.all() == []


def test_gated_initiate_screening_override_blocks():
    engine = _gated_engine(
        screening_provider=StaticScreeningProvider(
            sanctioned_names=["Acme Trading Ltd"]
        )
    )
    with pytest.raises(PreRoutingBlocked) as exc:
        _ginit(engine, amount="1000.00", aml_object=_aml_obj())
    assert exc.value.gate_result.outcome.value == "BLOCKED"
    assert engine.machine.all() == []


def test_ungated_engine_rejects_aml_object_no_silent_skip():
    engine = _engine()  # no pre_routing_gate configured
    with pytest.raises(PreRoutingBlocked) as exc:
        _ginit(engine, amount="1000.00", aml_object=_aml_obj())
    assert "silently skip screening" in str(exc.value)
    assert engine.machine.all() == []


def test_ungated_engine_unchanged_when_no_aml_object():
    engine = _engine()
    inst = _initiate(engine, amount="1000.00")
    assert engine.machine.get(inst.id).id == inst.id
    assert "pre_routing_gate" not in inst.metadata


def test_gated_cleared_settlement_completes_happy_path():
    engine = _gated_engine()
    inst = _ginit(engine, amount="1000.00", aml_object=_aml_obj())
    _happy_path(engine, inst.id)
    assert engine.machine.get(inst.id).state is SettlementState.RECONCILED
