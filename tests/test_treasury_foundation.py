"""Tests for the Treasury Foundation engine (Top-50 #5–#10).

Covers the policy decision engine (#5), reserve management (#6), funding hierarchy
(#7), multi-entity framework (#8), cash-position consolidation (#9) and the command
center (#10). Pure, deterministic, offline.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import treasury_foundation as tf  # noqa: E402
from treasury_foundation import (  # noqa: E402
    EntityError,
    FundingError,
    FundingSource,
    LimitType,
    PolicyViolation,
    ReserveError,
    TreasuryFoundationEngine,
)

try:
    from payment_domains import AccountDomain  # noqa: E402
except ImportError:  # pragma: no cover
    sys.path.insert(
        0, os.path.join(os.path.dirname(__file__), "..", "services", "shared")
    )
    from payment_domains import AccountDomain  # noqa: E402


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 7, 22, 9, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def _engine() -> TreasuryFoundationEngine:
    return TreasuryFoundationEngine(clock=_Clock())


def _kid(tag: str) -> str:
    return koreid.mint("ACCT", "TREAS", {"t": tag})


# --------------------------------------------------------------------- #5 policy
def test_policy_funding_limit_denies_over_cap():
    e = _engine()
    e.policy.set_policy(LimitType.FUNDING, "*", "USD", "1000000")
    ok = e.policy.evaluate({"amount": "500000", "currency": "USD"})
    assert ok.allowed is True
    bad = e.policy.evaluate({"amount": "2000000", "currency": "USD"})
    assert bad.allowed is False
    assert any("funding amount" in v for v in bad.violations)
    with pytest.raises(PolicyViolation):
        bad.require()


def test_policy_counterparty_and_corridor_limits():
    e = _engine()
    e.policy.set_policy(LimitType.COUNTERPARTY, "BANKX", "USD", "100")
    e.policy.set_policy(LimitType.CORRIDOR, "ZA-US", "USD", "50")
    r = e.policy.evaluate(
        {
            "amount": "10",
            "currency": "USD",
            "counterparty": "BANKX",
            "counterparty_exposure": "150",
            "corridor": "ZA-US",
            "corridor_exposure": "60",
        }
    )
    assert r.allowed is False
    assert any("counterparty" in v for v in r.violations)
    assert any("corridor" in v for v in r.violations)


def test_policy_liquidity_floor():
    e = _engine()
    e.policy.set_policy(LimitType.LIQUIDITY_FLOOR, "*", "ZAR", "1000")
    r = e.policy.evaluate(
        {"amount": "500", "currency": "ZAR", "resulting_balance": "800"}
    )
    assert r.allowed is False
    assert any("liquidity floor" in v for v in r.violations)


def test_policy_concentration_delegates():
    e = _engine()
    e.policy.set_policy(LimitType.CONCENTRATION, "BANKY", "USD", "1000")
    r = e.policy.evaluate(
        {"amount": "1", "currency": "USD", "concentration": {"BANKY": "1500"}}
    )
    assert r.allowed is False
    assert any("concentration" in v for v in r.violations)


def test_policy_allows_when_no_policy_matches():
    e = _engine()
    r = e.policy.evaluate({"amount": "999999", "currency": "USD"})
    assert r.allowed is True
    assert r.anchor.startswith("KID-TPOL-TREAS-")


# ------------------------------------------------------------------- #6 reserves
def test_reserve_define_allocate_release():
    e = _engine()
    e.reserves.define_pool(
        "usd-corridor-za-us",
        currency="USD",
        scope_type="CORRIDOR",
        scope_key="ZA-US",
        target="10000",
        floor="2000",
        opening_balance="5000",
    )
    e.reserves.allocate("usd-corridor-za-us", "3000")
    pool = e.reserves.get("usd-corridor-za-us")
    assert pool.balance == Decimal("8000")
    assert pool.shortfall_to_target == Decimal("2000")


def test_reserve_release_below_floor_fails_closed():
    e = _engine()
    e.reserves.define_pool(
        "p",
        currency="USD",
        scope_type="RAIL",
        scope_key="fedwire",
        target="1000",
        floor="500",
        opening_balance="600",
    )
    with pytest.raises(ReserveError):
        e.reserves.release("p", "200")  # would drop to 400 < floor 500


def test_reserve_floor_exceeds_target_rejected():
    e = _engine()
    with pytest.raises(ReserveError):
        e.reserves.define_pool(
            "p",
            currency="USD",
            scope_type="GLOBAL",
            scope_key="*",
            target="100",
            floor="200",
        )


def test_reserve_shortfalls_report():
    e = _engine()
    e.reserves.define_pool(
        "p",
        currency="ZAR",
        scope_type="ENTITY",
        scope_key="KZN",
        target="1000",
        floor="100",
        opening_balance="400",
    )
    sf = e.reserves.shortfalls()
    assert len(sf) == 1 and sf[0]["shortfall_to_target"] == "600"


# ------------------------------------------------------------------- #7 funding
def test_funding_waterfall_draws_in_order_honoring_floor():
    e = _engine()
    core = _kid("core")
    clearing = _kid("clr")
    sources = [
        FundingSource(AccountDomain.CLEARING, clearing, Decimal("500"), Decimal("0")),
        FundingSource(
            AccountDomain.TREASURY_CORE, core, Decimal("1000"), Decimal("300")
        ),
    ]
    plan = e.funding.plan("900", sources)
    # Treasury Core drawn first (700 drawable), then clearing (200).
    assert plan.fully_funded is True
    assert plan.legs[0].domain is AccountDomain.TREASURY_CORE
    assert plan.legs[0].amount == Decimal("700")
    assert plan.legs[1].amount == Decimal("200")


def test_funding_insufficient_fails_closed():
    e = _engine()
    sources = [
        FundingSource(AccountDomain.CLEARING, _kid("c"), Decimal("100"), Decimal("0")),
    ]
    with pytest.raises(FundingError):
        e.funding.plan("500", sources)
    partial = e.funding.plan("500", sources, allow_partial=True)
    assert partial.fully_funded is False and partial.funded == Decimal("100")


def test_funding_payroll_source_ring_fenced():
    e = _engine()
    sources = [
        FundingSource(AccountDomain.PAYROLL, _kid("pay"), Decimal("999"), Decimal("0")),
    ]
    with pytest.raises(FundingError):
        e.funding.plan("100", sources)


def test_funding_order_rejects_payroll_in_waterfall():
    with pytest.raises(FundingError):
        tf.FundingHierarchyEngine(order=["TREASURY_CORE", "PAYROLL"])


# -------------------------------------------------------------- #8 multi-entity
def test_multientity_register_and_treasury_core_purity():
    e = _engine()
    e.entities.register_entity("KZA", name="Kore ZA", jurisdiction="ZA")
    e.entities.register_account(
        _kid("core1"),
        entity_id="KZA",
        domain="TREASURY_CORE",
        currency="ZAR",
        opening_balance="1000",
    )
    with pytest.raises(EntityError):
        # second Treasury Core for same entity+currency is rejected
        e.entities.register_account(
            _kid("core2"), entity_id="KZA", domain="TREASURY_CORE", currency="ZAR"
        )


def test_multientity_unknown_entity_fails_closed():
    e = _engine()
    with pytest.raises(EntityError):
        e.entities.register_account(
            _kid("x"), entity_id="NOPE", domain="CLEARING", currency="USD"
        )


def test_multientity_invalid_koreid_rejected():
    e = _engine()
    e.entities.register_entity("K", name="k", jurisdiction="ZA")
    with pytest.raises(EntityError):
        e.entities.register_account(
            "not-a-koreid", entity_id="K", domain="CLEARING", currency="USD"
        )


def test_funding_sources_exclude_payroll():
    e = _engine()
    e.entities.register_entity("K", name="k", jurisdiction="ZA")
    e.entities.register_account(
        _kid("c"),
        entity_id="K",
        domain="CLEARING",
        currency="USD",
        opening_balance="500",
    )
    e.entities.register_account(
        _kid("p"),
        entity_id="K",
        domain="PAYROLL",
        currency="USD",
        opening_balance="900",
    )
    sources = e.entities.funding_sources(currency="USD", entity_id="K")
    assert all(s.domain is not AccountDomain.PAYROLL for s in sources)
    assert len(sources) == 1


# ---------------------------------------------------------- #9 consolidation
def test_consolidation_totals_and_core_share():
    e = _engine()
    e.entities.register_entity("A", name="A", jurisdiction="ZA")
    e.entities.register_entity("B", name="B", jurisdiction="US")
    e.entities.register_account(
        _kid("a-core"),
        entity_id="A",
        domain="TREASURY_CORE",
        currency="USD",
        opening_balance="600",
    )
    e.entities.register_account(
        _kid("a-clr"),
        entity_id="A",
        domain="CLEARING",
        currency="USD",
        opening_balance="400",
    )
    e.entities.register_account(
        _kid("b-clr"),
        entity_id="B",
        domain="CLEARING",
        currency="USD",
        opening_balance="1000",
    )
    snap = e.consolidator.consolidate(e.entities)
    assert snap["by_currency"]["USD"] == "2000"
    assert snap["by_entity"]["A"]["USD"] == "1000"
    # Treasury Core share = 600/2000 = 0.3
    assert snap["treasury_core_share"]["USD"] == "0.3000"
    assert snap["anchor"].startswith("KID-CASH-TREAS-")


# ------------------------------------------------------------- #10 command center
def test_command_center_snapshot_aggregates():
    e = _engine()
    e.entities.register_entity("A", name="A", jurisdiction="ZA")
    e.entities.register_account(
        _kid("a-core"),
        entity_id="A",
        domain="TREASURY_CORE",
        currency="ZAR",
        opening_balance="5000",
    )
    e.reserves.define_pool(
        "r",
        currency="ZAR",
        scope_type="ENTITY",
        scope_key="A",
        target="10000",
        floor="1000",
        opening_balance="2000",
    )
    e.policy.set_policy(LimitType.FUNDING, "*", "ZAR", "1000000")
    snap = e.command_center.snapshot()
    assert snap["cash_position"]["by_currency"]["ZAR"] == "5000"
    assert snap["reserves"]["pool_count"] == 1
    assert snap["reserves"]["shortfall_count"] == 1
    assert snap["policies"]["count"] == 1
    assert snap["funding_hierarchy"]["payroll_ring_fenced"] is True
    assert snap["anchor"].startswith("KID-TCC-TREAS-")


def test_plan_entity_funding_facade():
    e = _engine()
    e.entities.register_entity("A", name="A", jurisdiction="ZA")
    e.entities.register_account(
        _kid("core"),
        entity_id="A",
        domain="TREASURY_CORE",
        currency="USD",
        opening_balance="1000",
    )
    e.entities.register_account(
        _kid("clr"),
        entity_id="A",
        domain="CLEARING",
        currency="USD",
        opening_balance="500",
    )
    plan = e.plan_entity_funding("1200", currency="USD", entity_id="A")
    assert plan.fully_funded is True
    assert plan.funded == Decimal("1200")
