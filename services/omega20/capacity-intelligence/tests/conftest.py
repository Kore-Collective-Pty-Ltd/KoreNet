"""Shared fixtures for Capacity Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("CAP_LICK_ALLOW_DEV_KEY", "true")

from cap.config import Settings  # noqa: E402
from cap.models import NodePool, WorkloadUsage  # noqa: E402
from cap.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def workloads():
    return [
        # UNDER-provisioned (0.95 >= risk 0.9); HPA needs ~5 > hpaMax 4 -> raise.
        WorkloadUsage(
            name="api",
            namespace="default",
            replicas=3,
            cpuRequestMillis=1000,
            cpuUsageP95Millis=950,
            memRequestMib=512,
            memUsageP95Mib=256,
            hpaMin=2,
            hpaMax=4,
        ),
        # OVER-provisioned (0.10 < waste 0.4); HPA min too high -> lower to 1.
        WorkloadUsage(
            name="batch",
            namespace="default",
            replicas=5,
            cpuRequestMillis=1000,
            cpuUsageP95Millis=100,
            memRequestMib=1024,
            memUsageP95Mib=100,
            hpaMin=3,
            hpaMax=10,
        ),
        # HEALTHY (0.6), no HPA.
        WorkloadUsage(
            name="web",
            namespace="default",
            replicas=2,
            cpuRequestMillis=1000,
            cpuUsageP95Millis=600,
            memRequestMib=512,
            memUsageP95Mib=300,
        ),
    ]


@pytest.fixture
def node_pools():
    return [
        # Saturated -> SCALE_UP (0.9 >= ceiling 0.85).
        NodePool(
            name="prod",
            nodeCount=3,
            maxNodes=10,
            allocatableCpuMillis=10000,
            allocatableMemMib=40000,
            requestedCpuMillis=9000,
            requestedMemMib=20000,
            cpuUsageMillis=7000,
            memUsageMib=18000,
            growthRateDaily=0.02,
        ),
        # Under-utilised -> SCALE_DOWN (0.2 < floor 0.3, nodeCount 4).
        NodePool(
            name="dev",
            nodeCount=4,
            maxNodes=8,
            allocatableCpuMillis=10000,
            allocatableMemMib=40000,
            requestedCpuMillis=2000,
            requestedMemMib=8000,
            cpuUsageMillis=1500,
            memUsageMib=6000,
            growthRateDaily=0.0,
        ),
        # HOLD now but forecast-to-saturate within horizon (0.7 @ 5%/day).
        NodePool(
            name="staging",
            nodeCount=3,
            maxNodes=10,
            allocatableCpuMillis=10000,
            allocatableMemMib=40000,
            requestedCpuMillis=7000,
            requestedMemMib=20000,
            cpuUsageMillis=5000,
            memUsageMib=15000,
            growthRateDaily=0.05,
        ),
    ]
