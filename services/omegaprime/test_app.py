"""OmegaPrime endpoint + registry tests (in-memory backend mode).

    cd services/omegaprime
    pytest -q
"""

from __future__ import annotations

import uuid

import app as app_module
import pytest
import store as storemod
from fastapi.testclient import TestClient

client = TestClient(app_module.app)


def _mid() -> str:
    return f"T-{uuid.uuid4().hex[:8].upper()}"


def _register(mid: str, **over) -> dict:
    body = {
        "missionId": mid,
        "programId": "TEST",
        "missionType": "engineering",
        "missionName": "test mission",
        "requestedBy": "tester",
        "accountableOwner": "owner",
    }
    body.update(over)
    r = client.post("/api/v1/missions", json=body)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture(autouse=True)
def _program():
    client.post(
        "/api/v1/programs",
        json={
            "programId": "TEST",
            "programName": "test program",
            "accountableOwner": "owner",
            "actor": "tester",
        },
    )


def test_health_reports_backend():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "omegaprime"
    assert body["backend"] in ("MemoryStore", "MssqlStore")
    if body["backend"] == "MemoryStore":
        assert body["durable"] is False


def test_mission_registers_as_proposed():
    mid = _mid()
    m = _register(mid)
    assert m["executionStatus"] == "PROPOSED"
    h = client.get(f"/api/v1/missions/{mid}/history").json()["history"]
    assert h[0]["toStatus"] == "PROPOSED"


def test_duplicate_registration_rejected():
    mid = _mid()
    _register(mid)
    r = client.post(
        "/api/v1/missions",
        json={
            "missionId": mid,
            "programId": "TEST",
            "missionType": "engineering",
            "missionName": "dup",
            "requestedBy": "t",
            "accountableOwner": "o",
        },
    )
    assert r.status_code == 409


def test_illegal_transition_rejected():
    mid = _mid()
    _register(mid)
    r = client.post(
        f"/api/v1/missions/{mid}/transition",
        json={"toStatus": "COMPLETED", "actor": "tester"},
    )
    assert r.status_code == 409


def test_approval_gate_enforced():
    mid = _mid()
    _register(mid)
    client.post(
        f"/api/v1/missions/{mid}/transition",
        json={"toStatus": "VALIDATED", "actor": "tester"},
    )
    # VALIDATED -> APPROVED requires approvedBy + approvalReference.
    r = client.post(
        f"/api/v1/missions/{mid}/transition",
        json={"toStatus": "APPROVED", "actor": "tester"},
    )
    assert r.status_code == 409
    r = client.post(
        f"/api/v1/missions/{mid}/transition",
        json={
            "toStatus": "APPROVED",
            "actor": "tester",
            "approvedBy": "GENERAL-BENJII",
            "approvalReference": "RUNBOOK-123",
        },
    )
    assert r.status_code == 200
    detail = client.get(f"/api/v1/missions/{mid}?detail=true").json()
    assert detail["approvals"][0]["approvalReference"] == "RUNBOOK-123"


def test_full_happy_path_to_completed():
    mid = _mid()
    _register(mid, assignedAgent="hardkore-1")
    steps = [
        ("VALIDATED", {}),
        ("APPROVED", {"approvedBy": "GB", "approvalReference": "PNR-1"}),
        ("QUEUED", {}),
        ("ASSIGNED", {}),
        ("EXECUTING", {}),
        ("TESTING", {}),
        ("VERIFIED", {}),
        ("COMPLETED", {}),
    ]
    for to, extra in steps:
        r = client.post(
            f"/api/v1/missions/{mid}/transition",
            json={"toStatus": to, "actor": "tester", **extra},
        )
        assert r.status_code == 200, f"{to}: {r.text}"
    m = client.get(f"/api/v1/missions/{mid}").json()
    assert m["executionStatus"] == "COMPLETED"
    assert m["completedAt"] is not None
    assert m["verifiedAt"] is not None
    # Terminal: no further transitions.
    r = client.post(
        f"/api/v1/missions/{mid}/transition",
        json={"toStatus": "CANCELLED", "actor": "tester"},
    )
    assert r.status_code == 409


def test_dependencies_block_assign_and_cycles_rejected():
    a, b = _mid(), _mid()
    _register(a, assignedAgent="w")
    _register(b)
    r = client.post(
        f"/api/v1/missions/{a}/dependencies", json={"dependsOnMissionId": b}
    )
    assert r.status_code == 201
    # Cycle: b -> a would close the loop.
    r = client.post(
        f"/api/v1/missions/{b}/dependencies", json={"dependsOnMissionId": a}
    )
    assert r.status_code == 409
    # Drive a to QUEUED; ASSIGNED must fail while b is incomplete.
    client.post(
        f"/api/v1/missions/{a}/transition", json={"toStatus": "VALIDATED", "actor": "t"}
    )
    client.post(
        f"/api/v1/missions/{a}/transition",
        json={
            "toStatus": "APPROVED",
            "actor": "t",
            "approvedBy": "GB",
            "approvalReference": "X",
        },
    )
    client.post(
        f"/api/v1/missions/{a}/transition", json={"toStatus": "QUEUED", "actor": "t"}
    )
    r = client.post(
        f"/api/v1/missions/{a}/transition", json={"toStatus": "ASSIGNED", "actor": "t"}
    )
    assert r.status_code == 409
    assert b in r.json()["detail"]


def test_reference_and_audit_trail():
    mid = _mid()
    _register(mid)
    r = client.post(
        f"/api/v1/missions/{mid}/references",
        json={"referenceKind": "EVIDENCE", "referenceUri": "evidence://run/1"},
    )
    assert r.status_code == 201
    audit = client.get(f"/api/v1/audit?missionId={mid}").json()["audit"]
    assert any("reference" in a["eventType"] for a in audit)


def test_status_views():
    mid = _mid()
    _register(mid)
    r = client.get("/api/v1/status/global")
    assert r.status_code == 200
    assert "programs" in r.json()
    r = client.get("/api/v1/status/active")
    assert r.status_code == 200
