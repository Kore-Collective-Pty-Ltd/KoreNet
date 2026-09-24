"""Tests for the Kore Financial Pipeline Dynamic Risk Engine + gate cross-check."""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
from kore_financial_pipeline import KoreFinancialPipelineError  # noqa: E402
from kore_pipeline_integration import (  # noqa: E402
    GateOutcome,
    SettlementPreRoutingGate,
)
from kore_pipeline_risk import (  # noqa: E402
    DynamicRiskEngine,
    RiskAssessment,
    RiskBand,
)


def _obj(**over):
    base = {
        "koreId": koreid.mint("ENT", "PIPE", {"n": 1}),
        "entityType": "org",
        "legalName": "Acme Trading Ltd",
        "jurisdiction": "ZA",
        "account": {
            "bankKoreId": koreid.mint("BANK", "PIPE", {"n": 2}),
            "vaultType": "nostro",
        },
        "transaction": {
            "transactionId": "TX-1",
            "amount": "1000.00",
            "currency": "USD",
            "timestamp": "2026-07-10T10:30:00Z",
            "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 3}),
            "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 4}),
        },
        "routing": {
            "koreRouteId": koreid.mint("ROUTE", "PIPE", {"n": 5}),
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


def test_clean_low_amount_is_low_band():
    a = DynamicRiskEngine().assess(_obj())
    assert isinstance(a, RiskAssessment)
    assert a.band is RiskBand.LOW
    assert a.score < Decimal("30")
    assert a.anchor.startswith("KID-PIPERISK-PIPE-")


def test_sanctions_forces_high():
    a = DynamicRiskEngine().assess(
        _obj(
            compliance={
                "sanctionsStatus": "flagged",
                "pepStatus": False,
                "countryRisk": "low",
            }
        )
    )
    assert a.band is RiskBand.HIGH
    assert a.score == Decimal("100")
    assert any(f.name == "sanctions" for f in a.factors)


def test_large_amount_high_country_escalates():
    a = DynamicRiskEngine().assess(
        _obj(
            transaction={
                "transactionId": "TX-2",
                "amount": "5000000.00",
                "currency": "USD",
                "timestamp": "2026-07-10T10:30:00Z",
                "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 9}),
                "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 10}),
            },
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": True,
                "countryRisk": "high",
            },
        )
    )
    # 30 (amount) + 30 (country high) + 25 (pep) = 85 -> HIGH
    assert a.band is RiskBand.HIGH
    assert a.score >= Decimal("60")


def test_medium_band_boundary():
    a = DynamicRiskEngine().assess(
        _obj(
            account={
                "bankKoreId": koreid.mint("BANK", "PIPE", {"n": 2}),
                "vaultType": "escrow",
            },
            transaction={
                "transactionId": "TX-3",
                "amount": "150000.00",
                "currency": "USD",
                "timestamp": "2026-07-10T10:30:00Z",
                "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 11}),
                "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 12}),
            },
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": False,
                "countryRisk": "medium",
            },
        )
    )
    # 15 (amount>=100k) + 10 (escrow) + 15 (country medium) = 40 -> MEDIUM
    assert a.band is RiskBand.MEDIUM


def test_score_capped_at_100():
    a = DynamicRiskEngine().assess(
        _obj(
            transaction={
                "transactionId": "TX-4",
                "amount": "9000000.00",
                "currency": "USD",
                "timestamp": "2026-07-10T10:30:00Z",
                "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 13}),
                "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 14}),
            },
            risk={"riskScore": "high", "expectedBehavior": "x"},
            compliance={
                "sanctionsStatus": "flagged",
                "pepStatus": True,
                "countryRisk": "high",
            },
        )
    )
    assert a.score == Decimal("100")


def test_escalates_over_declared_flag():
    a = DynamicRiskEngine().assess(
        _obj(
            transaction={
                "transactionId": "TX-5",
                "amount": "5000000.00",
                "currency": "USD",
                "timestamp": "2026-07-10T10:30:00Z",
                "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 15}),
                "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 16}),
            },
            risk={"riskScore": "low", "expectedBehavior": "x"},
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": True,
                "countryRisk": "high",
            },
        )
    )
    assert a.declared.value == "low"
    assert a.band is RiskBand.HIGH
    assert a.escalates_over_declared is True


def test_assess_rejects_non_object():
    with pytest.raises(KoreFinancialPipelineError):
        DynamicRiskEngine().assess(123)  # type: ignore[arg-type]


def test_as_dict_shape():
    d = DynamicRiskEngine().assess(_obj()).as_dict()
    assert set(d) >= {
        "score",
        "band",
        "declared",
        "escalates_over_declared",
        "factors",
        "anchor",
    }


# ------------------------------------------------- gate cross-check integration
def test_gate_holds_when_risk_engine_escalates():
    engine = DynamicRiskEngine()
    gate = SettlementPreRoutingGate(risk_engine=engine)
    obj = _obj(
        transaction={
            "transactionId": "TX-6",
            "amount": "5000000.00",
            "currency": "USD",
            "timestamp": "2026-07-10T10:30:00Z",
            "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 17}),
            "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 18}),
        },
        risk={"riskScore": "low", "expectedBehavior": "x"},
        compliance={
            "sanctionsStatus": "clear",
            "pepStatus": True,
            "countryRisk": "high",
        },
    )
    result = gate.evaluate(obj)
    assert result.outcome is GateOutcome.HOLD_FOR_REVIEW
    assert result.risk is not None and result.risk.band is RiskBand.HIGH
    assert any("risk engine" in d.lower() for d in result.discrepancies)


def test_gate_clears_when_risk_matches_declared():
    gate = SettlementPreRoutingGate(risk_engine=DynamicRiskEngine())
    result = gate.evaluate(_obj())  # low everything, declared low
    assert result.outcome is GateOutcome.CLEARED
    assert result.risk is not None and result.risk.band is RiskBand.LOW


def test_gate_without_risk_engine_has_no_risk():
    result = SettlementPreRoutingGate().evaluate(_obj())
    assert result.risk is None
    assert result.outcome is GateOutcome.CLEARED
