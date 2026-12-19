"""Shared fixtures for Network Path Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("NET_LICK_ALLOW_DEV_KEY", "true")

from net.config import Settings  # noqa: E402
from net.models import NetworkPath, NsgRule, Route  # noqa: E402
from net.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def paths():
    return [
        # OK: required, allowed, private, fast.
        NetworkPath(
            source="app",
            dest="db",
            port=5432,
            allowed=True,
            required=True,
            allowlisted=True,
            public=False,
            latencyP95Ms=5,
            latencySlaMs=50,
        ),
        # FAIL: required path blocked.
        NetworkPath(
            source="app",
            dest="cache",
            port=6379,
            allowed=False,
            required=True,
        ),
        # FAIL: allowed public egress not allowlisted.
        NetworkPath(
            source="app",
            dest="0.0.0.0/0",
            port=443,
            allowed=True,
            required=True,
            allowlisted=False,
            public=True,
        ),
        # WARN: allowed but not required (over-permissive).
        NetworkPath(
            source="app",
            dest="admin",
            port=22,
            allowed=True,
            required=False,
        ),
        # WARN: latency over SLA but under fail multiplier (80 <= 50*2).
        NetworkPath(
            source="app",
            dest="api",
            port=443,
            allowed=True,
            required=True,
            latencyP95Ms=80,
            latencySlaMs=50,
        ),
    ]


@pytest.fixture
def nsg_rules():
    return [
        NsgRule(name="allow-ssh", access="Allow", baselineAccess="Deny"),
        NsgRule(name="allow-https", access="Allow", baselineAccess="Allow"),
    ]


@pytest.fixture
def routes():
    return [
        Route(name="default", nextHop="10.0.0.1", baselineNextHop="10.0.0.254"),
        Route(name="internal", nextHop="10.0.1.1", baselineNextHop="10.0.1.1"),
    ]
