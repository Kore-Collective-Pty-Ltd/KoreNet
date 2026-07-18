"""Shared fixtures for TOS tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("TOS_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("TOS_AUTH_ENFORCE", "false")

from tos.models import (  # noqa: E402
    Account,
    AccountType,
    Direction,
    FxRate,
    Obligation,
    TreasurySnapshot,
)


@pytest.fixture
def snapshot() -> TreasurySnapshot:
    return TreasurySnapshot(
        baseCurrency="USD",
        accounts=[
            Account(
                id="acc:usd-nostro",
                type=AccountType.NOSTRO,
                currency="USD",
                balance=Decimal("100000000"),
                available=Decimal("80000000"),
                creditLine=Decimal("10000000"),
                institutionBic="IRVTUS3N",
                isHqla=True,
            ),
            Account(
                id="acc:eur-nostro",
                type=AccountType.NOSTRO,
                currency="EUR",
                balance=Decimal("50000000"),
                available=Decimal("40000000"),
                institutionBic="DEUTDEFF",
                isHqla=True,
            ),
            Account(
                id="acc:zar-ops",
                type=AccountType.OPERATIONAL,
                currency="ZAR",
                balance=Decimal("200000000"),
                available=Decimal("150000000"),
                institutionBic="FIRNZAJJ",
                isHqla=False,
            ),
        ],
        obligations=[
            Obligation(
                id="ob:1",
                currency="USD",
                amount=Decimal("90000000"),
                direction=Direction.OUTFLOW,
                dueInHours=6,
                counterparty="CITIUS33",
            ),
            Obligation(
                id="ob:2",
                currency="ZAR",
                amount=Decimal("400000000"),
                direction=Direction.OUTFLOW,
                dueInHours=3,
                counterparty="SBZAZAJJ",
            ),
            Obligation(
                id="ob:3",
                currency="EUR",
                amount=Decimal("10000000"),
                direction=Direction.INFLOW,
                dueInHours=12,
                counterparty="DEUTDEFF",
            ),
        ],
        fxRates=[
            FxRate(pair="EUR/USD", rate=Decimal("1.08")),  # 1 EUR = 1.08 USD
            FxRate(pair="USD/ZAR", rate=Decimal("18.0")),  # 1 USD = 18 ZAR
        ],
    )
