"""K-ALEF API surface tests — health, agents, feedback, MCP tools, dashboard."""

import os

import pytest

os.environ.pop("KALEF_REQUIRE_MSSQL", None)
os.environ.pop("KALEF_SQL_SERVER", None)
os.environ.pop("KALEF_SQL_DATABASE", None)

import app as kalef_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(kalef_app.app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "kalef"
    assert body["backend"] == "MemoryStore"


def test_agent_lifecycle_via_api():
    r = client.post(
        "/api/v1/agents",
        json={
            "agentId": "test-agent",
            "agentName": "Test Agent",
            "agentRole": "tester",
            "agentOwner": "korenet",
            "actor": "pytest",
            "capabilityTags": ["testing"],
        },
    )
    assert r.status_code == 201
    agent = r.json()
    assert agent["status"] == "REGISTERED"
    r = client.post("/api/v1/agents/test-agent/activate?actor=pytest")
    assert r.json()["status"] == "ACTIVE"
    r = client.get("/api/v1/agents/test-agent")
    assert r.json()["agentId"] == "test-agent"


def test_feedback_and_learning_status():
    r = client.post(
        "/api/v1/feedback",
        json={
            "agentId": "test-agent",
            "channel": "user_rating",
            "sentiment": "HELPFUL",
            "submittedBy": "pytest",
        },
    )
    assert r.status_code == 201
    r = client.get("/api/v1/agents/test-agent/learning-status")
    body = r.json()
    assert body["feedbackCount"] >= 1


def test_outcome_requires_evidence_for_positive():
    r = client.post(
        "/api/v1/outcomes",
        json={
            "agentId": "test-agent",
            "outcomeClass": "VERIFIED_SUCCESS",
            "subjectRef": "t1",
            "reportedBy": "pytest",
        },
    )
    assert r.status_code == 201
    assert r.json()["verified"] is False


def test_improvement_forbidden_field_via_api():
    r = client.post(
        "/api/v1/improvements",
        json={
            "kind": "task_prompt",
            "title": "x",
            "gapDescription": "g",
            "candidateDiff": {"rbac": {"role": "admin"}},
            "actor": "pytest",
        },
    )
    assert r.status_code == 400


def test_mcp_tools_surface():
    r = client.get("/mcp/tools")
    assert r.status_code == 200
    names = {t["name"] for t in r.json()["tools"]}
    for expected in (
        "omega50_get_programme_status",
        "kpaef_get_worker_health",
        "mqsga_get_audit_status",
        "agent_submit_feedback",
        "agent_get_learning_status",
    ):
        assert expected in names


def test_mcp_invoke_learning_status():
    r = client.post(
        "/mcp/invoke/agent_get_learning_status", json={"agentId": "test-agent"}
    )
    assert r.status_code == 200
    assert r.json()["agentId"] == "test-agent"


def test_mcp_invoke_unknown():
    r = client.post("/mcp/invoke/not_a_tool", json={})
    assert r.json()["error"].startswith("unknown tool")


def test_approval_card_flow():
    r = client.post(
        "/api/v1/approvals",
        json={
            "approvalType": "PRODUCTION_DEPLOYMENT",
            "transactionOrChangeId": "chg-api-1",
            "environment": "prod",
            "requestor": "builder",
            "approverPool": ["alice"],
            "description": "deploy",
            "riskClassification": "MEDIUM",
        },
    )
    assert r.status_code == 201
    appr = r.json()
    assert appr["state"] == "PENDING"
    r = client.get(f"/api/v1/approvals/{appr['id']}/card")
    assert r.json()["type"] == "AdaptiveCard"


def test_dashboard_shape():
    r = client.get("/api/v1/dashboard")
    body = r.json()
    for key in (
        "agents",
        "feedback",
        "outcomes",
        "knowledge",
        "memory",
        "improvements",
        "models",
        "experiments",
        "approvals",
        "releases",
        "predictions",
        "participation",
        "adapters",
    ):
        assert key in body


def test_adapters_honest_capabilities():
    r = client.get("/api/v1/adapters/chatgpt/participation")
    body = r.json()
    assert body["participates"] is True
    assert body["capabilities"]["federatedTraining"] is False


_MCP_TOKEN = "test-mcp-token"
_AUTH = {"Authorization": f"Bearer {_MCP_TOKEN}"}


@pytest.fixture(autouse=True)
def _mcp_token(monkeypatch):
    monkeypatch.setenv("KALEF_MCP_TOKEN", _MCP_TOKEN)


def _rpc(path, method, params=None, req_id=1, headers=None):
    body = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        body["params"] = params
    return client.post(path, json=body, headers=headers or _AUTH)


def test_mcp_jsonrpc_initialize_and_list():
    r = _rpc("/mcp", "initialize", {})
    assert r.status_code == 200
    assert r.json()["result"]["serverInfo"]["name"] == "kalef-mcp"
    names = {t["name"] for t in _rpc("/mcp", "tools/list").json()["result"]["tools"]}
    assert "agent_get_learning_status" in names and "mqsga_get_audit_status" in names


def test_mcp_jsonrpc_call_matches_rest_invoke():
    r = _rpc(
        "/mcp", "tools/call", {"name": "agent_get_learning_status", "arguments": {}}
    )
    result = r.json()["result"]
    assert result["isError"] is False
    assert result["content"][0]["type"] == "text"


def test_mcp_jsonrpc_unknown_tool_and_method():
    assert (
        _rpc("/mcp", "tools/call", {"name": "not_a_tool"}).json()["error"]["code"]
        == -32602
    )
    assert _rpc("/mcp", "bogus").json()["error"]["code"] == -32601


def test_mcp_jsonrpc_notification_is_accepted_without_body():
    r = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers=_AUTH,
    )
    assert r.status_code == 202


def test_mqsga_mcp_serves_only_mqsga_tools():
    tools = _rpc("/mqsga/mcp", "tools/list").json()["result"]["tools"]
    assert tools and all(t["name"].startswith("mqsga_") for t in tools)
    refused = _rpc(
        "/mqsga/mcp", "tools/call", {"name": "agent_submit_feedback", "arguments": {}}
    )
    assert refused.json()["error"]["code"] == -32602


def test_mcp_jsonrpc_fails_closed_without_token(monkeypatch):
    assert (
        _rpc(
            "/mcp", "tools/list", headers={"Authorization": "Bearer wrong"}
        ).status_code
        == 401
    )
    assert _rpc("/mqsga/mcp", "tools/list", headers={"X-None": "1"}).status_code == 401
    monkeypatch.delenv("KALEF_MCP_TOKEN")
    assert _rpc("/mcp", "tools/list").status_code == 503


def test_mcp_jsonrpc_advertises_required_arguments():
    tools = {t["name"]: t for t in _rpc("/mcp", "tools/list").json()["result"]["tools"]}
    evidence = tools["mqsga_get_certification_evidence"]["inputSchema"]
    assert evidence["required"] == ["improvementId"]
    assert (
        "submittedBy" not in tools["agent_submit_feedback"]["inputSchema"]["properties"]
    )


def test_mcp_jsonrpc_write_attribution_is_not_caller_selected(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        kalef_app._mcp, "invoke", lambda name, args: seen.update(args) or {"ok": True}
    )
    _rpc(
        "/mcp",
        "tools/call",
        {
            "name": "agent_submit_feedback",
            "arguments": {"agentId": "a", "submittedBy": "x"},
        },
    )
    assert seen["submittedBy"] == "kalef-mcp"


def test_mcp_jsonrpc_tool_exception_emits_error_event(monkeypatch):
    events = []

    def boom(name, args):
        raise RuntimeError("store down")

    monkeypatch.setattr(kalef_app._mcp, "invoke", boom)
    monkeypatch.setattr(
        kalef_app._publisher,
        "emit",
        lambda et, cid, payload=None, **kw: events.append((et, cid)),
    )
    result = _rpc("/mcp", "tools/call", {"name": "agent_get_learning_status"}).json()[
        "result"
    ]
    assert result["isError"] is True
    assert events and events[0][0] == "kalef.mcp.tool_failed" and events[0][1]


def test_mcp_jsonrpc_rejects_non_object_arguments():
    r = _rpc(
        "/mcp", "tools/call", {"name": "agent_get_learning_status", "arguments": "x"}
    )
    assert r.status_code == 200
    assert r.json()["error"]["code"] == -32602
