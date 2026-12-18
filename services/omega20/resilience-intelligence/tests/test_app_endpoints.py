"""HTTP endpoint tests using Starlette TestClient (covers lifespan + routes)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient
from res2.app import app


def _snapshot_body(snapshot) -> dict:
    return {
        "snapshot": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "nodes": [n.model_dump(mode="json") for n in snapshot.nodes],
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
        resp = client.post("/api/v1/resilience/analyze", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["node_count"] == 7
        assert body["spof_count"] == 1
        assert body["worst_severity"] == "CRITICAL"
        assert body["lick_signature"] is not None


def test_score_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/resilience/score", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["spofCount"] == 1
        assert body["highBlastRadiusCount"] == 1


def test_blast_radius_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/resilience/blast-radius", json=_snapshot_body(snapshot)
        )
        assert resp.status_code == 200
        body = resp.json()
        # Highest blast radius first (database = 3).
        assert body["ranking"][0]["blast_radius"] == 3


def test_spof_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/resilience/spof", json=_snapshot_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["spofCount"] == 1
        assert body["spofs"][0]["name"] == "gateway"
        assert body["proposals"][0]["runbook_id"] == "RB-RES-ADD-REDUNDANCY-001"
