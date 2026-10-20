"""KUAO (Wave 002) tests — agent registry, approval inbox, policy evaluation
and the new autonomous work-type handlers (in-memory backend).

    cd services/omegaprime
    pytest -q
"""

from __future__ import annotations

import json
import uuid

import app as app_module
import models
import pytest
import store as storemod
from fastapi.testclient import TestClient
from registry import MissionRegistry
from worker import HANDLERS, WorkContext

import policy

client = TestClient(app_module.app)
_store = app_module._store


def _mid() -> str:
    return f"K-{uuid.uuid4().hex[:8].upper()}"


def _register_mission(mid: str, risk: str = "LOW", status: str = "PROPOSED", **fields):
    client.post(
        "/api/v1/missions",
        json={
            "missionId": mid,
            "programId": "TEST",
            "missionType": "engineering",
            "missionName": "kuao mission",
            "requestedBy": "t",
            "accountableOwner": "o",
            "riskClassification": risk,
            **fields,
        },
    )
    _advance(mid, status)


def _advance(mid: str, status: str):
    path = {
        "PROPOSED": [],
        "VALIDATED": ["VALIDATED"],
        "APPROVED": ["VALIDATED", "APPROVED"],
        "QUEUED": ["VALIDATED", "APPROVED", "QUEUED"],
        "ASSIGNED": ["VALIDATED", "APPROVED", "QUEUED", "ASSIGNED"],
        "EXECUTING": ["VALIDATED", "APPROVED", "QUEUED", "ASSIGNED", "EXECUTING"],
        "TESTING": [
            "VALIDATED",
            "APPROVED",
            "QUEUED",
            "ASSIGNED",
            "EXECUTING",
            "TESTING",
        ],
        "AWAITING_APPROVAL": ["AWAITING_APPROVAL"],
    }[status]
    for to in path:
        body = {"toStatus": to, "actor": "t"}
        if to == "APPROVED":
            body.update(approvedBy="approver", approvalReference="ref-1")
        r = client.post(f"/api/v1/missions/{mid}/transition", json=body)
        assert r.status_code == 200, r.text


def _ctx(worker: str, mid: str, wt: str, payload: dict) -> WorkContext:
    client.post(
        "/api/v1/kernel/enqueue",
        json={
            "missionId": mid,
            "workType": wt,
            "payload": payload,
            "idempotencyKey": f"{mid}-{wt}-{uuid.uuid4().hex[:6]}",
        },
    )
    item = client.post(
        "/api/v1/kernel/acquire",
        json={"workerId": worker, "workTypes": [wt], "leaseSeconds": 60},
    ).json()["workItem"]
    ctx = WorkContext(
        app_module._kernel, MissionRegistry(_store), _store, worker, item, 60
    )
    ctx.stop_requested = False
    return ctx


@pytest.fixture(autouse=True)
def program():
    client.post(
        "/api/v1/programs",
        json={
            "programId": "TEST",
            "programName": "t",
            "accountableOwner": "o",
            "actor": "t",
        },
    )


# ---------------------------------------------------------------- agents


def test_agent_registry_crud_and_match():
    aid = f"agent-{uuid.uuid4().hex[:6]}"
    r = client.post(
        "/api/v1/agents",
        json={
            "agentId": aid,
            "displayName": "Test Agent",
            "capabilityTags": ["engineering", "diagnostics"],
            "authorityTier": "operator",
            "maxRisk": "MEDIUM",
            "endpoint": "sb://topic",
            "actor": "t",
        },
    )
    assert r.status_code == 201
    assert client.get(f"/api/v1/agents/{aid}").json()["agentId"] == aid
    assert any(
        a["agentId"] == aid for a in client.get("/api/v1/agents").json()["agents"]
    )

    matches = _store.match_agents(["engineering"], "MEDIUM")
    assert matches and matches[0]["agentId"] == aid
    # Ceiling: MEDIUM agent must NOT match a HIGH mission.
    assert aid not in [
        a["agentId"] for a in _store.match_agents(["engineering"], "HIGH")
    ]


def test_agent_register_rejects_bad_risk():
    r = client.post(
        "/api/v1/agents",
        json={"agentId": "a-x", "displayName": "x", "maxRisk": "NUCLEAR", "actor": "t"},
    )
    assert r.status_code == 400


# ----------------------------------------------------------- approval inbox


def test_approval_inbox_and_grant():
    mid = _mid()
    _register_mission(mid, status="AWAITING_APPROVAL")
    inbox = client.get("/api/v1/approvals/inbox").json()["inbox"]
    entry = next(e for e in inbox if e["missionId"] == mid)
    assert entry["lastTransition"]["toStatus"] == "AWAITING_APPROVAL"

    r = client.post(
        f"/api/v1/approvals/{mid}/grant",
        json={"approvedBy": "owner", "approvalReference": "pnr-1", "actor": "owner"},
    )
    assert r.status_code == 200
    assert client.get(f"/api/v1/missions/{mid}").json()["executionStatus"] == "APPROVED"


def test_grant_rejected_when_not_awaiting():
    mid = _mid()
    _register_mission(mid, status="VALIDATED")
    r = client.post(
        f"/api/v1/approvals/{mid}/grant",
        json={"approvedBy": "o", "approvalReference": "r", "actor": "o"},
    )
    assert r.status_code == 409


# ---------------------------------------------------------------- handlers


def test_plan_creates_children_with_dependency_chain():
    mid = _mid()
    _register_mission(
        mid,
        status="APPROVED",
        executionPlan={
            "steps": [
                {"missionName": "step one"},
                {"missionName": "step two"},
                {"missionName": "step three"},
            ]
        },
    )
    ctx = _ctx("w1", mid, "plan", {})
    out = HANDLERS["plan"](ctx)
    assert out["planned"] == 3
    for cid in out["children"]:
        assert _store.get_mission(cid)["executionStatus"] == "VALIDATED"
        assert _store.get_mission(cid)["parentMissionId"] == mid
    # Chain: S02 -> S01, S03 -> S02
    assert _store.list_dependencies(out["children"][1]) == [out["children"][0]]
    assert _store.list_dependencies(out["children"][2]) == [out["children"][1]]


def test_plan_high_risk_escalates():
    mid = _mid()
    # VALIDATED carries no recorded approval — the plan handler must escalate.
    _register_mission(
        mid,
        risk="HIGH",
        status="VALIDATED",
        executionPlan={"steps": [{"missionName": "s"}]},
    )
    ctx = _ctx("w1", mid, "plan", {})
    out = HANDLERS["plan"](ctx)
    assert out["escalated"] is True and out["planned"] == 0
    assert _store.get_mission(mid)["executionStatus"] == "AWAITING_APPROVAL"


def test_delegate_assigns_and_advances():
    aid = f"agent-{uuid.uuid4().hex[:6]}"
    tag = f"del-{uuid.uuid4().hex[:6]}"
    client.post(
        "/api/v1/agents",
        json={
            "agentId": aid,
            "displayName": "Delegator",
            "capabilityTags": ["engineering", tag],
            "maxRisk": "MEDIUM",
            "actor": "t",
        },
    )
    mid = _mid()
    _register_mission(mid, status="QUEUED", assignedAgent="placeholder")
    ctx = _ctx("w1", mid, "delegate", {"tags": [tag]})
    out = HANDLERS["delegate"](ctx)
    assert out["delegated"] is True and out["agentId"] == aid
    m = _store.get_mission(mid)
    assert m["assignedAgent"] == aid and m["executionStatus"] == "ASSIGNED"


def test_delegate_no_matching_agent_escalates():
    mid = _mid()
    _register_mission(mid, status="QUEUED")
    ctx = _ctx("w1", mid, "delegate", {"tags": [f"no-such-{uuid.uuid4().hex[:6]}"]})
    out = HANDLERS["delegate"](ctx)
    assert out["delegated"] is False and out["escalated"] is True
    assert _store.get_mission(mid)["executionStatus"] == "AWAITING_APPROVAL"


def test_verify_external_passes_on_evidence():
    mid = _mid()
    _register_mission(
        mid,
        status="TESTING",
        assignedAgent="w",
        acceptanceCriteria={"minEvidenceRefs": 1},
    )
    client.post(
        f"/api/v1/missions/{mid}/references",
        json={"referenceKind": "EVIDENCE", "referenceUri": "ev://1"},
    )
    ctx = _ctx("w1", mid, "verify_external", {})
    out = HANDLERS["verify_external"](ctx)
    assert out["passed"] is True and out["transitioned"] == "VERIFIED"
    assert _store.get_mission(mid)["executionStatus"] == "VERIFIED"


def test_verify_external_fails_without_evidence():
    mid = _mid()
    _register_mission(
        mid,
        status="TESTING",
        assignedAgent="w",
        acceptanceCriteria={"minEvidenceRefs": 1},
    )
    ctx = _ctx("w1", mid, "verify_external", {})
    out = HANDLERS["verify_external"](ctx)
    assert out["passed"] is False
    assert _store.get_mission(mid)["executionStatus"] == "FAILED"


def test_reconcile_low_risk_enqueues_remediation():
    mid = _mid()
    _register_mission(
        mid,
        status="EXECUTING",
        assignedAgent="w",
        desiredState=json.dumps({"replicas": 3, "version": "2"}),
        currentState=json.dumps({"replicas": 1, "version": "2"}),
    )
    ctx = _ctx("w1", mid, "reconcile", {})
    out = HANDLERS["reconcile"](ctx)
    assert out["action"] == "remediation-mission"
    assert set(out["drift"].keys()) == {"replicas"}
    assert _store.get_mission(f"{mid}-REMEDIATE") is not None


def test_reconcile_high_risk_escalates():
    mid = _mid()
    _register_mission(
        mid,
        risk="HIGH",
        status="EXECUTING",
        assignedAgent="w",
        desiredState=json.dumps({"a": 1}),
        currentState=json.dumps({"a": 0}),
    )
    ctx = _ctx("w1", mid, "reconcile", {})
    out = HANDLERS["reconcile"](ctx)
    assert out["action"] == "escalated"
    assert _store.get_mission(mid)["executionStatus"] == "AWAITING_APPROVAL"


def test_evaluate_writes_outcome():
    mid = _mid()
    _register_mission(mid, status="EXECUTING", assignedAgent="w")
    ctx = _ctx("w1", mid, "evaluate", {})
    out = HANDLERS["evaluate"](ctx)
    assert out["workItems"] >= 1
    outcomes = _store.list_outcomes(mid)
    assert outcomes and outcomes[-1]["outcomeKind"] == "evaluation"


def test_escalate_handler_moves_to_inbox():
    mid = _mid()
    _register_mission(mid, status="EXECUTING", assignedAgent="w")
    ctx = _ctx("w1", mid, "escalate", {"reason": "operator requested"})
    out = HANDLERS["escalate"](ctx)
    assert out["escalated"] is True
    assert _store.get_mission(mid)["executionStatus"] == "AWAITING_APPROVAL"


# ----------------------------------------------------------------- policy


def test_policy_static_rules():
    ev = policy.PolicyEvaluator(endpoint="")
    low = ev.evaluate("delegate", {"riskClassification": "LOW"}, "w")
    assert low.allowed and not low.requiresApproval
    fin = ev.evaluate("delegate", {"riskClassification": "FINANCIAL"}, "w")
    assert fin.requiresApproval


def test_policy_external_unreachable_fails_closed():
    ev = policy.PolicyEvaluator(endpoint="http://127.0.0.1:1/nope", timeout_seconds=0.5)
    d = ev.evaluate("delegate", {"riskClassification": "LOW"}, "w")
    assert d.requiresApproval is True and d.source == "external-failclosed"
