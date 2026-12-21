"""Shared fixtures for Market Abuse Surveillance Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("SURV_LICK_ALLOW_DEV_KEY", "true")

from surv.config import Settings  # noqa: E402
from surv.models import (  # noqa: E402
    Order,
    OrderAction,
    Participant,
    Side,
    TradePrint,
)
from surv.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def participants():
    # p-wash: self-cross between controlled/linked accounts -> wash-trade.
    wash = Participant(
        account="p-wash",
        linkedAccounts=["p-wash-b"],
        orders=[],
        trades=[
            TradePrint(
                id="t1",
                symbol="KREX",
                price=Decimal("10"),
                qty=Decimal("500"),
                buyAccount="p-wash",
                sellAccount="p-wash-b",
                seq=1,
            )
        ],
    )
    # p-spoof: 4 large NEW orders, all cancelled without fill -> spoofing.
    spoof_orders = []
    for i in range(4):
        spoof_orders.append(
            Order(
                id=f"o{i}",
                account="p-spoof",
                symbol="KREX",
                side=Side.BUY,
                price=Decimal("9"),
                qty=Decimal("5000"),
                action=OrderAction.NEW,
                seq=10 + i,
            )
        )
        spoof_orders.append(
            Order(
                id=f"o{i}",
                account="p-spoof",
                symbol="KREX",
                side=Side.BUY,
                price=Decimal("9"),
                qty=Decimal("5000"),
                action=OrderAction.CANCEL,
                seq=20 + i,
            )
        )
    spoof = Participant(account="p-spoof", orders=spoof_orders, trades=[])
    # p-clean: one small order that fills, one trade -> CLEAR.
    clean = Participant(
        account="p-clean",
        orders=[
            Order(
                id="c1",
                account="p-clean",
                symbol="KREX",
                side=Side.BUY,
                price=Decimal("10"),
                qty=Decimal("10"),
                action=OrderAction.NEW,
                seq=1,
            ),
            Order(
                id="c1",
                account="p-clean",
                symbol="KREX",
                side=Side.BUY,
                price=Decimal("10"),
                qty=Decimal("10"),
                action=OrderAction.FILL,
                seq=2,
            ),
        ],
        trades=[
            TradePrint(
                id="tc",
                symbol="KREX",
                price=Decimal("10"),
                qty=Decimal("10"),
                buyAccount="p-clean",
                sellAccount="market-maker",
                seq=3,
            )
        ],
    )
    return [wash, spoof, clean]
