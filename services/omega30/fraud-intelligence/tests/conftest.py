"""Shared fixtures for Fraud Pattern Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("FRAUD_LICK_ALLOW_DEV_KEY", "true")

from fraud.config import Settings  # noqa: E402
from fraud.models import FraudSubject, PaymentEvent  # noqa: E402
from fraud.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


def _ev(i, amt, minute, country="ZA", device="d1", ben_new=False):
    return PaymentEvent(
        id=f"e{i}",
        amount=Decimal(str(amt)),
        minute=minute,
        country=country,
        deviceId=device,
        beneficiaryNew=ben_new,
    )


@pytest.fixture
def subjects():
    # CLEAR: single normal event, known device, home country.
    clear = FraudSubject(
        account="acc-clear",
        baselineAvgAmount=Decimal("100"),
        homeCountry="ZA",
        knownDevices=["d1"],
        events=[_ev(1, "90", 0)],
    )
    # BLOCK_REVIEW: amount 25x baseline + ATO (new device + new beneficiary).
    ato = FraudSubject(
        account="acc-ato",
        baselineAvgAmount=Decimal("200"),
        homeCountry="ZA",
        knownDevices=["d1"],
        events=[_ev(1, "5000", 0, device="d9", ben_new=True)],
    )
    # REVIEW: velocity (6 events in 10 min) + impossible travel (ZA->US within 1 min).
    vel_events = [_ev(i, "50", i, country="ZA", device="d1") for i in range(4)]
    vel_events += [
        _ev(4, "50", 4, country="US", device="d2"),
        _ev(5, "50", 5, country="US", device="d2"),
    ]
    velgeo = FraudSubject(
        account="acc-velgeo",
        baselineAvgAmount=Decimal("100"),
        homeCountry="ZA",
        knownDevices=["d1", "d2"],
        events=vel_events,
    )
    return [clear, ato, velgeo]
