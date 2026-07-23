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
