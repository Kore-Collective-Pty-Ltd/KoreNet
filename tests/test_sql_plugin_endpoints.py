"""M365/Teams Copilot plugin read-only Azure SQL endpoints (sql-mcp).

Covers the /api/v1/sql/* routes and the DEPRECATED /api/v1/postgres/*
compatibility aliases kept for already-published Teams app packages. The MCP
transport and EventBus error routing are mocked: no network, no database.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

SQL_ROUTES = {
    "/api/v1/sql/schemas": "GET",
    "/api/v1/sql/tables": "GET",
    "/api/v1/sql/table": "GET",
    "/api/v1/sql/query": "POST",
}
LEGACY_TO_SQL = {
    "/api/v1/postgres/schemas": "/api/v1/sql/schemas",
    "/api/v1/postgres/tables": "/api/v1/sql/tables",
    "/api/v1/postgres/table": "/api/v1/sql/table",
    "/api/v1/postgres/query": "/api/v1/sql/query",
}
CANONICAL_TOOLS = {
    "/api/v1/sql/schemas": "sql_listSchemas",
    "/api/v1/sql/tables": "sql_listTables",
    "/api/v1/sql/table": "sql_describeTable",
    "/api/v1/sql/query": "sql_query",
}
AUTH = {"Authorization": "Bearer plugin-key"}


@pytest.fixture(autouse=True)
def agent_auth_key(monkeypatch: pytest.MonkeyPatch):
    """Pin the plugin credential independently of the host environment."""
    monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", "plugin-key")


@pytest.fixture(scope="module")
def app_module():
    import korenet_infrastructure.api.app as module

    return module


@pytest.fixture(scope="module")
def client(app_module) -> TestClient:
    return TestClient(app_module.app)


@pytest.fixture
def mcp(monkeypatch: pytest.MonkeyPatch, app_module):
    """Record sql-mcp calls and EventBus tool errors instead of performing them."""
    state: dict[str, Any] = {"calls": [], "errors": [], "raise": None}

    def fake_mcp_call(server_url, tool_name, arguments, correlation_id, timeout=20):
        state["calls"].append(
            {
                "url": server_url,
                "tool": tool_name,
                "args": dict(arguments or {}),
                "correlationId": correlation_id,
                "timeout": timeout,
            }
        )
        if state["raise"] is not None:
            raise state["raise"]
        return {"tool": tool_name, "args": dict(arguments or {})}

    def fake_emit(component, error_code, message, correlation_id):
        state["errors"].append((component, error_code, correlation_id))

    def fake_url_for(server: str) -> str:
        state.setdefault("servers", []).append(server)
        return "http://sql-mcp.test/mcp"

    monkeypatch.setattr(app_module, "_mcp_call", fake_mcp_call)
    monkeypatch.setattr(app_module, "_emit_tool_error", fake_emit)
    monkeypatch.setattr(app_module, "_mcp_url_for", fake_url_for)
    return state


def _call(client: TestClient, path: str, method: str, headers=None, **kwargs):
    if method == "POST":
        return client.post(path, headers=headers, **kwargs)
    return client.get(path, headers=headers, **kwargs)


def _request_kwargs(path: str) -> dict[str, Any]:
    if path.endswith("/query"):
        return {"json": {"sql": "SELECT TOP (1) 1 AS one"}}
    if path.endswith("/table"):
        return {"params": {"table": "Payments"}}
    return {}


# ── (a) new routes require plugin auth ──────────────────────────────


@pytest.mark.parametrize("path", sorted(SQL_ROUTES))
def test_sql_routes_reject_anonymous(client: TestClient, mcp, path: str):
    response = _call(client, path, SQL_ROUTES[path], **_request_kwargs(path))

    assert response.status_code == 401
    assert mcp["calls"] == []


@pytest.mark.parametrize("path", sorted(SQL_ROUTES))
def test_sql_routes_call_canonical_sql_mcp_tools(client: TestClient, mcp, path: str):
    response = _call(client, path, SQL_ROUTES[path], AUTH, **_request_kwargs(path))

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(mcp["calls"]) == 1
    call = mcp["calls"][0]
    assert call["tool"] == CANONICAL_TOOLS[path]
    assert mcp["servers"] == ["sql-mcp"]
    assert uuid.UUID(body["correlationId"])
    assert call["correlationId"] == body["correlationId"]
    assert call["args"]["correlationId"] == body["correlationId"]
    assert "Deprecation" not in response.headers


def test_sql_tables_and_describe_default_to_dbo(client: TestClient, mcp):
    tables = client.get("/api/v1/sql/tables", headers=AUTH)
    describe = client.get(
        "/api/v1/sql/table", headers=AUTH, params={"table": "Payments"}
    )

    assert tables.json()["schema"] == "dbo"
    assert set(tables.json()) == {"correlationId", "schema", "tables"}
    assert describe.json()["schema"] == "dbo"
    assert describe.json()["table"] == "Payments"
    assert set(describe.json()) == {"correlationId", "schema", "table", "definition"}
    assert [c["args"]["schema"] for c in mcp["calls"]] == ["dbo", "dbo"]


def test_sql_tables_does_not_rewrite_public_on_new_route(client: TestClient, mcp):
    response = client.get(
        "/api/v1/sql/tables", headers=AUTH, params={"schema": "public"}
    )

    assert response.json()["schema"] == "public"
    assert mcp["calls"][0]["args"]["schema"] == "public"


@pytest.mark.parametrize(("requested", "effective"), [(0, 1), (5000, 1000), (25, 25)])
def test_sql_query_clamps_max_rows_and_forwards_body(
    client: TestClient, mcp, requested: int, effective: int
):
    correlation_id = str(uuid.uuid4())
    response = client.post(
        "/api/v1/sql/query",
        headers=AUTH,
        json={
            "query": "SELECT TOP (5) name FROM sys.tables WHERE name = ?",
            "params": ["Payments"],
            "maxRows": requested,
            "correlationId": correlation_id,
        },
    )

    assert response.status_code == 200
    assert set(response.json()) == {"correlationId", "rows"}
    assert response.json()["correlationId"] == correlation_id
    call = mcp["calls"][0]
    assert call["tool"] == "sql_query"
    assert call["timeout"] == 30
    assert call["args"] == {
        "sql": "SELECT TOP (5) name FROM sys.tables WHERE name = ?",
        "params": ["Payments"],
        "maxRows": effective,
        "correlationId": correlation_id,
    }


def test_sql_query_requires_sql(client: TestClient, mcp):
    response = client.post("/api/v1/sql/query", headers=AUTH, json={})

    assert response.status_code == 400
    assert mcp["calls"] == []


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("/api/v1/sql/schemas", "INFRA_SQL_SCHEMAS_FAILED"),
        ("/api/v1/sql/tables", "INFRA_SQL_TABLES_FAILED"),
        ("/api/v1/sql/table", "INFRA_SQL_DESCRIBE_FAILED"),
        ("/api/v1/sql/query", "INFRA_SQL_QUERY_FAILED"),
    ],
)
def test_sql_route_failures_are_published(
    client: TestClient, mcp, path: str, code: str
):
    mcp["raise"] = RuntimeError("sql-mcp unreachable")

    response = _call(client, path, SQL_ROUTES[path], AUTH, **_request_kwargs(path))

    assert response.status_code == 502
    assert len(mcp["errors"]) == 1
    component, error_code, correlation_id = mcp["errors"][0]
    assert (component, error_code) == ("sql", code)
    assert correlation_id == mcp["calls"][0]["correlationId"]


# ── (b) DEPRECATED /api/v1/postgres/* aliases ───────────────────────


@pytest.mark.parametrize("legacy", sorted(LEGACY_TO_SQL))
def test_legacy_aliases_reject_anonymous(client: TestClient, mcp, legacy: str):
    method = SQL_ROUTES[LEGACY_TO_SQL[legacy]]

    response = _call(client, legacy, method, **_request_kwargs(legacy))

    assert response.status_code == 401
    assert mcp["calls"] == []


@pytest.mark.parametrize("legacy", sorted(LEGACY_TO_SQL))
def test_legacy_aliases_delegate_with_deprecation_headers(
    client: TestClient, mcp, legacy: str
):
    successor = LEGACY_TO_SQL[legacy]
    method = SQL_ROUTES[successor]

    legacy_response = _call(client, legacy, method, AUTH, **_request_kwargs(legacy))
    successor_response = _call(
        client, successor, method, AUTH, **_request_kwargs(successor)
    )

    assert legacy_response.status_code == 200, legacy_response.text
    assert legacy_response.headers["Deprecation"] == "true"
    assert legacy_response.headers["Link"] == f'<{successor}>; rel="successor-version"'
    assert [c["tool"] for c in mcp["calls"]] == [CANONICAL_TOOLS[successor]] * 2
    legacy_body = legacy_response.json()
    successor_body = successor_response.json()
    assert set(legacy_body) == set(successor_body)
    assert uuid.UUID(legacy_body["correlationId"])


@pytest.mark.parametrize(
    ("legacy", "handler"),
    [
        ("/api/v1/postgres/schemas", "sql_schemas"),
        ("/api/v1/postgres/tables", "sql_tables"),
        ("/api/v1/postgres/table", "sql_describe"),
        ("/api/v1/postgres/query", "sql_query_route"),
    ],
)
def test_legacy_aliases_delegate_to_new_handlers(
    client: TestClient,
    mcp,
    monkeypatch: pytest.MonkeyPatch,
    app_module,
    legacy: str,
    handler: str,
):
    seen: list[tuple[tuple, dict]] = []

    async def spy(*args, **kwargs):
        seen.append((args, kwargs))
        return {"correlationId": "spy", "delegatedTo": handler}

    monkeypatch.setattr(app_module, handler, spy)
    method = SQL_ROUTES[LEGACY_TO_SQL[legacy]]

    response = _call(client, legacy, method, AUTH, **_request_kwargs(legacy))

    assert response.status_code == 200
    assert response.json() == {"correlationId": "spy", "delegatedTo": handler}
    assert len(seen) == 1
    assert mcp["calls"] == []


@pytest.mark.parametrize(
    "legacy", ["/api/v1/postgres/tables", "/api/v1/postgres/table"]
)
def test_legacy_public_schema_maps_to_dbo(client: TestClient, mcp, legacy: str):
    params = {"schema": "public", **_request_kwargs(legacy).get("params", {})}

    response = client.get(legacy, headers=AUTH, params=params)

    assert response.status_code == 200
    assert response.json()["schema"] == "dbo"
    assert mcp["calls"][0]["args"]["schema"] == "dbo"


@pytest.mark.parametrize(
    "legacy", ["/api/v1/postgres/tables", "/api/v1/postgres/table"]
)
@pytest.mark.parametrize("schema", ["ops", "PUBLIC", "public_archive"])
def test_legacy_other_schemas_pass_through(
    client: TestClient, mcp, legacy: str, schema: str
):
    params = {"schema": schema, **_request_kwargs(legacy).get("params", {})}

    response = client.get(legacy, headers=AUTH, params=params)

    assert response.json()["schema"] == schema
    assert mcp["calls"][0]["args"]["schema"] == schema


def test_legacy_default_schema_is_dbo(client: TestClient, mcp):
    response = client.get("/api/v1/postgres/tables", headers=AUTH)

    assert response.json()["schema"] == "dbo"
    assert mcp["calls"][0]["args"]["schema"] == "dbo"


def test_legacy_query_body_is_not_rewritten(client: TestClient, mcp):
    sql = "SELECT TOP (1) * FROM public.accounts WHERE id = $1"

    response = client.post(
        "/api/v1/postgres/query",
        headers=AUTH,
        json={"sql": sql, "params": [7], "maxRows": 10},
    )

    assert response.status_code == 200
    assert mcp["calls"][0]["tool"] == "sql_query"
    assert mcp["calls"][0]["args"]["sql"] == sql
    assert mcp["calls"][0]["args"]["params"] == [7]
    assert mcp["calls"][0]["args"]["maxRows"] == 10


def test_legacy_alias_errors_carry_deprecation_headers(client: TestClient, mcp):
    mcp["raise"] = RuntimeError("sql-mcp unreachable")

    response = client.get("/api/v1/postgres/schemas", headers=AUTH)

    assert response.status_code == 502
    assert response.headers["Deprecation"] == "true"
    assert response.headers["Link"] == '</api/v1/sql/schemas>; rel="successor-version"'
    assert mcp["errors"][0][:2] == ("sql", "INFRA_SQL_SCHEMAS_FAILED")


def test_legacy_aliases_hidden_from_openapi_and_marked_deprecated(app_module):
    paths = app_module.app.openapi()["paths"]

    for legacy, successor in LEGACY_TO_SQL.items():
        assert legacy not in paths
        assert successor in paths
        assert SQL_ROUTES[successor].lower() in paths[successor]

    routes = {
        route.path: route
        for route in app_module.app.routes
        if isinstance(route, APIRoute) and route.path in LEGACY_TO_SQL
    }
    assert set(routes) == set(LEGACY_TO_SQL)
    for route in routes.values():
        assert route.include_in_schema is False
        assert route.deprecated is True


def test_new_sql_routes_published_in_openapi_with_dbo_default(app_module):
    paths = app_module.app.openapi()["paths"]

    for path in ("/api/v1/sql/tables", "/api/v1/sql/table"):
        schema_param = next(
            p for p in paths[path]["get"]["parameters"] if p["name"] == "schema"
        )
        assert schema_param["schema"]["default"] == "dbo"
