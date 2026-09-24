"""Shared fixtures for SHI tests."""

from __future__ import annotations

import os
from datetime import datetime, timedelta

import pytest

os.environ.setdefault("SHI_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("SHI_AUTH_ENFORCE", "false")

from shi.models import (  # noqa: E402
    EventFlowSignal,
    MetricPoint,
    MetricSeries,
    PlatformSnapshot,
    RolloutStatus,
    ServiceSignal,
)


@pytest.fixture
def snapshot() -> PlatformSnapshot:
    base = datetime(2026, 7, 17, 9, 0, 0)
    latency_points = [
        MetricPoint(ts=base + timedelta(minutes=i), value=v)
        for i, v in enumerate([100, 105, 98, 102, 110, 99, 101, 900])  # last = spike
    ]
    return PlatformSnapshot(
        services=[
            ServiceSignal(
                name="ledger-db",
                namespace="default",
                desiredReplicas=2,
                readyReplicas=0,
                availableReplicas=0,
                restartCount=5,
                rolloutStatus=RolloutStatus.PROGRESSING,
                node="node-1",
            ),
            ServiceSignal(
                name="payment-api",
                namespace="default",
                desiredReplicas=3,
                readyReplicas=1,
                availableReplicas=1,
                restartCount=0,
                rolloutStatus=RolloutStatus.COMPLETE,
                errorRate=0.2,
                dependencies=["ledger-db"],
                node="node-1",
            ),
            ServiceSignal(
                name="reporting",
                namespace="default",
                desiredReplicas=2,
                readyReplicas=2,
                availableReplicas=2,
                restartCount=0,
                rolloutStatus=RolloutStatus.COMPLETE,
                cpuUtilization=0.3,
                memoryUtilization=0.4,
                node="node-2",
            ),
            ServiceSignal(
                name="settlement-worker",
                namespace="default",
                desiredReplicas=2,
                readyReplicas=1,
                availableReplicas=1,
                restartCount=0,
                rolloutStatus=RolloutStatus.FAILED,
                node="node-2",
            ),
            ServiceSignal(
                name="gateway",
                namespace="default",
                desiredReplicas=3,
                readyReplicas=3,
                availableReplicas=3,
                restartCount=0,
                rolloutStatus=RolloutStatus.COMPLETE,
                cpuUtilization=0.95,
                memoryUtilization=0.95,
                latencyP95Ms=900,
                latencySloMs=250,
                node="node-3",
            ),
        ],
        eventFlows=[
            EventFlowSignal(
                topic="settlement-events",
                lastMessageAgeSeconds=1200,
                expectedIntervalSeconds=60,
                deadLetterCount=0,
            ),
            EventFlowSignal(
                topic="sentinel-events",
                lastMessageAgeSeconds=10,
                expectedIntervalSeconds=30,
            ),
        ],
        metrics=[
            MetricSeries(
                name="latency_p95_ms", service="gateway", points=latency_points
            ),
        ],
    )
