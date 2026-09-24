"""Tests for Omega777 Smart Routing Engine."""

from decimal import Decimal

import pytest

from services.routing_engine import SmartRoutingEngine, VenueBook


def test_single_venue_route():
    engine = SmartRoutingEngine()
    books = [
        VenueBook("binance", Decimal("1.00"), Decimal("1.01"), Decimal("5_000_000"), Decimal("5_000_000"), 10, 5),
    ]
    plan = engine.compute_route("sell", Decimal("1_000_000"), books)

    assert plan.venue_count == 1
    assert not plan.is_split
    assert plan.total_size_usd == Decimal("1_000_000")


def test_split_across_venues():
    """Example: 1M order split across Binance(600K), Kraken(300K), Bybit(200K)."""
    engine = SmartRoutingEngine()
    books = [
        VenueBook("binance", Decimal("1.00"), Decimal("1.01"), Decimal("600_000"), Decimal("600_000"), 10, 5),
        VenueBook("kraken", Decimal("0.99"), Decimal("1.02"), Decimal("300_000"), Decimal("300_000"), 15, 10),
        VenueBook("bybit", Decimal("0.98"), Decimal("1.03"), Decimal("200_000"), Decimal("200_000"), 12, 8),
    ]
    plan = engine.compute_route("sell", Decimal("1_000_000"), books)

    assert plan.is_split
    assert plan.venue_count >= 2
    # Total filled should be ≤ requested (limited by depth)
    assert plan.total_size_usd <= Decimal("1_000_000")


def test_no_venues_raises():
    engine = SmartRoutingEngine()
    with pytest.raises(ValueError, match="no venue books"):
        engine.compute_route("buy", Decimal("100"), [])
