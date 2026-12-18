"""Tests for the Kore Financial Pipeline integration — screening + pre-routing gate.

Covers (c) sanctions/PEP screening cross-check and (b) the settlement pre-routing
gate outcomes (CLEARED / HOLD_FOR_REVIEW / BLOCKED). Fail-closed, deterministic.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import kore_pipeline_integration as kpi  # noqa: E402
from kore_pipeline_integration import (  # noqa: E402
    GateOutcome,
    NullScreeningProvider,
    ScreeningError,
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)


def _obj(**over):
    base = {
        "koreId": "KID-ENT-001",
        "entityType": "org",
        "legalName": "Acme Trading Ltd",
        "jurisdiction": "ZA",
        "account": {"bankKoreId": "KID-BANK-9", "vaultType": "nostro"},
        "transaction": {
            "transactionId": "TX-1",
            "amount": "1000.00",
            "currency": "USD",
            "timestamp": "2026-07-10T10:30:00Z",
            "sourceKoreId": "KID-SRC-1",
            "destinationKoreId": "KID-DST-1",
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


# ------------------------------------------------------------ (b) gate outcomes
def test_gate_cleared_clean_object():
    g = SettlementPreRoutingGate()  # NullScreeningProvider
    r = g.evaluate(_obj())
    assert r.outcome is GateOutcome.CLEARED
    assert r.may_route is True
    assert r.anchor.startswith("KID-PREGATE-PIPE-")


def test_gate_blocks_on_declared_sanctions():
    g = SettlementPreRoutingGate()
    r = g.evaluate(
        _obj(
            compliance={
                "sanctionsStatus": "flagged",
                "pepStatus": False,
                "countryRisk": "low",
            }
        )
    )
    assert r.outcome is GateOutcome.BLOCKED
    assert r.may_route is False


def test_gate_holds_for_review_on_pep():
    g = SettlementPreRoutingGate()
    r = g.evaluate(
        _obj(
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": True,
                "countryRisk": "low",
            }
        )
    )
    assert r.outcome is GateOutcome.HOLD_FOR_REVIEW


def test_gate_settlement_amount_mismatch_holds():
    g = SettlementPreRoutingGate()
    r = g.evaluate(_obj(), settlement_amount="999.00", settlement_currency="USD")
    assert r.outcome is GateOutcome.HOLD_FOR_REVIEW
    assert any("amount" in d for d in r.discrepancies)


def test_gate_settlement_match_stays_cleared():
    g = SettlementPreRoutingGate()
    r = g.evaluate(_obj(), settlement_amount="1000.00", settlement_currency="USD")
    assert r.outcome is GateOutcome.CLEARED


# ------------------------------------------------- (c) screening cross-check
def test_screening_flag_overrides_declared_clear_and_blocks():
    prov = StaticScreeningProvider(sanctioned_names=["Acme Trading Ltd"])
    g = SettlementPreRoutingGate(screening_provider=prov)
    r = g.evaluate(_obj())  # object declares sanctions clear; provider flags it
    assert r.outcome is GateOutcome.BLOCKED
    assert any("sanction" in d.lower() for d in r.discrepancies)


def test_screening_pep_discrepancy_holds_for_review():
    prov = StaticScreeningProvider(pep_names=["Acme Trading Ltd"])
    g = SettlementPreRoutingGate(screening_provider=prov)
    r = g.evaluate(_obj())  # declares pep false; provider says PEP
    assert r.outcome is GateOutcome.HOLD_FOR_REVIEW
    assert any("pep" in d.lower() for d in r.discrepancies)


def test_screening_country_discrepancy_holds():
    prov = StaticScreeningProvider(high_risk_countries=["ZA"])
    g = SettlementPreRoutingGate(screening_provider=prov)
    r = g.evaluate(_obj())  # declares countryRisk low; provider says HIGH
    assert r.outcome is GateOutcome.HOLD_FOR_REVIEW
    assert any("country" in d.lower() for d in r.discrepancies)


def test_screening_clean_provider_clears():
    prov = StaticScreeningProvider()  # empty lists -> everyone clean
    g = SettlementPreRoutingGate(screening_provider=prov)
    r = g.evaluate(_obj())
    assert r.outcome is GateOutcome.CLEARED
    assert r.screening is not None and r.screening.matched_on == ()


def test_static_provider_requires_name():
    with pytest.raises(ScreeningError):
        StaticScreeningProvider().screen(name="", country="ZA")


def test_null_provider_does_no_screening():
    g = SettlementPreRoutingGate(screening_provider=NullScreeningProvider())
    r = g.evaluate(_obj())
    assert r.screening is None  # NullProvider.performs_screening is False
    assert r.outcome is GateOutcome.CLEARED


# ------------------------------------- enforcement: GatedSettlementInitiator (b)
import koreid  # noqa: E402
from kore_pipeline_integration import (  # noqa: E402
    GateBlockedError,
    GatedInitiation,
    GatedSettlementInitiator,
)


def _minted_obj(**over):
    """Build an AML object with fully-minted KoreIDs so the REAL settlement engine
    (which requires canonical KoreIDs) accepts the mapped debtor/creditor."""
    src = koreid.mint("SRC", "PIPE", {"n": 1})
    dst = koreid.mint("DST", "PIPE", {"n": 2})
    obj = _obj(
        koreId=koreid.mint("ENT", "PIPE", {"n": 3}),
        account={
            "bankKoreId": koreid.mint("BANK", "PIPE", {"n": 4}),
            "vaultType": "nostro",
        },
        transaction={
            "transactionId": "TX-1",
            "amount": "1000.00",
            "currency": "USD",
            "timestamp": "2026-07-10T10:30:00Z",
            "sourceKoreId": src,
            "destinationKoreId": dst,
        },
        routing={
            "koreRouteId": koreid.mint("ROUTE", "PIPE", {"n": 5}),
            "path": ["kore", "vault", "settlement"],
        },
    )
    obj.update(over)
    return obj


def test_gated_initiator_clears_and_initiates_real_engine():
    from settlement_modernization import SettlementEngine, SettlementInstruction

    engine = SettlementEngine()
    gi = GatedSettlementInitiator(engine.initiate)
    result = gi.initiate(_minted_obj(), corridor="ZA-US", rail="swift")
    assert isinstance(result, GatedInitiation)
    assert result.gate.outcome is GateOutcome.CLEARED
    assert isinstance(result.settlement, SettlementInstruction)
    # The settlement really exists in the engine's authoritative store.
    assert engine.machine.get(result.settlement.id).id == result.settlement.id
    assert result.settlement.metadata["gate_anchor"] == result.gate.anchor


def test_gated_initiator_blocks_sanctioned_and_never_initiates():
    calls = {"n": 0}

    def spy(**kwargs):
        calls["n"] += 1
        return type("S", (), {"id": "should-not-happen"})()

    prov = StaticScreeningProvider(sanctioned_names=["Acme Trading Ltd"])
    gi = GatedSettlementInitiator(
        spy, gate=SettlementPreRoutingGate(screening_provider=prov)
    )
    with pytest.raises(GateBlockedError) as exc:
        gi.initiate(_minted_obj(), corridor="ZA-US", rail="swift")
    assert exc.value.result.outcome is GateOutcome.BLOCKED
    assert calls["n"] == 0  # engine initiate was NEVER reached (fail-closed)


def test_gated_initiator_hold_for_review_never_initiates():
    calls = {"n": 0}

    def spy(**kwargs):
        calls["n"] += 1

    gi = GatedSettlementInitiator(spy)
    obj = _minted_obj(
        compliance={"sanctionsStatus": "clear", "pepStatus": True, "countryRisk": "low"}
    )
    with pytest.raises(GateBlockedError) as exc:
        gi.initiate(obj, corridor="ZA-US", rail="swift")
    assert exc.value.result.outcome is GateOutcome.HOLD_FOR_REVIEW
    assert calls["n"] == 0


def test_gated_initiator_rejects_non_callable():
    with pytest.raises(kpi.KoreFinancialPipelineError):
        GatedSettlementInitiator(None)  # type: ignore[arg-type]


def test_gated_initiation_as_dict_roundtrip():
    from settlement_modernization import SettlementEngine

    gi = GatedSettlementInitiator(SettlementEngine().initiate)
    d = gi.initiate(_minted_obj(), corridor="ZA-US", rail="swift").as_dict()
    assert d["gate"]["outcome"] == "CLEARED"
    assert d["gate"]["may_route"] is True
    assert "id" in d["settlement"] or isinstance(d["settlement"], str)
