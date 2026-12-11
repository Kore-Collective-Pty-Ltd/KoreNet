"""K-ALEF API surface tests — health, agents, feedback, MCP tools, dashboard."""

import json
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


_LICK_KEYS = {
    "operator-desktop": "lick-key-operator",
    "k-alef-client": "lick-key-agent",
}


@pytest.fixture(autouse=True)
def _mcp_token(monkeypatch):
    monkeypatch.setenv("KALEF_MCP_TOKEN", _MCP_TOKEN)
    monkeypatch.setenv("KALEF_MCP_LICK_KEYS", json.dumps(_LICK_KEYS))
    kalef_app._lick_seen_nonces.clear()


def _lick_headers(path, raw, key_id, timestamp=None, nonce=None, key=None):
    import time
    import uuid

    timestamp = str(int(time.time())) if timestamp is None else timestamp
    nonce = nonce or uuid.uuid4().hex
    signature = kalef_app.lick_signature(
        key or _LICK_KEYS[key_id], timestamp, nonce, "POST", path, raw
    )
    return {
        "X-Kore-LICK-KeyId": key_id,
        "X-Kore-LICK-Signature": signature,
        "X-Kore-LICK-Timestamp": timestamp,
        "X-Kore-LICK-Nonce": nonce,
    }


def _signed_post(path, body, headers=None, lick=True, key_id=None):
    headers = dict(headers or _AUTH)
    raw = json.dumps(body).encode()
    if lick:
        if key_id is None:
            bearer = headers.get("Authorization", "")
            key_id = "k-alef-client" if bearer.count(".") == 2 else "operator-desktop"
        headers.update(_lick_headers(path, raw, key_id))
    headers["Content-Type"] = "application/json"
    return client.post(path, content=raw, headers=headers)


def _rpc(path, method, params=None, req_id=1, headers=None, lick=True, key_id=None):
    body = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        body["params"] = params
    return _signed_post(path, body, headers=headers, lick=lick, key_id=key_id)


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
    r = _signed_post("/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"})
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


def _fleet_jwt(private_key, **overrides):
    import time

    import jwt

    now = int(time.time())
    claims = {
        "iss": "https://auth.korenet.cloud",
        "aud": "korenet-fleet",
        "sub": "k-alef-client",
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return jwt.encode(claims, private_key, algorithm="RS256")


@pytest.fixture
def _fleet_keys(monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_pem = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .decode()
    )
    monkeypatch.setenv("KORENET_JWT_PUBLIC_KEY", public_pem)
    monkeypatch.setenv("KALEF_MCP_JWT_SUBJECTS", "k-alef-client, other-granted")
    return key


def test_mcp_accepts_fleet_jwt_without_shared_token(monkeypatch, _fleet_keys):
    monkeypatch.delenv("KALEF_MCP_TOKEN")
    token = _fleet_jwt(_fleet_keys)
    for path in ("/mcp", "/mqsga/mcp"):
        r = _rpc(path, "tools/list", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200


def test_mcp_rejects_fleet_jwt_with_wrong_audience_issuer_or_expiry(_fleet_keys):
    import time

    from cryptography.hazmat.primitives.asymmetric import rsa

    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    bad = [
        _fleet_jwt(_fleet_keys, aud="someone-else"),
        _fleet_jwt(_fleet_keys, iss="https://evil.example"),
        _fleet_jwt(_fleet_keys, exp=int(time.time()) - 60),
        _fleet_jwt(other),
    ]
    for token in bad:
        r = _rpc("/mcp", "tools/list", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


def test_mcp_rejects_fleet_jwt_for_subject_not_granted(monkeypatch, _fleet_keys):
    token = _fleet_jwt(_fleet_keys, sub="ungranted-agent")
    r = _rpc("/mcp", "tools/list", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
    monkeypatch.delenv("KALEF_MCP_JWT_SUBJECTS")
    token = _fleet_jwt(_fleet_keys)
    r = _rpc("/mcp", "tools/list", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_mcp_auth_rejection_emits_correlated_event(capsys, _fleet_keys):
    token = _fleet_jwt(_fleet_keys, aud="someone-else")
    _rpc("/mcp", "tools/list", headers={"Authorization": f"Bearer {token}"})
    events = [
        json.loads(line)["korenet_event"]
        for line in capsys.readouterr().out.splitlines()
        if line.startswith('{"korenet_event"')
    ]
    rejected = [e for e in events if e.get("eventType") == "kalef.mcp.auth_rejected"]
    assert rejected and rejected[-1].get("correlationId")


# ---------------------------------------------------------------- inbound LICK


def test_mcp_requires_lick_signature_on_both_servers():
    for path in ("/mcp", "/mqsga/mcp"):
        assert _rpc(path, "tools/list").status_code == 200
        assert _rpc(path, "tools/list", lick=False).status_code == 401


def test_mcp_fails_closed_without_lick_keys(monkeypatch):
    monkeypatch.delenv("KALEF_MCP_LICK_KEYS")
    assert _rpc("/mcp", "tools/list").status_code == 503
    monkeypatch.setenv("KALEF_MCP_LICK_KEYS", "not-json")
    assert _rpc("/mcp", "tools/list").status_code == 503


def test_missing_lick_keys_emit_correlated_event(monkeypatch, capsys):
    monkeypatch.delenv("KALEF_MCP_LICK_KEYS")
    _rpc("/mcp", "tools/list")
    events = [
        json.loads(line)["korenet_event"]
        for line in capsys.readouterr().out.splitlines()
        if line.startswith('{"korenet_event"')
    ]
    rejected = [e for e in events if e.get("eventType") == "kalef.mcp.auth_rejected"]
    assert rejected and rejected[-1].get("correlationId")


def test_mcp_rejects_bad_stale_unknown_or_tampered_lick():
    import time

    raw = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
    cases = [
        _lick_headers("/mcp", raw, "operator-desktop", key="wrong-key"),
        _lick_headers(
            "/mcp", raw, "operator-desktop", timestamp=str(int(time.time()) - 3600)
        ),
        _lick_headers("/mcp", raw, "operator-desktop", timestamp="soon"),
        _lick_headers("/mcp", raw, "operator-desktop", timestamp="9" * 309),
        {
            **_lick_headers("/mcp", raw, "operator-desktop"),
            "X-Kore-LICK-Signature": ("é" * 64).encode("latin-1"),
        },
        {
            **_lick_headers("/mcp", raw, "operator-desktop"),
            "X-Kore-LICK-KeyId": "nobody",
        },
        _lick_headers("/mqsga/mcp", raw, "operator-desktop"),
        _lick_headers("/mcp", raw + b" ", "operator-desktop"),
    ]
    for lick in cases:
        r = client.post(
            "/mcp",
            content=raw,
            headers={**_AUTH, **lick, "Content-Type": "application/json"},
        )
        assert r.status_code == 401, lick


def test_mcp_rejects_replayed_lick_nonce():
    raw = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
    headers = {
        **_AUTH,
        **_lick_headers("/mcp", raw, "operator-desktop"),
        "Content-Type": "application/json",
    }
    assert client.post("/mcp", content=raw, headers=headers).status_code == 200
    assert client.post("/mcp", content=raw, headers=headers).status_code == 401


def test_mcp_jwt_caller_must_sign_with_its_own_lick_key(monkeypatch, _fleet_keys):
    monkeypatch.delenv("KALEF_MCP_TOKEN")
    bearer = {"Authorization": f"Bearer {_fleet_jwt(_fleet_keys)}"}
    assert _rpc("/mcp", "tools/list", headers=bearer).status_code == 200
    r = _rpc("/mcp", "tools/list", headers=bearer, key_id="operator-desktop")
    assert r.status_code == 401


def test_lick_rejection_emits_correlated_event(capsys):
    _rpc("/mcp", "tools/list", lick=False)
    events = [
        json.loads(line)["korenet_event"]
        for line in capsys.readouterr().out.splitlines()
        if line.startswith('{"korenet_event"')
    ]
    rejected = [e for e in events if e.get("eventType") == "kalef.mcp.auth_rejected"]
    assert rejected and rejected[-1].get("correlationId")
