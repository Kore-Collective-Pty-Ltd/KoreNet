"""Shared fixtures for Release Train Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("REL_LICK_ALLOW_DEV_KEY", "true")

from rel.config import Settings  # noqa: E402
from rel.models import Dependency, ReleaseTrain, ServiceRelease  # noqa: E402
from rel.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def train() -> ReleaseTrain:
    return ReleaseTrain(
        name="train-2026-05",
        scheduledAt="2026-05-09T00:00:00Z",
        services=[
            # READY: all green, 2/2 deps, not frozen, 0 blockers, 2/2 approvals.
            ServiceRelease(
                name="billing",
                team="ledger",
                candidateVersion="2.4.0",
                testsTotal=100,
                testsPassing=100,
                dependencies=[
                    Dependency(name="ledger-schema", satisfied=True),
                    Dependency(name="fx-service", satisfied=True),
                ],
                sharedInterfaces=["ledger-api"],
                inFreezeWindow=False,
                openBlockers=0,
                approvalsRequired=2,
                approvalsReceived=2,
            ),
            # BLOCKED: tests failing, deps unmet, frozen, blockers, no approvals.
            ServiceRelease(
                name="payments",
                team="settlement",
                candidateVersion="7.7.7",
                testsTotal=100,
                testsPassing=60,
                dependencies=[
                    Dependency(name="ledger-schema", satisfied=False),
                    Dependency(name="rail-adapter", satisfied=False),
                ],
                sharedInterfaces=["ledger-api", "fx-rates"],
                inFreezeWindow=True,
                openBlockers=4,
                approvalsRequired=3,
                approvalsReceived=0,
            ),
            # AT_RISK: all tests green, deps met, 1 blocker, 3/4 approvals.
            ServiceRelease(
                name="notifications",
                team="platform",
                candidateVersion="1.2.0",
                testsTotal=50,
                testsPassing=50,
                dependencies=[Dependency(name="event-bus", satisfied=True)],
                sharedInterfaces=["event-bus-schema"],
                inFreezeWindow=False,
                openBlockers=1,
                approvalsRequired=4,
                approvalsReceived=3,
            ),
        ],
    )


@pytest.fixture
def ready_train() -> ReleaseTrain:
    return ReleaseTrain(
        name="train-ready",
        scheduledAt="2026-06-01T00:00:00Z",
        services=[
            ServiceRelease(
                name="svcA",
                team="alpha",
                candidateVersion="1.0.0",
                testsTotal=10,
                testsPassing=10,
                dependencies=[Dependency(name="dep-a", satisfied=True)],
                sharedInterfaces=["a-api"],
                inFreezeWindow=False,
                openBlockers=0,
                approvalsRequired=1,
                approvalsReceived=1,
            ),
            ServiceRelease(
                name="svcB",
                team="beta",
                candidateVersion="3.1.0",
                testsTotal=5,
                testsPassing=5,
                dependencies=[],
                sharedInterfaces=["b-api"],
                inFreezeWindow=False,
                openBlockers=0,
                approvalsRequired=0,
                approvalsReceived=0,
            ),
        ],
    )
