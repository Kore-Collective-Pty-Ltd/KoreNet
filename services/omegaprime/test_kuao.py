"""KUAO wave-002 tests — capability registry, policy gate, decomposition,
delegation, escalation, outcome verification and learning feedback
(in-memory backend).

    cd services/omegaprime
    pytest test_kuao.py -q
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

import app as app_module
import capabilities as capmod
import kuao as kuaomod
import models
from worker import HANDLERS, WorkContext
from registry import MissionRegistry

client = TestClient(app_module.app)
_store = app_module._store
_kernel = app_module._kernel


def _mid() -> str:
    return f"K-{uuid.uuid4().hex[:8].upper()}"


def _mission(risk: str = "LOW", status_path=("VALIDATED", "APPROVED"),
             plan: dict | None = None) -> str:
    client.post("/api/v1/programs", json={
        "programId": "TEST", "programName": "t", "accountableOwner": "o",
        "actor": "t"})
    mid = _mid()
    body = {
        "missionId": mid, "programId": "TEST", "missionType": "engineering",
        "missionName": "kuao mission", "requestedBy": "t",
        "accountableOwner": "o", "assignedAgent": "w",
        "riskClassification": risk,
    }
    if plan is not None:
        body["executionPlan"] = plan
    client.post("/api/v1/missions", json=body)
    for to in status_path:
        r = {"toStatus": to, "actor": "t"}
        if to == "APPROVED":
            r.update(approvedBy="owner", approvalReference="ref-1")
        client.post(f"/api/v1/missions/{mid}/transition", json=r)
    return mid


def _ctx(worker: str, item: dict, lease: int = 60) -> WorkContext:
    ctx = WorkContext(_kernel, MissionRegistry(_store), _store,
                      worker, item, lease)
    ctx.stop_requested = False
    return ctx


def _lease(worker: str, wt: str):
    return client.post("/api/v1/kernel/acquire", json={
        "workerId": worker, "workTypes": [wt],
        "leaseSeconds": 60}).json()["workItem"]


# ----------------------------------------------------------- capability store


def test_capability_upsert_and_list():
    r = client.post("/api/v1/capabilities", json={
        "agentId": "agent-x", "displayName": "Agent X",
        "skills": ["diagnostics", "plan"], "workTypes": ["plan"],
        "maxAutonomy": "A3", "actor": "t"})
    assert r.status_code == 201
    cap = r.json()["capability"]
    assert cap["agentId"] == "agent-x" and cap["maxAutonomy"] == "A3"
    r = client.get("/api/v1/capabilities", params={"workType": "plan"})
    assert any(c["agentId"] == "agent-x" for c in r.json()["capabilities"])


def test_capability_upsert_validates_autonomy():
    r = client.post("/api/v1/capabilities", json={
        "agentId": "bad-agent", "maxAutonomy": "A9", "actor": "t"})
    assert r.status_code == 400


def test_match_candidates_ranks_work_type_holders():
    client.post("/api/v1/capabilities", json={
        "agentId": "planner", "skills": [], "workTypes": ["plan"], "actor": "t"})
    client.post("/api/v1/capabilities", json={
        "agentId": "skilled", "skills": ["plan"], "workTypes": [], "actor": "t"})
    r = client.get("/api/v1/capabilities/match", params={"workType": "plan"})
    cands = r.json()["candidates"]
    ids = [c["candidateId"] for c in cands]
    scores = {c["candidateId"]: c["score"] for c in cands}
    assert ids.index("planner") < ids.index("skilled")
    assert scores["planner"] > scores["skilled"]


def test_match_respects_autonomy_ceiling():
    client.post("/api/v1/capabilities", json={
        "agentId": "low-auto", "workTypes": ["plan"], "maxAutonomy": "A1",
        "actor": "t"})
    r = client.get("/api/v1/capabilities/match",
                   params={"workType": "plan", "minAutonomy": "A4"})
    assert all(c["candidateId"] != "low-auto" for c in r.json()["candidates"])


# ------------------------------------------------------------------ policy gate


def test_policy_gate_blocks_financial_and_preapproval():
    assert not kuaomod.policy_gate(
        {"riskClassification": "FINANCIAL",
         "executionStatus": "APPROVED"})["allowed"]
    assert not kuaomod.policy_gate(
        {"riskClassification": "LOW",
         "executionStatus": "PROPOSED"})["allowed"]
    assert kuaomod.policy_gate(
        {"riskClassification": "LOW",
         "executionStatus": "APPROVED"})["allowed"]


def test_decompose_steps_validates_shape():
    try:
        kuaomod.decompose_steps({"missionId": "M"},
                                [{"noworktype": True}])
        assert False, "expected PlanError"
    except kuaomod.PlanError:
        pass
    steps = kuaomod.decompose_steps({"missionId": "M"}, [
        {"workType": "verify", "payload": {"x": 1}, "priority": 10}])
    assert steps[0]["idempotencyKey"] == "M:plan:0:verify"


# -------------------------------------------------------------------- handlers


def test_plan_handler_decomposes_into_work_items():
    mid = _mission(plan={"steps": [
        {"workType": "echo", "payload": {"a": 1}},
        {"workType": "verify", "priority": 10}]})
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "plan", "payload": {},
        "idempotencyKey": f"{mid}-plan"})
    item = _lease("w-plan", "plan")
    result = HANDLERS["plan"](_ctx("w-plan", item))
    assert result["allowed"] and result["stepsEnqueued"] == 2
    types = {i["workType"] for i in _store.list_work_items(mission_id=mid)}
    assert {"plan", "echo", "verify"} <= types


def test_plan_handler_denies_financial_and_escalates():
    mid = _mission(risk="FINANCIAL",
                   plan={"steps": [{"workType": "echo"}]})
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "plan", "payload": {},
        "idempotencyKey": f"{mid}-plan"})
    item = _lease("w-plan2", "plan")
    result = HANDLERS["plan"](_ctx("w-plan2", item))
    assert result["allowed"] is False and result["stepsEnqueued"] == 0
    refs = _store.list_references(mid, kind="INCIDENT")
    assert refs, "policy denial must leave an incident record"
    types = {i["workType"] for i in _store.list_work_items(mission_id=mid)}
    assert "echo" not in types and "escalate" in types


def test_delegate_assigns_best_agent_and_enqueues():
    mid = _mission()
    client.post("/api/v1/capabilities", json={
        "agentId": "best-agent", "workTypes": ["echo"], "actor": "t"})
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "delegate",
        "payload": {"workType": "echo", "payload": {"hi": 1}},
        "idempotencyKey": f"{mid}-delegate"})
    item = _lease("w-del", "delegate")
    result = HANDLERS["delegate"](_ctx("w-del", item))
    assert result["delegatedTo"] == "best-agent"
    assert _store.get_mission(mid)["assignedAgent"] == "best-agent"
    child = _store.get_work_item(result["childWorkItem"])
    assert child["payload"]["delegatedTo"] == "best-agent"


def test_escalate_records_incident_reference():
    mid = _mission()
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "escalate",
        "payload": {"severity": "CRITICAL", "reason": "test escalation"},
        "idempotencyKey": f"{mid}-esc"})
    # Fetch this mission's item directly — leftover escalate items from
    # policy-denial tests share the queue, so leasing is ambiguous.
    item = [i for i in _store.list_work_items(mission_id=mid)
            if i["workType"] == "escalate"][0]
    result = HANDLERS["escalate"](_ctx("w-esc", item))
    assert result["severity"] == "CRITICAL"
    assert any("test escalation" in (r["description"] or "")
               for r in _store.list_references(mid, kind="INCIDENT"))


def test_verify_outcome_verdicts():
    mid = _mission()
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "echo", "payload": {},
        "idempotencyKey": f"{mid}-echo"})
    item = _lease("w-v", "echo")
    _kernel.complete(item["workItemId"], models.CompleteRequest(
        workerId="w-v", fencingToken=item["fencingToken"], result={}))
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "verify_outcome",
        "payload": {"requiredWorkTypes": ["echo", "plan"]},
        "idempotencyKey": f"{mid}-vo"})
    vo = _lease("w-v", "verify_outcome")
    result = HANDLERS["verify_outcome"](_ctx("w-v", vo))
    assert result["verdict"] == "PENDING" and "plan" in result["missing"]
    outcomes = _store.list_outcomes(mission_id=mid)
    assert outcomes[-1]["outcome"] == "PENDING"


def test_feedback_appends_outcome():
    mid = _mission()
    client.post("/api/v1/kernel/enqueue", json={
        "missionId": mid, "workType": "feedback",
        "payload": {"outcome": "PASS", "score": 0.9,
                    "metrics": {"latencyMs": 120}},
        "idempotencyKey": f"{mid}-fb"})
    item = _lease("w-fb", "feedback")
    result = HANDLERS["feedback"](_ctx("w-fb", item))
    assert result["recorded"]
    r = client.get(f"/api/v1/missions/{mid}/outcomes")
    assert any(o["outcome"] == "PASS" and o["score"] == 0.9
               for o in r.json()["outcomes"])


def test_outcome_api_records_and_lists():
    mid = _mission()
    r = client.post(f"/api/v1/missions/{mid}/outcomes", json={
        "outcome": "PARTIAL", "score": 0.5, "recordedBy": "reviewer"})
    assert r.status_code == 201
    assert r.json()["outcomes"][-1]["recordedBy"] == "reviewer"
    r = client.post(f"/api/v1/missions/{mid}/outcomes", json={
        "outcome": "MAYBE", "recordedBy": "x"})
    assert r.status_code == 400
