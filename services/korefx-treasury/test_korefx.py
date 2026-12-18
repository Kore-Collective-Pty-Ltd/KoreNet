"""KoreFX domain aggregates — event-sourced tests (no stubs)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from domain import (
    BookState,
    CardState,
    DealSide,
    DealState,
    DealType,
    FxDeal,
    FxError,
    RateCard,
    TradingBook,
)
from money import Money

CID = "test-corr-id"
TRADE = date(2026, 7, 15)


# --------------------------------------------------------------- FxDeal


def _quote(**over):
    kw = dict(
        pair="EURUSD",
        side="buy",
        notional=Money.of("1000000.00", "EUR"),
        rate="1.0875",
        trade_date=TRADE,
        tenor="SPOT",
        correlation_id=CID,
    )
    kw.update(over)
    return FxDeal.quote(**kw)


def test_quote_computes_counter_and_value_date():
    deal, evt = _quote()
    assert deal.state == DealState.QUOTED
    assert deal.deal_type == DealType.SPOT
    assert deal.counter_amount == Money.of("1087500.00", "USD")
    assert deal.value_date == date(2026, 7, 17)  # T+2
    assert evt.event_type == "korenet.fx.fx_deal_quoted.v1"


def test_quote_forward_sets_type_and_tenor():
    deal, _ = _quote(tenor="3M")
    assert deal.deal_type == DealType.FORWARD
    assert deal.tenor == "3M"


def test_quote_notional_currency_must_match_base():
    with pytest.raises(FxError):
        _quote(notional=Money.of("1000.00", "USD"))  # base is EUR


def test_quote_rejects_bad_side():
    with pytest.raises(FxError):
        _quote(side="hold")


def test_quote_rejects_nonpositive_notional():
    with pytest.raises(FxError):
        _quote(notional=Money.zero("EUR"))


def test_quote_rejects_float_rate_via_money_guard():
    with pytest.raises(FxError):
        _quote(rate=1.0875)  # float rate


def test_deal_lifecycle_to_settlement_proposed():
    deal, e0 = _quote()
    e1 = deal.book(correlation_id=CID)
    e2 = deal.confirm(external_reference="CP-REF-1", correlation_id=CID)
    e3 = deal.propose_settlement(runbook_id="RB-FX-DEAL-SETTLE-001", correlation_id=CID)
    assert deal.state == DealState.SETTLEMENT_PROPOSED
    assert deal.runbook_id == "RB-FX-DEAL-SETTLE-001"
    assert e3.counter_amount == deal.counter_amount.to_dict()
    # rehydrate matches live
    rebuilt = FxDeal.rehydrate(deal.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == deal.snapshot()


def test_cannot_confirm_unbooked():
    deal, _ = _quote()
    with pytest.raises(FxError):
        deal.confirm(correlation_id=CID)


def test_settlement_only_from_confirmed():
    deal, _ = _quote()
    deal.book(correlation_id=CID)
    with pytest.raises(FxError):
        deal.propose_settlement(runbook_id="RB", correlation_id=CID)


def test_cancel_before_confirm_only():
    deal, _ = _quote()
    deal.book(correlation_id=CID)
    deal.cancel(reason="pulled", correlation_id=CID)
    assert deal.state == DealState.CANCELLED
    deal2, _ = _quote()
    deal2.book(correlation_id=CID)
    deal2.confirm(correlation_id=CID)
    with pytest.raises(FxError):
        deal2.cancel(reason="too late", correlation_id=CID)


def test_settlement_is_propose_only_terminal():
    deal, _ = _quote()
    deal.book(correlation_id=CID)
    deal.confirm(correlation_id=CID)
    deal.propose_settlement(runbook_id="RB", correlation_id=CID)
    # no further transition executes value movement
    with pytest.raises(FxError):
        deal.propose_settlement(runbook_id="RB", correlation_id=CID)


# --------------------------------------------------------------- TradingBook


def _confirmed_deal(**over):
    deal, _ = _quote(**over)
    deal.book(correlation_id=CID)
    deal.confirm(correlation_id=CID)
    return deal


def test_book_apply_deal_shifts_positions():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    deal = _confirmed_deal()  # buy 1,000,000 EUR @ 1.0875 -> +EUR / -USD
    book.apply_deal(deal=deal, correlation_id=CID)
    assert book.positions["EUR"] == Decimal("1000000.00")
    assert book.positions["USD"] == Decimal("-1087500.00")


def test_book_sell_side_positions():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    deal = _confirmed_deal(side="sell")  # sell EUR -> -EUR / +USD
    book.apply_deal(deal=deal, correlation_id=CID)
    assert book.positions["EUR"] == Decimal("-1000000.00")
    assert book.positions["USD"] == Decimal("1087500.00")


def test_book_limit_breach_fails_closed():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    book.set_limit(currency="EUR", limit="500000", correlation_id=CID)
    deal = _confirmed_deal()  # +1,000,000 EUR exceeds 500,000 limit
    with pytest.raises(FxError):
        book.apply_deal(deal=deal, correlation_id=CID)
    # position was NOT recorded
    assert "EUR" not in book.positions or book.positions.get("EUR") == Decimal(0)


def test_book_limit_within_bounds_ok():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    book.set_limit(currency="EUR", limit="1000000", correlation_id=CID)
    book.set_limit(currency="USD", limit="2000000", correlation_id=CID)
    deal = _confirmed_deal()
    book.apply_deal(deal=deal, correlation_id=CID)
    assert book.positions["EUR"] == Decimal("1000000.00")


def test_book_only_confirmed_deal_applies():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    deal, _ = _quote()  # only QUOTED
    with pytest.raises(FxError):
        book.apply_deal(deal=deal, correlation_id=CID)


def test_book_rebalance_propose_only():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    book.apply_deal(deal=_confirmed_deal(), correlation_id=CID)
    positions_before = dict(book.positions)
    evt = book.propose_rebalance(
        runbook_id="RB-FX-BOOK-REBALANCE-001", correlation_id=CID
    )
    assert "EUR" in evt.positions
    # positions unchanged by a proposal
    assert book.positions == positions_before


def test_book_rebalance_flat_raises():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    with pytest.raises(FxError):
        book.propose_rebalance(runbook_id="RB", correlation_id=CID)


def test_book_suspend_blocks_apply_then_reactivate():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    book.suspend(reason="eod", correlation_id=CID)
    assert book.state == BookState.SUSPENDED
    with pytest.raises(FxError):
        book.apply_deal(deal=_confirmed_deal(), correlation_id=CID)
    book.reactivate(correlation_id=CID)
    assert book.state == BookState.ACTIVE


def test_book_limit_negative_rejected():
    book, _ = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    with pytest.raises(FxError):
        book.set_limit(currency="EUR", limit="-1", correlation_id=CID)


def test_book_rehydrate_matches():
    book, e0 = TradingBook.open(name="G10", base_currency="USD", correlation_id=CID)
    e1 = book.set_limit(currency="EUR", limit="5000000", correlation_id=CID)
    e2 = book.apply_deal(deal=_confirmed_deal(), correlation_id=CID)
    rebuilt = TradingBook.rehydrate(book.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == book.snapshot()


# --------------------------------------------------------------- RateCard


def test_ratecard_lifecycle_and_cross_rate():
    card, e0 = RateCard.create(
        name="London Close", base_currency="USD", correlation_id=CID
    )
    e1 = card.add_quote(pair="EURUSD", rate="1.20", correlation_id=CID)
    e2 = card.add_quote(pair="GBPUSD", rate="1.50", correlation_id=CID)
    e3 = card.publish(correlation_id=CID)
    assert card.state == CardState.PUBLISHED
    # direct
    assert card.rate_for("EURUSD") == Decimal("1.20")
    # derived cross EUR/GBP = 1.20/1.50 = 0.8
    assert card.rate_for("EURGBP") == Decimal("0.8")
    rebuilt = RateCard.rehydrate(card.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == card.snapshot()


def test_ratecard_publish_requires_quotes():
    card, _ = RateCard.create(name="Empty", base_currency="USD", correlation_id=CID)
    with pytest.raises(FxError):
        card.publish(correlation_id=CID)


def test_ratecard_quote_only_in_draft():
    card, _ = RateCard.create(name="C", base_currency="USD", correlation_id=CID)
    card.add_quote(pair="EURUSD", rate="1.2", correlation_id=CID)
    card.publish(correlation_id=CID)
    with pytest.raises(FxError):
        card.add_quote(pair="GBPUSD", rate="1.5", correlation_id=CID)


def test_ratecard_supersede_only_published():
    card, _ = RateCard.create(name="C", base_currency="USD", correlation_id=CID)
    with pytest.raises(FxError):
        card.supersede(reason="x", correlation_id=CID)
    card.add_quote(pair="EURUSD", rate="1.2", correlation_id=CID)
    card.publish(correlation_id=CID)
    card.supersede(reason="stale", correlation_id=CID)
    assert card.state == CardState.SUPERSEDED


def test_ratecard_rejects_bad_quote():
    card, _ = RateCard.create(name="C", base_currency="USD", correlation_id=CID)
    with pytest.raises(FxError):
        card.add_quote(pair="EURUSD", rate="0", correlation_id=CID)


def test_envelope_shape():
    _, evt = _quote()
    env = evt.envelope()
    assert env["eventType"] == "korenet.fx.fx_deal_quoted.v1"
    assert env["source"] == "korefx-treasury"
    assert env["payload"]["pair"] == "EURUSD"
    assert env["payload"]["rate"] == "1.0875"
