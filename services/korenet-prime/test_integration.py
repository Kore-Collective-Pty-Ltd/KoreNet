"""KoreNet Prime — end-to-end integration test.

Walks a realistic operator scenario through the whole Agent OS surface via the
FastAPI app, proving the subsystems cooperate: health → agent registry →
orchestration (Tier-2 gate) → memory fabric → identity/trust → command centre
posture escalation → knowledge graph traversal → runbook propose-only.

Runs in in-memory mode (no external services). Complements the per-module unit
suites (test_app / test_trust / test_commandcentre / test_knowledgegraph /
test_eventfabric).
"""

from __future__ import annotations

from fastapi.testclient import TestClient

import app as app_module

client = TestClient(app_module.app)


def test_end_to_end_operator_scenario():
    # 1) Health reports every subsystem wired up.
    h = client.get("/health").json()
    assert h["status"] == "healthy"
    assert set(h["memoryBackends"]) == {"session", "agent", "org"}
    assert "stdout" in h["eventSinks"]

    # 2) Register two fleet agents (one autonomous-eligible, one propose-only).
    for reg in (
        {"agentId": "sentinel", "displayName": "Sentinel",
         "capabilities": ["threat-detection"], "tier": 1},
        {"agentId": "admiral-togo", "displayName": "Admiral Togo",
         "capabilities": ["routing"], "tier": 2},
    ):
        assert client.post("/api/v1/agents/register", json=reg).json()["registered"]
    agents = client.get("/api/v1/agents").json()
    assert agents["count"] >= 2

    # 3) Orchestrate a mixed plan — the settlement step must be propose-only.
    plan = client.post(
        "/api/v1/orchestrate",
        json={"objective": "reconcile ZA-UK",
              "steps": ["read settlement totals", "release funds to beneficiary"]},
    ).json()
    assert plan["executed"] is False
    assert any(p["requiresRunbookGate"] for p in plan["plan"])

    # 4) Memory fabric: store org knowledge, then read it back.
    client.post("/api/v1/memory", json={
        "scope": "org", "key": "corridor:za-uk", "value": {"sla": "T+1"}})
    got = client.get("/api/v1/memory/org/corridor:za-uk").json()
    assert got["value"]["sla"] == "T+1"

    # 5) Identity & trust: mint + verify a KoreID token.
    mint = client.post("/api/v1/identity/mint", json={
        "subject": "agent:sentinel", "tier": 1, "scope": ["read:events"]}).json()
    verify = client.post("/api/v1/identity/verify", json={"token": mint["token"]}).json()
    assert verify["valid"] and verify["claims"]["sub"] == "agent:sentinel"

    # 6) Command Centre: healthy fleet is GREEN, then a CRITICAL alert -> RED.
    client.post("/api/v1/gadget/signal", json={
        "kind": "heartbeat", "id": "sentinel", "status": "healthy"})
    assert client.get("/api/v1/gadget/overview").json()["posture"] == "GREEN"
    client.post("/api/v1/gadget/signal", json={
        "kind": "alert", "id": "intrusion-1", "severity": "CRITICAL",
        "source": "sentinel", "summary": "unauthorized access"})
    ov = client.get("/api/v1/gadget/overview").json()
    assert ov["posture"] == "RED"
    assert ov["threats"]["bySeverity"]["CRITICAL"] == 1

    # 7) Knowledge graph: build entities + relation, traverse a path.
    client.post("/api/v1/graph/nodes", json={"id": "corridor:za-uk", "type": "Corridor"})
    client.post("/api/v1/graph/nodes", json={"id": "bank:absa", "type": "Bank"})
    client.post("/api/v1/graph/relations", json={
        "src": "corridor:za-uk", "dst": "bank:absa", "relType": "ORIGINATES"})
    path = client.get("/api/v1/graph/path",
                      params={"src": "corridor:za-uk", "dst": "bank:absa"}).json()
    assert path["found"] and path["path"] == ["corridor:za-uk", "bank:absa"]

    # 8) Runbook proposal is PROPOSE-ONLY and returns the confirmation phrase.
    rb = client.post("/api/v1/runbook/propose", json={
        "runbookId": "RB-SETTLEMENT-RETRY-001", "parameters": {},
        "rationale": "retry stuck batch"}).json()
    assert rb["executed"] is False
    assert rb["confirmationPhrase"] == "CONFIRM RUNBOOK EXECUTION: RB-SETTLEMENT-RETRY-001"


def test_relate_missing_node_is_fail_closed_over_http():
    r = client.post("/api/v1/graph/relations", json={
        "src": "ghost:a", "dst": "ghost:b", "relType": "X"})
    assert r.status_code == 400


def test_high_risk_access_is_denied_over_http():
    r = client.post("/api/v1/access/risk-score", json={"signals": {
        "deviceAttested": False, "passkeyPresent": False,
        "knownDevice": False, "impossibleTravel": True}}).json()
    assert r["decision"] == "deny"
