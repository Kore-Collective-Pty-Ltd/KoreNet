"""HTTP surface tests for KoreRecon (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _usd(x: str) -> dict:
    return {"amount": x, "currency": "USD"}


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "korerecon"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-RECON-ADJUST-001" in body["runbooks"]


# --------------------------------------------------------------------- profiles


def test_profile_create_and_retire():
    r = client.post(
        "/api/v1/profiles",
        json={"name": "daily", "currency": "USD", "tolerance": _usd("0.05")},
    )
    assert r.status_code == 200
    pid = r.json()["profileId"]
    assert r.json()["tolerance"] == _usd("0.05")
    assert (
        client.post(f"/api/v1/profiles/{pid}/retire", json={"reason": "x"}).json()[
            "state"
        ]
        == "retired"
    )


def test_profile_tolerance_currency_mismatch_rejected():
    r = client.post(
        "/api/v1/profiles",
        json={
            "name": "x",
            "currency": "USD",
            "tolerance": {"amount": "0.05", "currency": "EUR"},
        },
    )
    assert r.status_code == 400


# --------------------------------------------------------------------- reconciliations


def test_reconciliation_run_reconciled():
    r = client.post(
        "/api/v1/reconciliations",
        json={"name": "july", "currency": "USD", "tolerance": _usd("0.00")},
    )
    rid = r.json()["reconciliationId"]
    client.post(
        f"/api/v1/reconciliations/{rid}/internal",
        json={"record_id": "i1", "key": "T1", "amount": _usd("100.00")},
    )
    client.post(
        f"/api/v1/reconciliations/{rid}/external",
        json={"record_id": "e1", "key": "T1", "amount": _usd("100.00")},
    )
    r = client.post(f"/api/v1/reconciliations/{rid}/run")
    body = r.json()
    assert body["state"] == "completed"
    assert body["summary"]["reconciled"] is True
    assert body["summary"]["matchedCount"] == 1


def test_reconciliation_with_breaks():
    r = client.post(
        "/api/v1/reconciliations",
        json={"name": "july", "currency": "USD", "tolerance": _usd("0.00")},
    )
    rid = r.json()["reconciliationId"]
    client.post(
        f"/api/v1/reconciliations/{rid}/internal",
        json={"record_id": "i1", "key": "T1", "amount": _usd("100.00")},
    )
    client.post(
        f"/api/v1/reconciliations/{rid}/external",
        json={"record_id": "e1", "key": "T1", "amount": _usd("105.00")},
    )
    r = client.post(f"/api/v1/reconciliations/{rid}/run")
    body = r.json()
    assert body["summary"]["breakCount"] == 1
    assert body["breaks"][0]["reason"] == "AMOUNT_MISMATCH"


def test_reconciliation_empty_run_conflicts():
    r = client.post(
        "/api/v1/reconciliations",
        json={"name": "x", "currency": "USD", "tolerance": _usd("0.00")},
    )
    rid = r.json()["reconciliationId"]
    assert client.post(f"/api/v1/reconciliations/{rid}/run").status_code == 409


def test_blank_record_key_does_not_append_an_audit_event():
    response = client.post(
        "/api/v1/reconciliations",
        json={"name": "fixture", "currency": "USD", "tolerance": _usd("0.00")},
    )
    rid = response.json()["reconciliationId"]
    before = client.get(f"/api/v1/reconciliations/{rid}/audit").json()["events"]
    for side in ("internal", "external"):
        response = client.post(
            f"/api/v1/reconciliations/{rid}/{side}",
            json={"record_id": "source-id", "key": "  ", "amount": _usd("1.00")},
        )
        assert response.status_code == 409
    assert client.get(f"/api/v1/reconciliations/{rid}/audit").json()["events"] == before


def test_reconciliation_add_after_run_conflicts():
    r = client.post(
        "/api/v1/reconciliations",
        json={"name": "x", "currency": "USD", "tolerance": _usd("0.00")},
    )
    rid = r.json()["reconciliationId"]
    client.post(
        f"/api/v1/reconciliations/{rid}/internal",
        json={"record_id": "i1", "key": "T1", "amount": _usd("100.00")},
    )
    client.post(f"/api/v1/reconciliations/{rid}/run")
    r = client.post(
        f"/api/v1/reconciliations/{rid}/internal",
        json={"record_id": "i2", "key": "T2", "amount": _usd("1.00")},
    )
    assert r.status_code == 409


# --------------------------------------------------------------------- breaks


def test_break_lifecycle_gated():
    r = client.post(
        "/api/v1/breaks",
        json={
            "reconciliation_id": "rec-1",
            "reason": "AMOUNT_MISMATCH",
            "side": "both",
            "amount": _usd("5.00"),
        },
    )
    assert r.status_code == 200
    bid = r.json()["breakId"]
    assert (
        client.post(
            f"/api/v1/breaks/{bid}/investigate", json={"investigator": "ops"}
        ).json()["state"]
        == "investigating"
    )
    r = client.post(f"/api/v1/breaks/{bid}/propose-adjustment")
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-RECON-ADJUST-001"
    )
    r = client.post(
        f"/api/v1/breaks/{bid}/resolve", json={"resolution_reference": "ADJ-1"}
    )
    assert r.json()["state"] == "resolved"


def test_break_adjustment_before_investigate_conflicts():
    r = client.post(
        "/api/v1/breaks",
        json={"reconciliation_id": "rec-1", "reason": "X", "amount": _usd("5.00")},
    )
    bid = r.json()["breakId"]
    assert client.post(f"/api/v1/breaks/{bid}/propose-adjustment").status_code == 409


def test_break_write_off():
    r = client.post(
        "/api/v1/breaks",
        json={"reconciliation_id": "rec-1", "reason": "X", "amount": _usd("5.00")},
    )
    bid = r.json()["breakId"]
    assert (
        client.post(
            f"/api/v1/breaks/{bid}/write-off", json={"reason": "immaterial"}
        ).json()["state"]
        == "written_off"
    )


def test_recon_audit_and_correlation_header():
    r = client.post(
        "/api/v1/reconciliations",
        json={"name": "july", "currency": "USD", "tolerance": _usd("0.00")},
        headers={"X-Correlation-Id": "cid-rec"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-rec"
    rid = r.json()["reconciliationId"]
    events = client.get(f"/api/v1/reconciliations/{rid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.recon.reconciliation_created.v1"
    assert events[0]["correlationId"] == "cid-rec"


def test_break_not_found():
    assert client.get("/api/v1/breaks/nope").status_code == 404
