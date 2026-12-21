"""HTTP endpoint tests using Starlette TestClient (covers lifespan + routes)."""

from __future__ import annotations

from datetime import datetime, timezone

from cfg.app import app
from fastapi.testclient import TestClient


def _snapshot_body(snapshot) -> dict:
    return {
        "snapshot": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "resources": [r.model_dump(mode="json") for r in snapshot.resources],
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
        resp = client.post("/api/v1/configdrift/analyze", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["resource_count"] == 5
        assert body["drifted_count"] == 2
        assert body["worst_severity"] == "CRITICAL"
        assert body["lick_signature"] is not None


def test_score_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/configdrift/score", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["driftedCount"] == 2
        assert body["unmanagedCount"] == 1


def test_drift_endpoint_ranks_sensitive_first(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/configdrift/drift", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["driftedCount"] == 2
        # api (sensitive) ranks before portal.
        assert body["drifted"][0]["name"] == "api"


def test_unmanaged_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/configdrift/unmanaged", json=_snapshot_body(snapshot)
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["unmanagedCount"] == 1
        assert body["unmanaged"][0]["name"] == "legacy-cm"
        assert body["proposals"][0]["runbook_id"] == "RB-CFG-IMPORT-TO-IAC-001"
