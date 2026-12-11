"""Shared fixtures for CCI tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# sys.path shim: make the service root importable regardless of invocation dir.
_SERVICE_ROOT = str(Path(__file__).resolve().parent.parent)
if _SERVICE_ROOT not in sys.path:
    sys.path.insert(0, _SERVICE_ROOT)

os.environ.setdefault("CCI_LICK_ALLOW_DEV_KEY", "true")

from cci.config import Settings  # noqa: E402
from cci.models import (  # noqa: E402
    AgentProfile,
    Insight,
    Proposal,
    Stance,
    Vote,
)
from cci.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def agents():
    return [
        AgentProfile(
            agentId="oracle", capabilities=["forecast", "risk"], reputation=0.9
        ),
        AgentProfile(agentId="sentinel", capabilities=["security"], reputation=0.8),
        AgentProfile(agentId="scribe", capabilities=["audit"], reputation=0.6),
        AgentProfile(
            agentId="rookie", capabilities=["forecast"], reputation=0.2, activeTasks=3
        ),
    ]


@pytest.fixture
def proposal():
    return Proposal(id="p1", topic="routing-strategy", options=["rail-a", "rail-b"])


@pytest.fixture
def votes():
    return [
        Vote(proposalId="p1", agentId="oracle", option="rail-a", confidence=1.0),
        Vote(proposalId="p1", agentId="sentinel", option="rail-a", confidence=0.9),
        Vote(proposalId="p1", agentId="scribe", option="rail-b", confidence=1.0),
    ]


@pytest.fixture
def insights():
    return [
        Insight(
            id="i1",
            agentId="oracle",
            topic="routing-strategy",
            statement="rail-a is lower latency",
            stance=Stance.SUPPORT,
            confidence=0.9,
        ),
        Insight(
            id="i2",
            agentId="sentinel",
            topic="routing-strategy",
            statement="rail-a has better security posture",
            stance=Stance.SUPPORT,
            confidence=0.8,
        ),
        Insight(
            id="i3",
            agentId="scribe",
            topic="routing-strategy",
            statement="rail-b cheaper",
            stance=Stance.SUPPORT,
            confidence=0.5,
        ),
    ]
