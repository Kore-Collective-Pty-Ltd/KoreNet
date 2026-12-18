"""Shared pytest fixtures for the liquidity-intelligence service."""

from __future__ import annotations

import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("LIQ_LICK_ALLOW_DEV_KEY", "true")

from liq.config import Settings  # noqa: E402
from liq.models import LiquidityPosition, LiquiditySnapshot  # noqa: E402
from liq.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        lick_allow_dev_key=True,
        lcr_min=1.0,
        nsfr_min=1.0,
        warn_band=0.10,
        intraday_warn_fraction=0.90,
    )


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def snapshot() -> LiquiditySnapshot:
    D = Decimal
    return LiquiditySnapshot(
        positions=[
            # Healthy across all three dimensions.
            LiquidityPosition(
                entity="bank-ok",
                currency="ZAR",
                hqla=D("150"),
                net_outflows_30d=D("100"),
                available_stable_funding=D("200"),
                required_stable_funding=D("100"),
                intraday_buffer=D("100"),
                intraday_projected_peak=D("50"),
            ),
            # LCR breach (0.80 < 1.0).
            LiquidityPosition(
                entity="bank-lcr-breach",
                currency="USD",
                hqla=D("80"),
                net_outflows_30d=D("100"),
                available_stable_funding=D("200"),
                required_stable_funding=D("100"),
                intraday_buffer=D("100"),
                intraday_projected_peak=D("40"),
            ),
            # LCR at-risk (1.05 < 1.10) only.
            LiquidityPosition(
                entity="bank-lcr-atrisk",
                currency="EUR",
                hqla=D("105"),
                net_outflows_30d=D("100"),
                available_stable_funding=D("200"),
                required_stable_funding=D("100"),
                intraday_buffer=D("100"),
                intraday_projected_peak=D("50"),
            ),
            # NSFR breach (0.90 < 1.0) + funding gap.
            LiquidityPosition(
                entity="bank-nsfr-breach",
                currency="GBP",
                hqla=D("200"),
                net_outflows_30d=D("100"),
                available_stable_funding=D("90"),
                required_stable_funding=D("100"),
                intraday_buffer=D("100"),
                intraday_projected_peak=D("40"),
            ),
            # Intraday breach (utilisation 1.20 > 1.0).
            LiquidityPosition(
                entity="bank-intraday",
                currency="ZAR",
                hqla=D("200"),
                net_outflows_30d=D("100"),
                available_stable_funding=D("200"),
                required_stable_funding=D("100"),
                intraday_buffer=D("100"),
                intraday_projected_peak=D("120"),
            ),
        ]
    )
