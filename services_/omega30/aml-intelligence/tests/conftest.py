"""Shared fixtures for AML Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("AML_LICK_ALLOW_DEV_KEY", "true")

from aml.config import Settings  # noqa: E402
from aml.models import Direction, Subject, Transaction  # noqa: E402
from aml.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


def _tx(i, amt, direction, cp="cp0", day=0):
    return Transaction(
        id=f"t{i}",
        amount=Decimal(str(amt)),
        direction=direction,
        counterparty=cp,
        day=day,
    )


@pytest.fixture
def subjects():
    # CLEAR: a couple of ordinary transactions, no typology.
    clear = Subject(
        account="acc-clear",
        transactions=[
            _tx(1, "500", Direction.CREDIT, "salary"),
            _tx(2, "200", Direction.DEBIT, "rent"),
        ],
    )
    # ALERT: structuring (4 txns in [9000,10000)) + layering pass-through + mule.
    structured = [_tx(i, "9500", Direction.CREDIT, f"src{i}", day=i) for i in range(4)]
    outflows = [
        _tx(100 + i, "9400", Direction.DEBIT, f"dst{i}", day=i) for i in range(4)
    ]
    alert = Subject(
        account="acc-alert",
        riskRating="high",
        muleLinks=4,
        transactions=structured + outflows,
    )
    # MONITOR: smurfing only (fan-in from 6 distinct counterparties), no pass-through.
    smurf = Subject(
        account="acc-monitor",
        transactions=[
            _tx(i, "300", Direction.CREDIT, f"payer{i}", day=0) for i in range(6)
        ],
    )
    return [clear, alert, smurf]
