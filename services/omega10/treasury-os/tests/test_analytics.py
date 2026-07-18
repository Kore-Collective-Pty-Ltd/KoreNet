"""Tests for FX conversion and treasury analytics."""

from __future__ import annotations

from decimal import Decimal

import pytest
from tos.analytics import TreasuryAnalyzer
from tos.config import get_settings
from tos.fx import FxConverter, FxError
from tos.models import FxRate


def test_fx_same_currency_identity():
    fx = FxConverter([], "USD")
    assert fx.to_base(Decimal("100"), "USD") == Decimal("100")


def test_fx_direct_and_inverse():
    fx = FxConverter(
        [
            FxRate(pair="EUR/USD", rate=Decimal("1.08")),
            FxRate(pair="USD/ZAR", rate=Decimal("18.0")),
        ],
        "USD",
    )
    # EUR -> USD = 1.08 per EUR
    assert fx.to_base(Decimal("1000000"), "EUR") == Decimal("1080000.00")
    # ZAR -> USD = 1/18 per ZAR
    assert fx.to_base(Decimal("18000000"), "ZAR") == Decimal("1000000.00")


def test_fx_missing_rate_fails_closed():
    fx = FxConverter([], "USD")
    with pytest.raises(FxError):
        fx.to_base(Decimal("100"), "GBP")


def _fx(snapshot):
    return FxConverter(snapshot.fx_rates, "USD")


def test_positions(snapshot):
    a = TreasuryAnalyzer(get_settings())
    positions = {p.currency: p for p in a.positions(snapshot, _fx(snapshot))}
    # USD net = 100M balance + 0 inflow - 90M outflow = 10M
    assert positions["USD"].net_position == Decimal("10000000.00")
    assert positions["USD"].net_position_base == Decimal("10000000.00")
    # ZAR net = 200M - 400M = -200M ZAR; base = -200M / 18
    assert positions["ZAR"].net_position == Decimal("-200000000.00")
    assert positions["ZAR"].net_position_base < 0


def test_liquidity_coverage(snapshot):
    a = TreasuryAnalyzer(get_settings())
    cov = a.liquidity_coverage(snapshot, _fx(snapshot))
    # HQLA = USD 80M + EUR 40M*1.08 = 123.2M (ZAR excluded, not HQLA)
    assert cov.available_hqla_base == Decimal("123200000.00")
    # stressed = (USD 90M + ZAR 400M/18=22,222,222.22) * 1.15
    assert cov.stressed_outflow_base > Decimal("120000000")
    assert isinstance(cov.compliant, bool)


def test_funding_gaps(snapshot):
    a = TreasuryAnalyzer(get_settings())
    gaps = {g.currency: g for g in a.funding_gaps(snapshot, _fx(snapshot))}
    assert gaps["USD"].shortfall is True  # 80M avail - 90M outflow
    assert gaps["ZAR"].shortfall is True  # 150M avail - 400M outflow
    assert gaps["EUR"].shortfall is False  # 40M + 10M inflow


def test_concentration(snapshot):
    a = TreasuryAnalyzer(get_settings())
    risks = a.concentration(snapshot, _fx(snapshot))
    ccy = [r for r in risks if r.dimension == "currency"]
    assert ccy
    # USD is the largest available-liquidity currency in base terms.
    top = max(ccy, key=lambda r: r.exposure_base)
    assert top.key == "USD"
