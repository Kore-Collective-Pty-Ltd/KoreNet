"""Shared fixtures for API Contract Intelligence tests."""

from __future__ import annotations

import os
from datetime import date

import pytest

os.environ.setdefault("API_LICK_ALLOW_DEV_KEY", "true")

from api.config import Settings  # noqa: E402
from api.models import Consumer, ContractSnapshot, Endpoint  # noqa: E402
from api.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def today() -> date:
    return date(2026, 7, 18)


@pytest.fixture
def snapshot() -> ContractSnapshot:
    baseline = [
        Endpoint(
            operationId="getUser",
            method="GET",
            path="/users/{id}",
            requiredParams=["id"],
            responseFields=["id", "name", "email"],
        ),
        Endpoint(
            operationId="listUsers",
            method="GET",
            path="/users",
            responseFields=["items"],
        ),
        Endpoint(
            operationId="createOrder",
            method="POST",
            path="/orders",
            requiredParams=["userId"],
            responseFields=["orderId"],
            authRequired=True,
        ),
        Endpoint(
            operationId="legacyPing", method="GET", path="/ping", responseFields=["ok"]
        ),
        Endpoint(
            operationId="getStats",
            method="GET",
            path="/stats",
            responseFields=["count"],
        ),
    ]
    current = [
        # BREAKING: new required param.
        Endpoint(
            operationId="getUser",
            method="GET",
            path="/users/{id}",
            requiredParams=["id", "tenantId"],
            responseFields=["id", "name", "email"],
        ),
        # BREAKING: response field removed.
        Endpoint(
            operationId="listUsers", method="GET", path="/users", responseFields=[]
        ),
        # ADDITIVE: response field added.
        Endpoint(
            operationId="createOrder",
            method="POST",
            path="/orders",
            requiredParams=["userId"],
            responseFields=["orderId", "status"],
            authRequired=True,
        ),
        # legacyPing removed -> BREAKING.
        # DEPRECATION + overdue sunset.
        Endpoint(
            operationId="getStats",
            method="GET",
            path="/stats",
            responseFields=["count"],
            deprecated=True,
            sunsetDate=date(2025, 1, 1),
        ),
        # ADDITIVE: brand-new operation.
        Endpoint(
            operationId="getMetrics",
            method="GET",
            path="/metrics",
            responseFields=["p95"],
        ),
    ]
    consumers = [
        Consumer(name="billing-svc", usesOperations=["getUser", "createOrder"]),
        Consumer(name="portal", usesOperations=["listUsers", "getStats", "legacyPing"]),
        Consumer(name="analytics", usesOperations=["getMetrics"]),
    ]
    return ContractSnapshot(endpoints=current, baseline=baseline, consumers=consumers)
