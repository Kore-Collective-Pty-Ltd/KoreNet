"""Shared fixtures for SLO Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("SLO_LICK_ALLOW_DEV_KEY", "true")

from slo.config import Settings  # noqa: E402
from slo.models import BurnObservation, SloSpec  # noqa: E402
from slo.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def slos():
    return [
        # Exhausted: objective 99.9% (allowed 0.1%), observed error 0.5% over
        # the window -> budget_consumed = 5x -> exhausted + fast burn windows.
        SloSpec(
            sloName="checkout-availability",
            sli="availability",
            service="checkout",
            objective=Decimal("0.999"),
            windowDays=30,
            totalEvents=1_000_000,
            badEvents=5_000,  # 0.5% error rate -> 5x allowed
            elapsedHours=360.0,  # halfway through 30d (720h)
            burnWindows=[
                BurnObservation(
                    window="1h", hours=1.0, totalEvents=10_000, badEvents=200
                ),  # 2% -> 20x allowed -> CRITICAL
                BurnObservation(
                    window="6h", hours=6.0, totalEvents=60_000, badEvents=600
                ),  # 1% -> 10x allowed -> HIGH
            ],
        ),
        # Healthy: observed error 0.05% under the 0.1% allowance -> compliant.
        SloSpec(
            sloName="search-availability",
            sli="availability",
            service="search",
            objective=Decimal("0.999"),
            windowDays=30,
            totalEvents=1_000_000,
            badEvents=500,  # 0.05% -> 0.5x allowed
            elapsedHours=360.0,
            burnWindows=[
                BurnObservation(
                    window="1h", hours=1.0, totalEvents=10_000, badEvents=5
                ),  # 0.05% -> 0.5x -> LOW
            ],
        ),
        # Low remaining budget, late in the window and NOT forecast to exhaust
        # -> pure error-budget review (85% consumed, 15% remaining < 20% floor).
        SloSpec(
            sloName="api-latency",
            sli="latency",
            service="api",
            objective=Decimal("0.99"),
            windowDays=30,
            totalEvents=1_000_000,
            badEvents=8_500,  # allowed 10_000 -> consumed 0.85
            elapsedHours=700.0,  # near the end of the 720h window
            burnWindows=[],
        ),
    ]
