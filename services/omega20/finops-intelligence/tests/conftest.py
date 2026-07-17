"""Shared fixtures for FIN tests."""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal

import pytest

os.environ.setdefault("FIN_LICK_ALLOW_DEV_KEY", "true")

from fin.config import Settings  # noqa: E402
from fin.models import (  # noqa: E402
    Budget,
    Commitment,
    CostRecord,
    ResourceUsage,
)
from fin.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def resources():
    return [
        # Idle + zero util -> DEALLOCATE (full saving).
        ResourceUsage(
            resourceId="vm-idle",
            sku="D4s_v5",
            monthlyCost=Decimal("200"),
            cpuUtilP95=0.02,
            memUtilP95=0.03,
            idleHours=720,
            hoursInMonth=730,
        ),
        # Low util -> DOWNSIZE (~50%).
        ResourceUsage(
            resourceId="vm-low",
            sku="D8s_v5",
            monthlyCost=Decimal("400"),
            cpuUtilP95=0.25,
            memUtilP95=0.30,
            idleHours=10,
            hoursInMonth=730,
        ),
        # Healthy -> KEEP.
        ResourceUsage(
            resourceId="vm-busy",
            sku="D2s_v5",
            monthlyCost=Decimal("100"),
            cpuUtilP95=0.75,
            memUtilP95=0.60,
            idleHours=0,
            hoursInMonth=730,
        ),
    ]


@pytest.fixture
def costs():
    return [
        CostRecord(service="compute", day=date(2026, 7, 1), amount=Decimal("100")),
        CostRecord(service="compute", day=date(2026, 7, 2), amount=Decimal("110")),
        CostRecord(service="compute", day=date(2026, 7, 3), amount=Decimal("105")),
        CostRecord(
            service="compute", day=date(2026, 7, 4), amount=Decimal("500")
        ),  # spike
    ]


@pytest.fixture
def budgets():
    return [
        # Spent 600 by day 10 of 30 -> run-rate 1800 > 1000 limit -> breach.
        Budget(
            scope="sub-prod",
            monthlyLimit=Decimal("1000"),
            spent=Decimal("600"),
            dayOfMonth=10,
            daysInMonth=30,
        ),
        # On track.
        Budget(
            scope="sub-dev",
            monthlyLimit=Decimal("1000"),
            spent=Decimal("100"),
            dayOfMonth=10,
            daysInMonth=30,
        ),
    ]


@pytest.fixture
def commitments():
    return [
        # 40% coverage -> below 0.7 floor -> gap.
        Commitment(
            scope="subscription",
            coveredSpend=Decimal("400"),
            onDemandSpend=Decimal("600"),
        ),
    ]
