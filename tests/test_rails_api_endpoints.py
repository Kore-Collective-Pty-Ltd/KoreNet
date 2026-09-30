"""Tests for banking rails API endpoints and SENTINEL_BEARER auth."""

from __future__ import annotations

import os

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api.rails_router import (
    rails_router,
    swift_pacs_router,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.middleware.auth_middleware import AuthMiddleware
from korenet_infrastructure.services.auth import KoreNetAuth


def _initialized_dispatcher() -> RailDispatcher:
    dispatcher = RailDispatcher()
    dispatcher.initialize(
        credentials={
            "client_id": "test-client",
            "client_secret": "test-secret",
            "api_key": "test-api-key",
        },
        lick_variants=["LICK-OMNIVISION"],
        uv_variants=["UV-CORE"],
    )
    return dispatcher


@pytest.fixture
def rails_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("SENTINEL_BEARER", "test-sentinel-token")
    monkeypatch.setenv("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "1")
    auth = KoreNetAuth(secret_key="test-jwt-secret")
    auth_mw = AuthMiddleware(auth_engine=auth)
    app = FastAPI()
    app.state.rail_dispatcher = _initialized_dispatcher()
    app.include_router(rails_router, dependencies=[Depends(auth_mw.require_auth)])
    app.include_router(swift_pacs_router, dependencies=[Depends(auth_mw.require_auth)])
    return TestClient(app)


def test_sentinel_bearer_allows_rails_health_auth(rails_client: TestClient) -> None:
    response = rails_client.post(
        "/api/v1/rails/rtgs",
        json={
            "sourceBankBic": "SBZAZAJJ",
            "destinationBankBic": "FIRNZAJJ",
            "sourceAccountId": "001234567",
            "destinationAccountId": "63123763898",
            "amount": 100.0,
            "currency": "ZAR",
            "reference": "PAYROLL-TEST",
            "uetr": "11111111-1111-4111-8111-111111111111",
            "lickSignature": "SOVEREIGN_PAYROLL",
        },
        headers={"Authorization": "Bearer test-sentinel-token"},
    )
    # Standard Bank is PACS.008-only under the fail-gated posture: a SAMOS
    # RTGS dispatch through SBZAZAJJ must be refused, not dispatched. 422 +
    # the gate code proves the sentinel bearer cleared auth and the rail
    # refused cleanly instead of crashing.
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["success"] is False
    assert "PACS.008" in detail["message"]


def test_rails_rtgs_requires_auth(rails_client: TestClient) -> None:
    response = rails_client.post(
        "/api/v1/rails/rtgs",
        json={
            "sourceBankBic": "SBZAZAJJ",
            "destinationBankBic": "FIRNZAJJ",
            "sourceAccountId": "001234567",
            "destinationAccountId": "63123763898",
            "amount": 100.0,
            "currency": "ZAR",
            "reference": "PAYROLL-TEST",
            "uetr": "22222222-2222-4222-8222-222222222222",
        },
    )
    assert response.status_code == 401


def test_swift_pacs008_generate_with_sentinel(rails_client: TestClient) -> None:
    response = rails_client.post(
        "/api/v1/swift-pacs/pacs008/generate",
        json={
            "amount": 5000,
            "currency": "EUR",
            "senderBic": "FIRNZAJJ",
            "beneficiaryBic": "DEUTDEFF",
            "uetr": "33333333-3333-4333-8333-333333333333",
        },
        headers={"Authorization": "Bearer test-sentinel-token"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True
    assert body["uetr"]


def test_sentinel_bearer_auth_unit(monkeypatch: pytest.MonkeyPatch) -> None:
    from korenet_infrastructure.middleware.auth_middleware import _sentinel_bearer_auth

    monkeypatch.setenv("SENTINEL_BEARER", "ops-token-123")
    assert _sentinel_bearer_auth("ops-token-123", "") is not None
    assert _sentinel_bearer_auth("wrong", "") is None
    assert _sentinel_bearer_auth("", "ops-token-123") is not None


def test_invalid_jwt_does_not_500(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENTINEL_BEARER", raising=False)
    auth = KoreNetAuth(secret_key="test-jwt-secret")
    with pytest.raises(Exception) as exc:
        auth.validate_token("aaa.bbb.ccc")
    from korenet_infrastructure.services.auth import AuthenticationError

    assert isinstance(exc.value, AuthenticationError)
