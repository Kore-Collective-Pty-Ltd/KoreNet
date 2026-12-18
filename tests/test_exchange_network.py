"""Tests for the LIFE Exchange Network (E035 / E037 / E038).

Covers services/shared/exchange_network.py over the monetary ledger.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import exchange_network as ex  # noqa: E402
import koreid  # noqa: E402
import monetary_ledger as ml  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("ACC", "LEDGER", {"a": n}, when=FIXED)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, d):
        self.t = self.t + d


def _ledger(clock=None):
    return ml.MonetaryLedger("LIFE", 10_000_000, clock=clock or (lambda: FIXED))


# ---- escrow / DvP (E038) --------------------------------------------------


def test_escrow_open_locks_buyer_funds():
    led = _ledger()
    buyer, seller = _kid("buyer"), _kid("seller")
    led.mint(buyer, "100.00", "c0")
    esc = ex.EscrowService(led, clock=lambda: FIXED)
    e = esc.open(buyer, seller, "40.00", "c1")
    assert led.balance(buyer) == Decimal("60.00")
    assert led.balance(e.account) == Decimal("40.00")
    assert e.status == "FUNDED"


def test_escrow_release_pays_seller():
    led = _ledger()
    buyer, seller = _kid("buyer"), _kid("seller")
    led.mint(buyer, "100.00", "c0")
    esc = ex.EscrowService(led, clock=lambda: FIXED)
    e = esc.open(buyer, seller, "40.00", "c1")
    esc.release(e.id)
    assert led.balance(seller) == Decimal("40.00")
    assert led.balance(e.account) == Decimal("0.00")
    assert esc.get(e.id).status == "RELEASED"
    assert led.validate() is True  # value conserved end-to-end


def test_escrow_refund_returns_buyer():
    led = _ledger()
    buyer, seller = _kid("buyer"), _kid("seller")
    led.mint(buyer, "100.00", "c0")
    esc = ex.EscrowService(led, clock=lambda: FIXED)
    e = esc.open(buyer, seller, "40.00", "c1")
    esc.refund(e.id, "cancelled")
    assert led.balance(buyer) == Decimal("100.00")
    assert esc.get(e.id).status == "REFUNDED"


def test_escrow_insufficient_funds_rejected():
    led = _ledger()
    buyer, seller = _kid("buyer"), _kid("seller")
    led.mint(buyer, "10.00", "c0")
    esc = ex.EscrowService(led, clock=lambda: FIXED)
    with pytest.raises(ex.ExchangeError, match="insufficient"):
        esc.open(buyer, seller, "40.00", "c1")


def test_escrow_double_release_rejected():
    led = _ledger()
    buyer, seller = _kid("buyer"), _kid("seller")
    led.mint(buyer, "100.00", "c0")
    esc = ex.EscrowService(led, clock=lambda: FIXED)
    e = esc.open(buyer, seller, "40.00", "c1")
    esc.release(e.id)
    with pytest.raises(ex.ExchangeError, match="not FUNDED"):
        esc.release(e.id)


def test_escrow_expiry_auto_refunds():
    clock = _Clock(FIXED)
    led = _ledger(clock)
    buyer, seller = _kid("buyer"), _kid("seller")
    led.mint(buyer, "100.00", "c0")
    esc = ex.EscrowService(led, clock=clock)
    e = esc.open(buyer, seller, "40.00", "c1", ttl=timedelta(hours=1))
    clock.advance(timedelta(hours=2))
    esc.expire_if_due(e.id)
    assert esc.get(e.id).status == "REFUNDED"
    assert led.balance(buyer) == Decimal("100.00")


# ---- marketplace (E035) ---------------------------------------------------


def _market(clock=None):
    clock = clock or (lambda: FIXED)
    led = _ledger(clock)
    esc = ex.EscrowService(led, clock=clock)
    mkt = ex.Marketplace(esc, clock=clock)
    return mkt, esc, led


def test_marketplace_order_and_fulfill():
    mkt, esc, led = _market()
    seller, buyer = _kid("seller"), _kid("buyer")
    led.mint(buyer, "500.00", "c0")
    listing = mkt.list_item(seller, "Consulting hour", "150.00", "LIFE")
    order = mkt.order(listing.id, buyer, "corr-1")
    assert led.balance(buyer) == Decimal("350.00")  # locked in escrow
    mkt.fulfill(order.id)
    assert led.balance(seller) == Decimal("150.00")
    assert mkt.get_order(order.id).status == "FULFILLED"


def test_marketplace_cancel_refunds():
    mkt, esc, led = _market()
    seller, buyer = _kid("seller"), _kid("buyer")
    led.mint(buyer, "500.00", "c0")
    listing = mkt.list_item(seller, "Item", "100.00", "LIFE")
    order = mkt.order(listing.id, buyer, "corr-1")
    mkt.cancel(order.id, "changed mind")
    assert led.balance(buyer) == Decimal("500.00")
    assert mkt.get_order(order.id).status == "CANCELLED"


def test_marketplace_cannot_order_own_listing():
    mkt, esc, led = _market()
    seller = _kid("seller")
    led.mint(seller, "500.00", "c0")
    listing = mkt.list_item(seller, "Item", "100.00", "LIFE")
    with pytest.raises(ex.ExchangeError, match="own listing"):
        mkt.order(listing.id, seller, "corr-1")


def test_marketplace_reputation_gate():
    clock = lambda: FIXED
    led = _ledger(clock)
    esc = ex.EscrowService(led, clock=clock)
    scores = {}
    mkt = ex.Marketplace(
        esc,
        min_reputation=Decimal("500"),
        reputation_fn=lambda e: scores.get(e, Decimal("0")),
        clock=clock,
    )
    seller = _kid("seller")
    scores[seller] = Decimal("600")
    # low-rep seller blocked
    low = _kid("low")
    scores[low] = Decimal("100")
    with pytest.raises(ex.ExchangeError, match="reputation"):
        mkt.list_item(low, "Item", "10.00", "LIFE")
    # high-rep seller allowed
    listing = mkt.list_item(seller, "Item", "10.00", "LIFE")
    assert listing.id.startswith("KID-LSTNG-EXCHANGE-")


def test_marketplace_price_validation():
    mkt, esc, led = _market()
    seller = _kid("seller")
    with pytest.raises(ex.ExchangeError, match="price"):
        mkt.list_item(seller, "Item", "0", "LIFE")


# ---- matching engine (E037) -----------------------------------------------


def test_match_best_cheapest_offer():
    eng = ex.MatchingEngine(clock=lambda: FIXED)
    p1, p2 = _kid("p1"), _kid("p2")
    borrower = _kid("borrower")
    eng.add_offer(p1, "1000.00", max_rate_bps=500)
    eng.add_offer(p2, "1000.00", max_rate_bps=300)  # cheaper
    need = eng.add_need(borrower, "800.00", offered_rate_bps=250)
    m = eng.match(need.id)
    assert m is not None
    assert m.offer_id not in eng._offers  # matched offer consumed
    assert m.rate_bps == 250  # min(offer max, need offered)


def test_match_none_when_incompatible():
    eng = ex.MatchingEngine(clock=lambda: FIXED)
    p1 = _kid("p1")
    borrower = _kid("borrower")
    eng.add_offer(p1, "100.00", max_rate_bps=100)
    need = eng.add_need(borrower, "500.00", offered_rate_bps=50)  # too big
    assert eng.match(need.id) is None


def test_match_consumes_capital():
    eng = ex.MatchingEngine(clock=lambda: FIXED)
    p1 = _kid("p1")
    b1, b2 = _kid("b1"), _kid("b2")
    eng.add_offer(p1, "1000.00", max_rate_bps=500)
    n1 = eng.add_need(b1, "600.00", offered_rate_bps=100)
    n2 = eng.add_need(b2, "600.00", offered_rate_bps=100)
    assert eng.match(n1.id) is not None
    # offer consumed, second need cannot match
    assert eng.match(n2.id) is None
