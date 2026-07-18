"""HTTP endpoint tests using Starlette TestClient (covers lifespan + routes)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sec.app import app


def _snapshot_body(snapshot) -> dict:
    return {
        "snapshot": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "items": [i.model_dump(mode="json") for i in snapshot.items],
        }
    }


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
        resp = client.post("/api/v1/secrets/analyze", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["item_count"] == len(snapshot.items)
        assert body["exposed_count"] == 1
        assert body["worst_severity"] == "CRITICAL"
        assert body["lick_signature"] is not None


def test_score_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/secrets/score", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["exposedCount"] == 1
        assert body["expiredCount"] == 1


def test_expiry_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/secrets/expiry", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["expiredCount"] == 1
        assert body["expiringCount"] == 1
        assert len(body["atRisk"]) == 2


def test_exposure_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/secrets/exposure", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["exposedCount"] == 1
        assert len(body["exposed"]) == 1
        assert body["proposals"][0]["runbook_id"] == "RB-SEC-REVOKE-EXPOSED-001"
