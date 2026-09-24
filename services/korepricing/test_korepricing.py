"""Tests for the KorePricing domain — aggregates, transitions, propose-only."""

from __future__ import annotations

from decimal import Decimal

import pytest
from domain import (
    Instrument,
    PriceBook,
    PricingDomainError,
    ValuationRun,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


def _bond() -> Instrument:
    inst, _ = Instrument.list_instrument(
        symbol="UST-5Y",
        asset_class="bond",
        currency="USD",
        face=usd("1000.00"),
        coupon_rate="0.05",
        periods=10,
        freq=1,
        correlation_id=CID,
    )
    return inst


# --------------------------------------------------------------------- Instrument


def test_bond_list_and_price():
    inst = _bond()
    assert inst.state.value == "listed"
    assert inst.theoretical_price("0.05") == Decimal("100.000000")


def test_bond_requires_face_and_terms():
    with pytest.raises(PricingDomainError):
        Instrument.list_instrument(
            symbol="X", asset_class="bond", currency="USD", correlation_id=CID
        )


def test_equity_needs_no_bond_terms():
    inst, _ = Instrument.list_instrument(
        symbol="ACME", asset_class="equity", currency="USD", correlation_id=CID
    )
    assert inst.asset_class.value == "equity"
    with pytest.raises(PricingDomainError):
        inst.theoretical_price("0.05")  # equities have no theoretical bond price


def test_instrument_suspend_relist():
    inst = _bond()
    inst.suspend(reason="halt", correlation_id=CID)
    assert inst.state.value == "suspended"
    inst.relist(correlation_id=CID)
    assert inst.state.value == "listed"


def test_bond_mature_then_cannot_price():
    inst = _bond()
    inst.mature(correlation_id=CID)
    assert inst.state.value == "matured"
    with pytest.raises(PricingDomainError):
        inst.theoretical_price("0.05")


def test_unknown_asset_class_raises():
    with pytest.raises(PricingDomainError):
        Instrument.list_instrument(
            symbol="X", asset_class="crypto", currency="USD", correlation_id=CID
        )


def test_instrument_rehydrate_matches():
    inst, e0 = Instrument.list_instrument(
        symbol="UST-5Y",
        asset_class="bond",
        currency="USD",
        face=usd("1000.00"),
        coupon_rate="0.05",
        periods=10,
        freq=1,
        correlation_id=CID,
    )
    e1 = inst.suspend(reason="halt", correlation_id=CID)
    rebuilt = Instrument.rehydrate(inst.aggregate_id, [e0, e1])
    assert rebuilt.snapshot() == inst.snapshot()


# --------------------------------------------------------------------- PriceBook


def test_book_publish_and_latest_mark():
    b, _ = PriceBook.open(name="EOD", currency="USD", correlation_id=CID)
    b.publish_mark(
        instrument_id="i1",
        unit_price=usd("101.25"),
        as_of="2026-07-17",
        correlation_id=CID,
    )
    assert b.latest_mark("i1") == usd("101.25")
    # newer mark supersedes
    b.publish_mark(
        instrument_id="i1",
        unit_price=usd("102.00"),
        as_of="2026-07-18",
        correlation_id=CID,
    )
    assert b.latest_mark("i1") == usd("102.00")
    assert b.latest_mark("missing") is None


def test_book_mark_currency_mismatch_raises():
    b, _ = PriceBook.open(name="EOD", currency="USD", correlation_id=CID)
    with pytest.raises(PricingDomainError):
        b.publish_mark(
            instrument_id="i1",
            unit_price=Money.of("1.00", "EUR"),
            as_of="d",
            correlation_id=CID,
        )


# --------------------------------------------------------------------- ValuationRun


def test_run_value_and_pnl():
    r, _ = ValuationRun.create(name="book-A", currency="USD", correlation_id=CID)
    r.add_position(
        instrument_id="i1", quantity="10", unit_cost=usd("100.00"), correlation_id=CID
    )
    r.add_position(
        instrument_id="i2", quantity="5", unit_cost=usd("200.00"), correlation_id=CID
    )
    r.value({"i1": usd("101.00"), "i2": usd("199.00")}, correlation_id=CID)
    assert r.state.value == "valued"
    # i1: cost 1000 market 1010 pnl +10 ; i2: cost 1000 market 995 pnl -5
    assert r.net_cost == usd("2000.00")
    assert r.net_market == usd("2005.00")
    assert r.net_pnl == usd("5.00")


def test_run_missing_mark_raises():
    r, _ = ValuationRun.create(name="b", currency="USD", correlation_id=CID)
    r.add_position(
        instrument_id="i1", quantity="10", unit_cost=usd("100.00"), correlation_id=CID
    )
    with pytest.raises(PricingDomainError):
        r.value({}, correlation_id=CID)


def test_run_no_duplicate_position():
    r, _ = ValuationRun.create(name="b", currency="USD", correlation_id=CID)
    r.add_position(
        instrument_id="i1", quantity="1", unit_cost=usd("1.00"), correlation_id=CID
    )
    with pytest.raises(PricingDomainError):
        r.add_position(
            instrument_id="i1", quantity="2", unit_cost=usd("1.00"), correlation_id=CID
        )


def test_run_value_empty_raises():
    r, _ = ValuationRun.create(name="b", currency="USD", correlation_id=CID)
    with pytest.raises(PricingDomainError):
        r.value({}, correlation_id=CID)


def test_run_propose_revaluation_gated():
    r, _ = ValuationRun.create(name="b", currency="USD", correlation_id=CID)
    r.add_position(
        instrument_id="i1", quantity="10", unit_cost=usd("100.00"), correlation_id=CID
    )
    r.value({"i1": usd("101.00")}, correlation_id=CID)
    evt = r.propose_revaluation(runbook_id="RB-PRICING-REVALUE-001", correlation_id=CID)
    assert r.state.value == "revaluation_proposed"
    assert evt.net_pnl == {"amount": "10.00", "currency": "USD"}


def test_run_propose_requires_valued():
    r, _ = ValuationRun.create(name="b", currency="USD", correlation_id=CID)
    with pytest.raises(PricingDomainError):
        r.propose_revaluation(runbook_id="RB-PRICING-REVALUE-001", correlation_id=CID)


def test_run_position_currency_mismatch_raises():
    r, _ = ValuationRun.create(name="b", currency="USD", correlation_id=CID)
    with pytest.raises(PricingDomainError):
        r.add_position(
            instrument_id="i1",
            quantity="1",
            unit_cost=Money.of("1.00", "EUR"),
            correlation_id=CID,
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    r, evt = ValuationRun.create(name="book-A", currency="USD", correlation_id=CID)
    env = evt.envelope()
    assert env["eventType"] == "korenet.pricing.run_created.v1"
    assert env["source"] == "korepricing"
    assert env["correlationId"] == CID
    assert env["payload"]["name"] == "book-A"
    assert env["payload"]["currency"] == "USD"
