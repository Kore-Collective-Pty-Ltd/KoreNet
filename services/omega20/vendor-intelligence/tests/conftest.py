"""Shared pytest fixtures for the Vendor Spend Intelligence service."""

import os
from decimal import Decimal

os.environ.setdefault("VEN_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("VEN_AUTH_ENFORCE", "false")

import pytest  # noqa: E402
from ven.config import Settings  # noqa: E402
from ven.models import (  # noqa: E402
    Entitlement,
    ExpectedEntitlement,
    License,
)
from ven.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def licenses():
    healthy = License(
        vendor="Slacky",
        name="seat-collab",
        currency="USD",
        seatsPurchased=100,
        seatsActive=96,
        seatsNeeded=100,
        unitCost=Decimal("12.50"),
        billingPeriod="monthly",
        renewalInDays=300,
        renewalReviewWindowDays=60,
        committed=True,
        entitlements=[Entitlement(name="core", tier="standard")],
        expectedEntitlements=[
            ExpectedEntitlement(name="core", tier="standard", required=True)
        ],
    )
    failing = License(
        vendor="BigCorp",
        name="erp-suite",
        currency="USD",
        seatsPurchased=500,
        seatsActive=120,
        seatsNeeded=200,
        unitCost=Decimal("80.00"),
        billingPeriod="monthly",
        renewalInDays=20,
        renewalReviewWindowDays=90,
        committed=True,
        entitlements=[
            Entitlement(name="core", tier="standard"),
            Entitlement(name="legacy-module", tier="standard", locked=True),
        ],
        expectedEntitlements=[
            ExpectedEntitlement(name="core", tier="standard", required=True),
            ExpectedEntitlement(
                name="advanced-reporting", tier="standard", required=True
            ),
        ],
    )
    degraded = License(
        vendor="DataCo",
        name="analytics",
        currency="USD",
        seatsPurchased=50,
        seatsActive=46,
        seatsNeeded=50,
        unitCost=Decimal("30.00"),
        billingPeriod="monthly",
        renewalInDays=200,
        renewalReviewWindowDays=60,
        committed=True,
        entitlements=[Entitlement(name="core", tier="standard")],
        expectedEntitlements=[
            ExpectedEntitlement(name="core", tier="enterprise", required=True)
        ],
    )
    return [healthy, failing, degraded]
