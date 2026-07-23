"""Tests for the Kore Financial Pipeline Core ID / AML Data Object validator.

Covers the schema validation, the five System Principles (Core-ID-required,
Kore-controls-routing, single-path/no-bypass, full traceability) and the
fail-closed AML clearance gate. Pure, deterministic, offline.
"""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import kore_financial_pipeline as kfp  # noqa: E402
from kore_financial_pipeline import (  # noqa: E402
    Clearance,
    CoreIdAmlValidator,
    KoreFinancialPipelineError,
)


def _obj(**over):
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


def _v() -> CoreIdAmlValidator:
    return CoreIdAmlValidator()


# ------------------------------------------------------------ happy path + anchor
def test_valid_object_clears_and_anchors():
    d = _v().assess(_obj())
    assert d.valid is True
    assert d.clearance is Clearance.ALLOW
    assert d.anchor.startswith("KID-COREAML-PIPE-")
    assert d.obj.transaction.amount == Decimal("1000.00")
    # traceability spine present (Principle 5)
    assert d.trace[0] == "identity:KID-ENT-001"
    assert "route:kore" in d.trace and "tx:TX-1" in d.trace


# ------------------------------------------------- Principle 1: Core ID required
def test_missing_core_id_fails_closed():
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(_obj(coreId=""))


def test_missing_source_or_destination_core_id_fails_closed():
    o = _obj()
    o["transaction"] = {**o["transaction"], "sourceCoreId": ""}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)
    o2 = _obj()
    o2["transaction"] = {**o2["transaction"], "destinationCoreId": None}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o2)


def test_missing_bank_core_id_fails_closed():
    o = _obj()
    o["account"] = {"vaultType": "nostro"}  # no bankCoreId
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)


# --------------------------------------- Principle 2 + 4: routing / no bypass
def test_routing_must_enter_through_kore():
    o = _obj()
    o["routing"] = {"koreRouteId": "KID-R", "path": ["vault", "settlement"]}  # bypass
    with pytest.raises(KoreFinancialPipelineError) as e:
        _v().validate(o)
    assert "bypass" in str(e.value).lower()


def test_routing_out_of_order_rejected():
    o = _obj()
    o["routing"] = {"koreRouteId": "KID-R", "path": ["kore", "settlement", "vault"]}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)


def test_routing_unknown_stage_rejected():
    o = _obj()
    o["routing"] = {"koreRouteId": "KID-R", "path": ["kore", "darkpool"]}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)


def test_full_canonical_path_accepted():
    o = _obj()
    o["routing"] = {
        "koreRouteId": "KID-R",
        "path": ["kore", "vault", "execution", "settlement", "treasury", "reporting"],
    }
    assert _v().validate(o).routing.path[-1] == "reporting"


# ------------------------------------------------------- AML clearance gate
def test_sanctions_flagged_blocks_fail_closed():
    o = _obj()
    o["compliance"] = {
        "sanctionsStatus": "flagged",
        "pepStatus": False,
        "countryRisk": "low",
    }
    d = _v().assess(o)
    assert d.clearance is Clearance.BLOCK
    assert any("sanction" in r.lower() for r in d.reasons)


def test_pep_or_high_risk_requires_review():
    pep = _v().assess(
        _obj(
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": True,
                "countryRisk": "low",
            }
        )
    )
    assert pep.clearance is Clearance.REVIEW
    hicountry = _v().assess(
        _obj(
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": False,
                "countryRisk": "high",
            }
        )
    )
    assert hicountry.clearance is Clearance.REVIEW
    hirisk = _v().assess(_obj(risk={"riskScore": "high", "expectedBehavior": "x"}))
    assert hirisk.clearance is Clearance.REVIEW


# ------------------------------------------------------- schema field validation
def test_bad_enum_values_fail_closed():
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(_obj(entityType="alien"))
    o = _obj()
    o["account"] = {"bankCoreId": "B", "vaultType": "mattress"}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)


def test_bad_money_and_currency_fail_closed():
    o = _obj()
    o["transaction"] = {**o["transaction"], "amount": "-5"}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)
    o2 = _obj()
    o2["transaction"] = {**o2["transaction"], "currency": "DOLLARS"}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o2)


def test_bad_timestamp_and_jurisdiction_fail_closed():
    o = _obj()
    o["transaction"] = {**o["transaction"], "timestamp": "not-a-time"}
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(_obj(jurisdiction="ZAF"))


def test_pep_status_must_be_boolean():
    o = _obj()
    o["compliance"] = {
        "sanctionsStatus": "clear",
        "pepStatus": "yes",
        "countryRisk": "low",
    }
    with pytest.raises(KoreFinancialPipelineError):
        _v().validate(o)
