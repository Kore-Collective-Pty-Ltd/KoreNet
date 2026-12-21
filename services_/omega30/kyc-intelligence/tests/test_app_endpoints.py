"""HTTP endpoint tests using Starlette TestClient (covers lifespan + routes)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from kyc.app import app


def _body(snapshot) -> dict:
    return {"cases": [c.model_dump(mode="json", by_alias=True) for c in snapshot.cases]}


def test_health_and_readyz():
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"
        r = client.get("/readyz")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ready"
        assert body["lick_signing"] is True


def test_analyze_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/kyc/analyze", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["caseCount"] == 7
        assert body["eddRequiredCount"] == 1
        assert body["worstSeverity"] == "CRITICAL"
        assert body["lickSignature"] is not None


def test_cases_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/kyc/cases", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["reviewOverdueCount"] == 1
        assert body["docExpiredCount"] == 1


def test_reviews_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/kyc/reviews", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["reviewDueCount"] == 1
        assert body["reviewOverdueCount"] == 1
        assert len(body["cases"]) == 2
        assert all(
            p["runbookId"] == "RB-KYC-SCHEDULE-REVIEW-001" for p in body["proposals"]
        )


def test_edd_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/kyc/edd", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["eddRequiredCount"] == 1
        assert body["cases"][0]["customer"] == "cust-edd"
        assert body["proposals"][0]["runbookId"] == "RB-KYC-INITIATE-EDD-001"
