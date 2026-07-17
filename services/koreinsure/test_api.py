"""KoreInsure — HTTP API tests (FastAPI TestClient, no stubs)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def _usd(a):
    return {"amount": a, "currency": "USD"}


def test_health_and_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["executionMode"] == "propose-only"
    assert "RB-INSURE-PAYOUT-001" in r["runbooks"]


def test_policy_quote_bind_activate():
    q = client.post(
        "/api/v1/policies",
        json={
            "insured": "Acme Corp",
            "product": "property",
            "sum_insured": _usd("1000000.00"),
            "base_rate": "0.015",
            "effective_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        },
    )
    assert q.status_code == 200
    pol = q.json()
    assert pol["premium"] == _usd("15000.00")
    pid = pol["policyId"]
    assert client.post(f"/api/v1/policies/{pid}/bind").json()["state"] == "bound"
    assert client.post(f"/api/v1/policies/{pid}/activate").json()["state"] == "active"


def test_policy_cancel_proposes_refund():
    pid = client.post(
        "/api/v1/policies",
        json={
            "insured": "X",
            "product": "liability",
            "sum_insured": _usd("1000000.00"),
            "base_rate": "0.02",
            "effective_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        },
    ).json()["policyId"]
    client.post(f"/api/v1/policies/{pid}/bind")
    client.post(f"/api/v1/policies/{pid}/activate")
    cancelled = client.post(
        f"/api/v1/policies/{pid}/cancel",
        json={"reason": "insured request", "as_of": "2026-07-02"},
    ).json()
    assert cancelled["state"] == "cancelled"
    assert (
        cancelled["gatedExecution"]["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-INSURE-REFUND-001"
    )
    assert cancelled["cancellationRefund"]["currency"] == "USD"


def test_policy_bad_product_400():
    assert (
        client.post(
            "/api/v1/policies",
            json={
                "insured": "X",
                "product": "spacecover",
                "sum_insured": _usd("1000.00"),
                "base_rate": "0.01",
                "effective_date": "2026-01-01",
                "expiry_date": "2027-01-01",
            },
        ).status_code
        == 400
    )


def test_claim_lifecycle():
    cid = client.post(
        "/api/v1/claims",
        json={
            "policy_id": "pol-1",
            "loss_amount": _usd("50000.00"),
            "description": "fire",
        },
    ).json()["claimId"]
    client.post(f"/api/v1/claims/{cid}/reserve", json={"reserve": _usd("50000.00")})
    assert client.post(f"/api/v1/claims/{cid}/review").json()["state"] == "under_review"
    paid = client.post(
        f"/api/v1/claims/{cid}/propose-payout",
        json={"approved_amount": _usd("45000.00")},
    ).json()
    assert paid["state"] == "payout_proposed"
    assert paid["gatedExecution"]["runbookId"] == "RB-INSURE-PAYOUT-001"
    assert (
        client.post(f"/api/v1/claims/{cid}/close", json={"reason": "paid"}).json()[
            "state"
        ]
        == "closed"
    )
    assert len(client.get(f"/api/v1/claims/{cid}/audit").json()["events"]) == 5


def test_payout_exceeds_loss_409():
    cid = client.post(
        "/api/v1/claims", json={"policy_id": "p", "loss_amount": _usd("100.00")}
    ).json()["claimId"]
    client.post(f"/api/v1/claims/{cid}/review")
    assert (
        client.post(
            f"/api/v1/claims/{cid}/propose-payout",
            json={"approved_amount": _usd("100.01")},
        ).status_code
        == 409
    )


def test_rating_table_and_rate_lookup():
    tid = client.post(
        "/api/v1/rating-tables", json={"name": "Property 2026", "product": "property"}
    ).json()["tableId"]
    client.post(
        f"/api/v1/rating-tables/{tid}/rates",
        json={"peril": "fire", "base_rate": "0.012"},
    )
    assert (
        client.post(f"/api/v1/rating-tables/{tid}/publish").json()["state"]
        == "published"
    )
    r = client.get(f"/api/v1/rating-tables/{tid}/rate/fire").json()
    assert r["baseRate"] == "0.012"
    assert client.get(f"/api/v1/rating-tables/{tid}/rate/quake").status_code == 404


def test_rating_publish_without_rates_409():
    tid = client.post(
        "/api/v1/rating-tables", json={"name": "Empty", "product": "marine"}
    ).json()["tableId"]
    assert client.post(f"/api/v1/rating-tables/{tid}/publish").status_code == 409


def test_not_found():
    assert client.get("/api/v1/policies/nope").status_code == 404
    assert client.get("/api/v1/claims/nope").status_code == 404
    assert client.get("/api/v1/rating-tables/nope").status_code == 404
