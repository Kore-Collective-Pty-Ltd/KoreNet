"""K-ALEF API surface tests — health, agents, feedback, MCP tools, dashboard."""

import os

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
    r = client.post("/api/v1/agents", json={
        "agentId": "test-agent", "agentName": "Test Agent",
        "agentRole": "tester", "agentOwner": "korenet",
        "actor": "pytest", "capabilityTags": ["testing"],
    })
    assert r.status_code == 201
    agent = r.json()
    assert agent["status"] == "REGISTERED"
    r = client.post("/api/v1/agents/test-agent/activate?actor=pytest")
    assert r.json()["status"] == "ACTIVE"
    r = client.get("/api/v1/agents/test-agent")
    assert r.json()["agentId"] == "test-agent"


def test_feedback_and_learning_status():
    r = client.post("/api/v1/feedback", json={
        "agentId": "test-agent", "channel": "user_rating",
        "sentiment": "HELPFUL", "submittedBy": "pytest",
    })
    assert r.status_code == 201
    r = client.get("/api/v1/agents/test-agent/learning-status")
    body = r.json()
    assert body["feedbackCount"] >= 1


def test_outcome_requires_evidence_for_positive():
    r = client.post("/api/v1/outcomes", json={
        "agentId": "test-agent", "outcomeClass": "VERIFIED_SUCCESS",
        "subjectRef": "t1", "reportedBy": "pytest",
    })
    assert r.status_code == 201
    assert r.json()["verified"] is False


def test_improvement_forbidden_field_via_api():
    r = client.post("/api/v1/improvements", json={
        "kind": "task_prompt", "title": "x", "gapDescription": "g",
        "candidateDiff": {"rbac": {"role": "admin"}}, "actor": "pytest",
    })
    assert r.status_code == 400


def test_mcp_tools_surface():
    r = client.get("/mcp/tools")
    assert r.status_code == 200
    names = {t["name"] for t in r.json()["tools"]}
    for expected in ("omega50_get_programme_status", "kpaef_get_worker_health",
                     "mqsga_get_audit_status", "agent_submit_feedback",
                     "agent_get_learning_status"):
        assert expected in names


def test_mcp_invoke_learning_status():
    r = client.post("/mcp/invoke/agent_get_learning_status",
                    json={"agentId": "test-agent"})
    assert r.status_code == 200
    assert r.json()["agentId"] == "test-agent"


def test_mcp_invoke_unknown():
    r = client.post("/mcp/invoke/not_a_tool", json={})
    assert r.json()["error"].startswith("unknown tool")


def test_approval_card_flow():
    r = client.post("/api/v1/approvals", json={
        "approvalType": "PRODUCTION_DEPLOYMENT",
        "transactionOrChangeId": "chg-api-1", "environment": "prod",
        "requestor": "builder", "approverPool": ["alice"],
        "description": "deploy", "riskClassification": "MEDIUM",
    })
    assert r.status_code == 201
    appr = r.json()
    assert appr["state"] == "PENDING"
    r = client.get(f"/api/v1/approvals/{appr['id']}/card")
    assert r.json()["type"] == "AdaptiveCard"


def test_dashboard_shape():
    r = client.get("/api/v1/dashboard")
    body = r.json()
    for key in ("agents", "feedback", "outcomes", "knowledge", "memory",
                "improvements", "models", "experiments", "approvals",
                "releases", "predictions", "participation", "adapters"):
        assert key in body


def test_adapters_honest_capabilities():
    r = client.get("/api/v1/adapters/chatgpt/participation")
    body = r.json()
    assert body["participates"] is True
    assert body["capabilities"]["federatedTraining"] is False
