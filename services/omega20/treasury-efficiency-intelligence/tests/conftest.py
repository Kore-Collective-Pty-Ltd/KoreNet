"""Shared fixtures for Treasury Efficiency Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("TEI_LICK_ALLOW_DEV_KEY", "true")

from tei.config import Settings  # noqa: E402
from tei.models import Account, Corridor  # noqa: E402
from tei.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def accounts():
    return [
        # OPTIMAL: idle exactly at materiality but recently moved + yielding well.
        Account(
            name="ops-usd",
            currency="USD",
            balance=Decimal("1000000"),
            committed=Decimal("200000"),
            minOperating=Decimal("700000"),
            yieldBps=400,
            idleDays=2,
        ),
        # IDLE: large idle balance sitting 30 days.
        Account(
            name="reserve-zar",
            currency="ZAR",
            balance=Decimal("5000000"),
            committed=Decimal("0"),
            minOperating=Decimal("1000000"),
            yieldBps=350,
            idleDays=30,
        ),
        # UNDERYIELDING: material idle, recent, but yield far below benchmark.
        Account(
            name="savings-eur",
            currency="EUR",
            balance=Decimal("2000000"),
            committed=Decimal("0"),
            minOperating=Decimal("500000"),
            yieldBps=50,
            idleDays=3,
        ),
        # OPTIMAL: idle below materiality.
        Account(
            name="petty-gbp",
            currency="GBP",
            balance=Decimal("50000"),
            committed=Decimal("0"),
            minOperating=Decimal("40000"),
            yieldBps=0,
            idleDays=90,
        ),
    ]


@pytest.fixture
def corridors():
    return [
        # INEFFICIENT: +40bps over benchmark, material overspend.
        Corridor(
            name="za-us",
            pair="ZAR->USD",
            monthlyVolume=Decimal("10000000"),
            costBps=80,
            benchmarkBps=40,
        ),
        # EFFICIENT: +5bps within tolerance.
        Corridor(
            name="us-eu",
            pair="USD->EUR",
            monthlyVolume=Decimal("8000000"),
            costBps=20,
            benchmarkBps=15,
        ),
    ]
