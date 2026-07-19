"""Shared fixtures for Liquidity Risk Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("LIQ_LICK_ALLOW_DEV_KEY", "true")

from liq.config import Settings  # noqa: E402
from liq.models import CurrencyBucket, Flow, FlowDirection  # noqa: E402
from liq.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def buckets():
    # CLEAR: healthy ratios (unbounded LCR/NSFR), no buffer floor, no prior breaches.
    clear = CurrencyBucket(
        currency="EUR",
        tier="standard",
        knownBreaches=0,
        hqla=Decimal("1000000"),
        netOutflows30d=Decimal("0"),
        availableStableFunding=Decimal("1000000"),
        requiredStableFunding=Decimal("0"),
        minBuffer=Decimal("0"),
        openingBuffer=Decimal("500000"),
        flows=[
            Flow(
                id="clear-in",
                category="WHOLESALE",
                direction=FlowDirection.INFLOW,
                amount=Decimal("200000"),
                expectedHour=9,
                venue="RTGS",
            ),
            Flow(
                id="clear-out",
                category="RETAIL",
                direction=FlowDirection.OUTFLOW,
                amount=Decimal("100000"),
                expectedHour=11,
                venue="RTGS",
            ),
        ],
    )
    # ALERT: lcr-breach(35) + buffer-breach(25) + funding-gap(30) = 90 (NSFR clear).
    alert = CurrencyBucket(
        currency="USD",
        tier="critical",
        knownBreaches=4,
        hqla=Decimal("800000"),
        netOutflows30d=Decimal("1000000"),
        availableStableFunding=Decimal("1200000"),
        requiredStableFunding=Decimal("1000000"),
        minBuffer=Decimal("500000"),
        openingBuffer=Decimal("100000"),
        flows=[
            Flow(
                id=f"alert-out-{i}",
                category="WHOLESALE",
                direction=FlowDirection.OUTFLOW,
                amount=Decimal("300000"),
                expectedHour=10 + i,
                venue="RTGS",
            )
            for i in range(4)
        ],
    )
    # MONITOR: nsfr-breach(30) only.
    monitor = CurrencyBucket(
        currency="GBP",
        tier="standard",
        knownBreaches=0,
        hqla=Decimal("500000"),
        netOutflows30d=Decimal("0"),
        availableStableFunding=Decimal("800000"),
        requiredStableFunding=Decimal("1000000"),
        minBuffer=Decimal("0"),
        openingBuffer=Decimal("300000"),
        flows=[
            Flow(
                id="mon-in",
                category="SECURED",
                direction=FlowDirection.INFLOW,
                amount=Decimal("50000"),
                expectedHour=9,
                venue="CHAPS",
            ),
            Flow(
                id="mon-out",
                category="RETAIL",
                direction=FlowDirection.OUTFLOW,
                amount=Decimal("40000"),
                expectedHour=14,
                venue="CHAPS",
            ),
        ],
    )
    return [clear, alert, monitor]
