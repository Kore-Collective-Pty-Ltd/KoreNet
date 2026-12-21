"""Shared fixtures for Settlement Reconciliation Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("RECON_LICK_ALLOW_DEV_KEY", "true")

from recon.config import Settings  # noqa: E402
from recon.models import Entry, ReconAccount  # noqa: E402
from recon.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


def _e(ref, amt, day=1, age=0):
    return Entry(reference=ref, amount=Decimal(str(amt)), valueDateDay=day, ageDays=age)


@pytest.fixture
def accounts():
    # RECONCILED: our == their.
    reconciled = ReconAccount(
        account="nostro-usd-citi",
        currency="USD",
        kind="nostro",
        ourEntries=[_e("A", "100"), _e("B", "200")],
        theirEntries=[_e("A", "100"), _e("B", "200")],
    )
    # BREAKS: material amount break on C (2000) + unmatched-our D (age 3, not stale).
    breaks = ReconAccount(
        account="nostro-eur-db",
        currency="EUR",
        kind="nostro",
        ourEntries=[_e("C", "5000"), _e("D", "300", age=3)],
        theirEntries=[_e("C", "3000")],
    )
    # CRITICAL: immaterial amount break on E (10) + unmatched-their F aged 45.
    critical = ReconAccount(
        account="vostro-zar-sarb",
        currency="ZAR",
        kind="vostro",
        ourEntries=[_e("E", "1000")],
        theirEntries=[_e("E", "1010"), _e("F", "50", age=45)],
    )
    return [reconciled, breaks, critical]
