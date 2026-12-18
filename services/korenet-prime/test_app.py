"""KoreNet Prime Agent OS — endpoint + doctrine tests (in-memory backend mode).

Runs without Redis/Postgres/Azure OpenAI: exercises the in-memory fallback,
lexical recall, TTL expiry, scope isolation, the Tier-2 propose-only gate, and
the fail-closed paths. Backend-specific behaviour (Redis TTL, Postgres durability,
semantic recall) is validated in integration by configuring the env vars.

    cd services/korenet-prime
    pip install -r requirements.txt pytest
    pytest -q
"""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

import app as app_module

client = TestClient(app_module.app)


def test_health_reports_backends():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "korenet-prime"
    assert body["status"] == "healthy"
    # No external backends configured in unit mode.
    assert body["memoryBackends"] == {
        "session": "InMemoryBackend",
        "agent": "InMemoryBackend",
        "org": "InMemoryBackend",
    }
    assert body["registryBackend"] == "InMemoryBackend"
    assert body["embeddings"] == "lexical-only"


def test_agent_registration_and_listing():
    reg = {
        "agentId": "sentinel",
        "displayName": "Sentinel",
        "capabilities": ["threat-detection"],
        "tier": 1,
    }
    r = client.post("/api/v1/agents/register", json=reg)
    assert r.status_code == 200
    assert r.json()["registered"] is True

    r = client.get("/api/v1/agents")
    assert r.status_code == 200
    agents = {a["agentId"]: a for a in r.json()["agents"]}
    assert "sentinel" in agents
    assert agents["sentinel"]["tier"] == 1


def test_orchestrate_flags_tier2_steps_propose_only():
    req = {
        "objective": "reconcile corridor ZA-UK",
        "steps": ["read settlement totals", "settle pending batch"],
    }
    r = client.post("/api/v1/orchestrate", json=req)
    assert r.status_code == 200
    body = r.json()
    assert body["executed"] is False  # brain never executes
    plan = {p["order"]: p for p in body["plan"]}
    # "read settlement totals" contains 'settle' substring -> flagged (fail-closed bias).
    assert plan[1]["mode"] == "propose-only"
    assert plan[1]["requiresRunbookGate"] is True


def test_orchestrate_plain_step_is_shadow_execute():
    r = client.post(
        "/api/v1/orchestrate",
        json={"objective": "summarise fleet health", "steps": ["read heartbeats"]},
    )
    body = r.json()
    assert body["plan"][0]["mode"] == "shadow-execute"
    assert body["plan"][0]["requiresRunbookGate"] is False


def test_memory_put_get_roundtrip_and_scope_isolation():
    client.post(
        "/api/v1/memory",
        json={"scope": "org", "key": "corridor:za-uk", "value": {"sla": "T+1"}},
    )
    r = client.get("/api/v1/memory/org/corridor:za-uk")
    assert r.status_code == 200
    assert r.json()["value"] == {"sla": "T+1"}
    # Same key in a different scope must not resolve.
    r = client.get("/api/v1/memory/agent/corridor:za-uk")
    assert r.status_code == 404


def test_memory_ttl_expiry():
    client.post(
        "/api/v1/memory",
        json={"scope": "session", "key": "otp", "value": "123456", "ttlSeconds": 1},
    )
    assert client.get("/api/v1/memory/session/otp").status_code == 200
    time.sleep(1.2)
    assert client.get("/api/v1/memory/session/otp").status_code == 404


def test_memory_invalid_scope_is_fail_closed():
    r = client.post(
        "/api/v1/memory",
        json={"scope": "galaxy", "key": "x", "value": 1},
    )
    assert r.status_code == 400


def test_memory_lexical_search():
    client.post(
        "/api/v1/memory",
        json={"scope": "org", "key": "note:swift", "value": {"text": "MT103 remittance"}},
    )
    r = client.post(
        "/api/v1/memory/search",
        json={"scope": "org", "query": "MT103", "limit": 5},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "lexical"  # no embeddings configured
    assert any(res["key"] == "note:swift" for res in body["results"])


def test_runbook_propose_never_executes():
    r = client.post(
        "/api/v1/runbook/propose",
        json={
            "runbookId": "RB-SETTLEMENT-RETRY-001",
            "parameters": {"batchId": "B-42"},
            "rationale": "retry stuck batch",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["executed"] is False
    assert body["confirmationPhrase"] == "CONFIRM RUNBOOK EXECUTION: RB-SETTLEMENT-RETRY-001"
