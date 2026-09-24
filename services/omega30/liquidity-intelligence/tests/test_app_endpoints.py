"""HTTP endpoint tests using Starlette TestClient (covers lifespan + routes)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from liq.app import app


def _body(snapshot) -> dict:
    return {
        "positions": [
            p.model_dump(mode="json", by_alias=True) for p in snapshot.positions
        ]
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
        resp = client.post("/api/v1/liquidity/analyze", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["positionCount"] == 5
        assert body["breachCount"] == 3
        assert body["worstSeverity"] == "CRITICAL"
        assert body["lickSignature"] is not None


def test_positions_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/liquidity/positions", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["breachCount"] == 3
        assert body["atRiskCount"] == 1


def test_breaches_endpoint(snapshot):
    with TestClient(app) as client:
        resp = client.post("/api/v1/liquidity/breaches", json=_body(snapshot))
        assert resp.status_code == 200
        body = resp.json()
        assert body["breachCount"] == 3
        assert body["atRiskCount"] == 1
        # 4 flagged (3 breach + 1 at-risk); breaches sorted first.
        assert len(body["positions"]) == 4
        assert body["positions"][0]["status"] == "BREACH"
        assert len(body["proposals"]) >= 3
