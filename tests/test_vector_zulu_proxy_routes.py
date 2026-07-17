"""Tests for the transparent Vector Zulu proposal bridge."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import korenet_upstream_proxy
from korenet_infrastructure.api.vector_zulu_proxy_router import vector_zulu_proxy_router


class _UpstreamResponse:
    def __init__(self, status_code: int, content: bytes) -> None:
        self.status_code = status_code
        self.content = content
        self.headers = {
            "content-type": "application/json",
            "x-correlation-id": "corr-upstream",
        }


@pytest.fixture
def proxy_client(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, dict[str, Any]]:
    captured: dict[str, Any] = {}

    class _AsyncClient:
        def __init__(self, **kwargs: Any) -> None:
            captured["client_kwargs"] = kwargs

        async def __aenter__(self) -> "_AsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def request(
            self, method: str, url: str, **kwargs: Any
        ) -> _UpstreamResponse:
            captured.update(method=method, url=url, request_kwargs=kwargs)
            if method == "POST" and "authorization" not in kwargs["headers"]:
                return _UpstreamResponse(
                    401,
                    b'{"success":false,"reason":"JWT_OR_TENANT_INVALID"}',
                )
            return _UpstreamResponse(
                202 if method == "POST" else 404,
                (
                    b'{"authorizationStatus":"AUTHORIZED_PENDING_RUNBOOK"}'
                    if method == "POST"
                    else b'{"success":false,"status":"NOT_FOUND"}'
                ),
            )

    monkeypatch.setattr(korenet_upstream_proxy.httpx, "AsyncClient", _AsyncClient)
    app = FastAPI()
    app.include_router(vector_zulu_proxy_router)
    return TestClient(app), captured


def test_authorize_preserves_exact_body_and_auth_headers(
    proxy_client: tuple[TestClient, dict[str, Any]],
) -> None:
    client, captured = proxy_client
    response = client.post(
        "/api/v1/vector-zulu/proposals/VZ-PROP-1/authorize",
        content=b"{}",
        headers={
            "Authorization": "Bearer test-token",
            "X-Tenant-Id": "vector-zulu",
            "x-lick-ts": "1784210000",
            "x-lick-sig": "signature",
            "x-lick-signer": "vector-zulu",
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 202
    assert response.json()["authorizationStatus"] == "AUTHORIZED_PENDING_RUNBOOK"
    assert captured["url"] == (
        "http://korenet-api.korenet.svc.cluster.local:8080"
        "/api/v1/vector-zulu/proposals/VZ-PROP-1/authorize"
    )
    request_kwargs = captured["request_kwargs"]
    assert request_kwargs["content"] == b"{}"
    assert "json" not in request_kwargs
    assert request_kwargs["headers"]["authorization"] == "Bearer test-token"
    assert request_kwargs["headers"]["x-lick-sig"] == "signature"


def test_authorize_preserves_upstream_rejection(
    proxy_client: tuple[TestClient, dict[str, Any]],
) -> None:
    client, _ = proxy_client
    response = client.post(
        "/api/v1/vector-zulu/proposals/VZ-PROP-1/authorize",
        content=b"{}",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 401
    assert response.json() == {
        "success": False,
        "reason": "JWT_OR_TENANT_INVALID",
    }


def test_approval_preserves_upstream_not_found(
    proxy_client: tuple[TestClient, dict[str, Any]],
) -> None:
    client, captured = proxy_client
    response = client.get("/api/v1/vector-zulu/proposals/VZ-PROP-missing/approval")

    assert response.status_code == 404
    assert response.json() == {"success": False, "status": "NOT_FOUND"}
    assert captured["request_kwargs"]["params"] == {}
