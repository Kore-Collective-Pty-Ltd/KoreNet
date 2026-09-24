"""Tests for Omega777 NAV Oracle."""

from decimal import Decimal

import pytest

from services.nav_oracle import NAVOracle, ReserveSnapshot


def test_nav_calculation():
    oracle = NAVOracle()
    snapshot = ReserveSnapshot(
        fiat_reserves_usd=Decimal("40_000_000"),
        btc_value_usd=Decimal("30_000_000"),
        gold_value_usd=Decimal("15_000_000"),
        bond_value_usd=Decimal("15_000_000"),
        circulating_supply=Decimal("100_000_000"),
    )
    oracle.update_reserves(snapshot)

    assert oracle.current_nav == Decimal("1")  # 100M / 100M = 1.0


def test_nav_non_peg():
    """NAV is NOT a peg — it reflects actual reserves."""
    oracle = NAVOracle()
    snapshot = ReserveSnapshot(
        fiat_reserves_usd=Decimal("50_000_000"),
        btc_value_usd=Decimal("40_000_000"),
        gold_value_usd=Decimal("20_000_000"),
        bond_value_usd=Decimal("10_000_000"),
        circulating_supply=Decimal("100_000_000"),
    )
    oracle.update_reserves(snapshot)

    # NAV = 120M / 100M = 1.20 — NOT pegged to $1
    assert oracle.current_nav == Decimal("1.2")


def test_nav_staleness():
    oracle = NAVOracle(staleness_threshold_s=0)
    snapshot = ReserveSnapshot(
        fiat_reserves_usd=Decimal("10"),
        circulating_supply=Decimal("10"),
    )
    oracle.update_reserves(snapshot)
    assert oracle.is_stale  # threshold=0 means always stale


def test_zero_supply_rejected():
    oracle = NAVOracle()
    with pytest.raises(ValueError):
        oracle.update_reserves(ReserveSnapshot(circulating_supply=Decimal("0")))
