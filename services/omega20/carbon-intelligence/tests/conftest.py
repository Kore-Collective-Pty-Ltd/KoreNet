"""Shared fixtures for Carbon Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("CARB_LICK_ALLOW_DEV_KEY", "true")

from carb.config import Settings  # noqa: E402
from carb.models import Region, Workload  # noqa: E402
from carb.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def regions():
    return [
        Region(name="coal-east", gridIntensity=800.0, renewableFraction=0.1, pue=1.4),
        Region(name="green-north", gridIntensity=50.0, renewableFraction=0.95, pue=1.1),
    ]


@pytest.fixture
def workloads():
    return [
        # Dirty region + heavy -> CRITICAL, reschedule candidate.
        Workload(
            name="batch",
            namespace="default",
            region="coal-east",
            cpuMillicores=4000,
            memoryMib=8192,
            replicas=2,
            runtimeHours=730.0,
        ),
        # Clean region + heavy -> HIGH, no reschedule -> rightsize candidate.
        Workload(
            name="ml",
            namespace="default",
            region="green-north",
            cpuMillicores=8000,
            memoryMib=16384,
            replicas=4,
            runtimeHours=730.0,
        ),
        # Clean region + light -> LOW, no action.
        Workload(
            name="web",
            namespace="default",
            region="green-north",
            cpuMillicores=1000,
            memoryMib=2048,
            replicas=3,
            runtimeHours=730.0,
        ),
    ]
