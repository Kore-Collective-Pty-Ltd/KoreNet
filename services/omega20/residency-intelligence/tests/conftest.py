"""Shared pytest fixtures for the residency-intelligence service."""

from __future__ import annotations

import os

os.environ.setdefault("RES_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("RES_AUTH_ENFORCE", "false")

from typing import List  # noqa: E402

import pytest  # noqa: E402

from res.config import Settings  # noqa: E402
from res.models import DataAsset  # noqa: E402
from res.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True, auth_enforce=False, require_policy=True)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def assets() -> List[DataAsset]:
    return [
        DataAsset(
            name="customer-pii",
            namespace="production",
            classification="PII",
            regionOfRecord="ZA",
            allowedRegions=["ZA"],
            actualRegions=["ZA"],
            crossBorderFlows=[],
            residencyPolicy="za-data-residency-v1",
        ),
        DataAsset(
            name="orders-ledger",
            namespace="production",
            classification="PII",
            regionOfRecord="US",
            allowedRegions=["ZA"],
            actualRegions=["ZA", "US"],
            crossBorderFlows=["EU"],
            residencyPolicy=None,
        ),
        DataAsset(
            name="events-telemetry",
            namespace="production",
            classification="PII",
            regionOfRecord="",
            allowedRegions=["EU"],
            actualRegions=["EU"],
            crossBorderFlows=[],
            residencyPolicy="eu-gdpr-residency-v2",
        ),
    ]
