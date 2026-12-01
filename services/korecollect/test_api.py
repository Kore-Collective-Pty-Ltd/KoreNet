"""HTTP surface tests for KoreCollect (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _usd(x: str) -> dict:
    return {"amount": x, "currency": "USD"}


def _new_case(dpd: int = 45, amount: str = "1000.00") -> str:
    r = client.post(
        "/api/v1/cases",
        json={
            "debtor": "ACME",
            "currency": "USD",
            "amount": _usd(amount),
            "days_past_due": dpd,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["caseId"]


def _decision(scope: str) -> dict:
    """Record a durable outcome decision; returns {"decision_id": ...}."""
    r = client.post(
        "/api/v1/outcome-decisions",
        json={
            "decision": "accept_for_purpose",
            "scope": scope,
            "rule_id": "test.rule",
            "next_authorised_action": "test",
            "evidence_ref": "test-evidence",
        },
    )
    assert r.status_code == 200, r.text
    return {"decision_id": r.json()["decision_id"]}


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "korecollect"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-COLLECT-WRITEOFF-001" in body["runbooks"]
    assert "RB-COLLECT-DISPATCH-001" in body["runbooks"]


# --------------------------------------------------------------------- cases


def test_case_open_and_aging():
    cid = _new_case(dpd=45)
    r = client.get(f"/api/v1/cases/{cid}/aging")
    assert r.json()["bucket"] == "31_60"
    assert r.json()["stage"] == "SECOND_NOTICE"


def test_case_escalate_and_payment():
    cid = _new_case(dpd=0, amount="100.00")
    assert client.post(f"/api/v1/cases/{cid}/escalate").json()["stage"] == "REMINDER"
    # payment recording requires a server-recorded outcome decision
    r = client.post(
        f"/api/v1/cases/{cid}/payment", json={"amount": _usd("100.00")}
    )
    assert r.status_code == 422
    r = client.post(
        f"/api/v1/cases/{cid}/payment",
        json={
            "amount": _usd("100.00"),
            "decision": _decision(f"korecollect:case:{cid}"),
        },
    )
    assert r.json()["state"] == "resolved"


def test_case_payment_over_outstanding_conflicts():
    cid = _new_case(dpd=10, amount="100.00")
    assert (
        client.post(
            f"/api/v1/cases/{cid}/payment",
            json={
                "amount": _usd("200.00"),
                "decision": _decision(f"korecollect:case:{cid}"),
            },
        ).status_code
        == 409
    )


def test_case_writeoff_gated():
    cid = _new_case(dpd=100)
    r = client.post(
        f"/api/v1/cases/{cid}/propose-writeoff", json={"reason": "insolvent"}
    )
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-COLLECT-WRITEOFF-001"
    )
    decision_id = r.json()["decisionId"]
    # write-off execution requires the recorded decision — a caller-minted
    # id is refused; the decision recorded by propose-writeoff authorises it.
    r = client.post(
        f"/api/v1/cases/{cid}/writeoff",
        json={
            "reference": "WO-1",
            "decision": {"decision_id": "caller-minted"},
        },
    )
    assert r.status_code == 409
    r = client.post(
        f"/api/v1/cases/{cid}/writeoff",
        json={
            "reference": "WO-1",
            "decision": {"decision_id": decision_id},
        },
    )
    assert r.json()["state"] == "written_off"


def test_case_writeoff_before_proposal_conflicts():
    cid = _new_case(dpd=100)
    # a valid recorded decision still cannot write off a non-proposed case
    assert (
        client.post(
            f"/api/v1/cases/{cid}/writeoff",
            json={
                "reference": "WO-1",
                "decision": _decision(f"korecollect:case:{cid}"),
            },
        ).status_code
        == 409
    )


def test_case_not_found():
    assert client.get("/api/v1/cases/nope").status_code == 404


# --------------------------------------------------------------------- plans


def test_plan_lifecycle():
    r = client.post(
        "/api/v1/plans",
        json={"case_id": "case-1", "principal": _usd("100.00"), "installment_count": 4},
    )
    pid = r.json()["planId"]
    assert r.json()["schedule"] == [_usd("25.00")] * 4
    client.post(f"/api/v1/plans/{pid}/activate")
    for _ in range(4):
        r = client.post(
            f"/api/v1/plans/{pid}/installment", json={"amount": _usd("25.00")}
        )
    assert r.json()["state"] == "completed"


def test_plan_installment_mismatch_conflicts():
    r = client.post(
        "/api/v1/plans",
        json={"case_id": "case-1", "principal": _usd("100.00"), "installment_count": 4},
    )
    pid = r.json()["planId"]
    client.post(f"/api/v1/plans/{pid}/activate")
    assert (
        client.post(
            f"/api/v1/plans/{pid}/installment", json={"amount": _usd("30.00")}
        ).status_code
        == 409
    )


def test_plan_uneven_split():
    r = client.post(
        "/api/v1/plans",
        json={"case_id": "case-1", "principal": _usd("100.00"), "installment_count": 3},
    )
    assert r.json()["schedule"] == [_usd("33.33"), _usd("33.33"), _usd("33.34")]


# --------------------------------------------------------------------- notices


def test_notice_lifecycle_gated():
    r = client.post(
        "/api/v1/notices",
        json={
            "case_id": "case-1",
            "stage": "FIRST_NOTICE",
            "amount_due": _usd("1000.00"),
            "channel": "EMAIL",
        },
    )
    assert r.status_code == 200
    nid = r.json()["noticeId"]
    assert (
        client.post(f"/api/v1/notices/{nid}/approve", json={"approver": "ops"}).json()[
            "state"
        ]
        == "approved"
    )
    r = client.post(f"/api/v1/notices/{nid}/propose-dispatch")
    assert r.json()["gatedExecution"]["runbookId"] == "RB-COLLECT-DISPATCH-001"
    assert (
        client.post(f"/api/v1/notices/{nid}/sent", json={"reference": "MSG-1"}).json()[
            "state"
        ]
        == "sent"
    )


def test_notice_bad_channel_rejected():
    r = client.post(
        "/api/v1/notices",
        json={
            "case_id": "case-1",
            "stage": "FIRST_NOTICE",
            "amount_due": _usd("1.00"),
            "channel": "PIGEON",
        },
    )
    assert r.status_code == 400


def test_case_audit_and_correlation_header():
    r = client.post(
        "/api/v1/cases",
        json={
            "debtor": "ACME",
            "currency": "USD",
            "amount": _usd("100.00"),
            "days_past_due": 10,
        },
        headers={"X-Correlation-Id": "cid-col"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-col"
    cid = r.json()["caseId"]
    events = client.get(f"/api/v1/cases/{cid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.collect.case_opened.v1"
    assert events[0]["correlationId"] == "cid-col"
