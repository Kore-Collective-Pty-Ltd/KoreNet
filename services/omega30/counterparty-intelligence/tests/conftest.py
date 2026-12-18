"""Shared fixtures for Counterparty & Credit Risk Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("CPTY_LICK_ALLOW_DEV_KEY", "true")

from cpty.config import Settings  # noqa: E402
from cpty.models import Counterparty  # noqa: E402
from cpty.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def counterparties():
    return [
        # ALERT: over limit (breach) + 3-notch downgrade + single-name share.
        Counterparty(
            name="AlphaBank",
            exposure=Decimal("120"),
            limit=Decimal("100"),
            rating="BBB",
            prior_rating="A",
        ),
        # MONITOR: near-limit (0.95) + single-name share + on-watch.
        Counterparty(
            name="BetaCorp",
            exposure=Decimal("95"),
            limit=Decimal("100"),
            rating="BBB",
            prior_rating="BBB",
            on_watch=True,
        ),
        # CLEAR: low utilisation, no signals.
        Counterparty(
            name="GammaLtd",
            exposure=Decimal("10"),
            limit=Decimal("100"),
            rating="A",
        ),
        Counterparty(
            name="DeltaSA",
            exposure=Decimal("5"),
            limit=Decimal("50"),
            rating="AA",
        ),
    ]


@pytest.fixture
def diversified():
    # 10 equal, low-utilisation lines -> no per-name and no concentration breach.
    return [
        Counterparty(
            name=f"CP{i}",
            exposure=Decimal("20"),
            limit=Decimal("100"),
            rating="A",
        )
        for i in range(10)
    ]
