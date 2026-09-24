"""Shared fixtures for Sanctions & Watchlist Screening Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("SANC_LICK_ALLOW_DEV_KEY", "true")

from sanc.config import Settings  # noqa: E402
from sanc.models import Party, WatchlistEntry, WatchlistSource  # noqa: E402
from sanc.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def watchlist():
    return [
        WatchlistEntry(
            id="ofac-1",
            name="Ivan Petrov",
            source=WatchlistSource.OFAC,
            program="SDN",
            country="RU",
        ),
        WatchlistEntry(
            id="un-1",
            name="John Smith",
            source=WatchlistSource.UN,
            program="UNSC",
        ),
    ]


@pytest.fixture
def parties():
    # HIT: exact normalized name match to the OFAC entry -> TRUE.
    hit = Party(id="party-hit", name="Ivan Petrov", country="RU")
    # REVIEW: 2-of-3 token overlap with the UN entry -> Dice 80.00 -> POTENTIAL.
    review = Party(id="party-review", name="John A Smith")
    # CLEAR: no token overlap with any entry -> below the match floor.
    clear = Party(id="party-clear", name="Zorro Nemo")
    return [hit, review, clear]
