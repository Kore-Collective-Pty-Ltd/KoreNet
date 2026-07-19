"""Shared fixtures for Liquidity Risk Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("LIQ_LICK_ALLOW_DEV_KEY", "true")

from liq.config import Settings  # noqa: E402
from liq.models import LiquidityPosition  # noqa: E402
from liq.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


def _d(v) -> Decimal:
    return Decimal(str(v))


@pytest.fixture
def positions():
    # HEALTHY: LCR 2.00, NSFR 2.00, intraday headroom +90.
    healthy = LiquidityPosition(
        entity="treasury",
        currency="USD",
        hqla=_d(200),
        net_outflows_30d=_d(100),
        available_stable_funding=_d(200),
        required_stable_funding=_d(100),
        intraday_opening_balance=_d(100),
        intraday_expected_inflows=_d(50),
        intraday_expected_outflows=_d(30),
        intraday_peak_usage=_d(20),
        buffer_floor=_d(10),
    )
    # WATCH: LCR 1.05 (in [min, warn) band); NSFR/intraday healthy.
    watch = LiquidityPosition(
        entity="markets",
        currency="EUR",
        hqla=_d(105),
        net_outflows_30d=_d(100),
        available_stable_funding=_d(150),
        required_stable_funding=_d(100),
        intraday_opening_balance=_d(50),
        intraday_expected_inflows=_d(10),
        intraday_expected_outflows=_d(10),
        intraday_peak_usage=_d(5),
        buffer_floor=_d(10),
    )
    # BREACH: LCR 0.80, NSFR 0.80, intraday headroom -20.
    breach = LiquidityPosition(
        entity="em-desk",
        currency="ZAR",
        hqla=_d(80),
        net_outflows_30d=_d(100),
        available_stable_funding=_d(80),
        required_stable_funding=_d(100),
        intraday_opening_balance=_d(10),
        intraday_expected_inflows=_d(5),
        intraday_expected_outflows=_d(20),
        intraday_peak_usage=_d(10),
        buffer_floor=_d(5),
    )
    return [healthy, watch, breach]
