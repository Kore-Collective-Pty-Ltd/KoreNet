from __future__ import annotations

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from starlette.requests import Request

from korenet_infrastructure.middleware.auth_middleware import (
    AuthMiddleware,
    agent_plugin_auth_dependency,
)
from korenet_infrastructure.services.auth import KoreNetAuth, Role


def _request(path: str = "/api/v1/fleet/route") -> Request:
    return Request({"type": "http", "method": "POST", "path": path, "headers": []})


def _bearer(value: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=value)


@pytest.mark.asyncio
async def test_agent_plugin_bearer_key_authenticates(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", "plugin-key")
    middleware = AuthMiddleware(KoreNetAuth(secret_key="jwt-secret"))

    principal = await middleware.require_agent_plugin_auth(
        _request(), _bearer("plugin-key")
    )

    assert principal["auth_method"] == "agent_plugin_key"
    assert principal["role"] == "agent-plugin"
    assert "hub.read" in principal["permissions"]


@pytest.mark.asyncio
async def test_agent_plugin_accepts_rotating_comma_separated_keys(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", "old-key,new-key")
    middleware = AuthMiddleware(KoreNetAuth(secret_key="jwt-secret"))

    principal = await middleware.require_agent_plugin_auth(
        _request(), _bearer("new-key")
    )

    assert principal["auth_method"] == "agent_plugin_key"


@pytest.mark.asyncio
@pytest.mark.parametrize("configured", ["", "different-key"])
async def test_agent_plugin_missing_or_wrong_key_fails_closed(
    monkeypatch: pytest.MonkeyPatch, configured: str
):
    if configured:
        monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", configured)
    else:
        monkeypatch.delenv("KORENET_AGENT_AUTH_KEY", raising=False)
    middleware = AuthMiddleware(KoreNetAuth(secret_key="jwt-secret"))

    with pytest.raises(HTTPException) as exc:
        await middleware.require_agent_plugin_auth(_request(), _bearer("plugin-key"))

    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_agent_plugin_dependency_preserves_valid_jwt(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", "plugin-key")
    auth = KoreNetAuth(secret_key="jwt-secret")
    user = auth.create_user("operator", "password", role=Role.VIEWER)
    token = auth.generate_token(user)
    middleware = AuthMiddleware(auth)

    principal = await middleware.require_agent_plugin_auth(_request(), _bearer(token))

    assert principal["auth_method"] == "jwt"
    assert principal["username"] == "operator"


def test_agent_plugin_route_rejects_anonymous_and_accepts_broker_key(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", "plugin-key")
    application = FastAPI()
    application.state.auth_middleware = AuthMiddleware(
        KoreNetAuth(secret_key="jwt-secret")
    )

    @application.get(
        "/plugin",
        dependencies=[Depends(agent_plugin_auth_dependency)],
    )
    async def plugin_route():
        return {"ok": True}

    client = TestClient(application)
    assert client.get("/plugin").status_code == 401
    response = client.get("/plugin", headers={"Authorization": "Bearer plugin-key"})
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_all_fastapi_plugin_routes_declare_auth_dependency():
    source = (
        __import__("pathlib").Path(__file__).parents[1]
        / "korenet_infrastructure"
        / "api"
        / "app.py"
    ).read_text(encoding="utf-8")
    expected_routes = {
        "/api/v1/fleet/agents",
        "/api/v1/fleet/manifests/health",
        "/api/v1/fleet/agents/{agent_id}/status",
        "/api/v1/fleet/route",
        "/api/v1/orchestrate",
        "/api/v1/graph/messages",
        "/api/v1/graph/adaptive-cards",
        "/api/v1/graph/channel-context",
        "/api/v1/callbacks/events",
        "/api/v1/cluster/runtime-access",
        "/api/v1/pipeline-project",
        "/api/v1/fabric/query",
        "/api/v1/sql/schemas",
        "/api/v1/sql/tables",
        "/api/v1/sql/table",
        "/api/v1/sql/query",
        # Deprecated compatibility aliases (hidden from OpenAPI) keep plugin auth.
        "/api/v1/postgres/schemas",
        "/api/v1/postgres/tables",
        "/api/v1/postgres/table",
        "/api/v1/postgres/query",
        "/api/v1/power-automate/approvals",
        "/api/v1/power-automate/board-quorum-approvals",
        "/api/v1/power-automate/sovereign-signatures",
        "/api/v1/sharepoint/documents",
    }
    for route in expected_routes:
        declaration = (
            f'"{route}",\n    dependencies=[Depends(agent_plugin_auth_dependency)]'
        )
        assert declaration in source, f"M365 plugin auth missing from {route}"


def test_plugin_deployment_and_governance_ingress_are_wired():
    root = __import__("pathlib").Path(__file__).parents[1]
    deployment = (
        root / "Infrastructure" / "k8s" / "korenet-infrastructure-fastapi-default.yaml"
    ).read_text(encoding="utf-8")
    ingress = (
        root
        / "Infrastructure"
        / "k8s"
        / "ingress"
        / "api-sovereign-gateway-routes.yaml"
    ).read_text(encoding="utf-8")

    assert "name: KORENET_AGENT_AUTH_KEY" in deployment
    assert "name: korenet-agent-auth-key" in deployment
    assert "key: KORENET_AGENT_AUTH_KEY" in deployment
    assert "path: /api/v1/governance" in ingress
