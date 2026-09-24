"""API-level tests via FastAPI TestClient (exercises lifespan + routes)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient


def _client():
    import app as sie_app

    return TestClient(sie_app.app)


def test_health_and_ready():
    with _client() as client:
        assert client.get("/healthz").status_code == 200
        ready = client.get("/readyz")
        assert ready.status_code == 200
        assert ready.json()["persistenceBackend"] == "in-memory"


def test_analyze_snapshot_endpoint(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        resp = client.post("/api/v1/sie/analyze?persist=false", json=payload)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["window"] == snapshot.window
        assert body["outcome"]["scored"] == 4
        assert body["lickSignature"]["signature"]
        assert body["recommendedRunbooks"]


def test_scores_filtering(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        # Prime via analyze (no upstream configured in tests), then verify the
        # snapshot-driven analyze path returns filtered attention items.
        resp = client.post("/api/v1/sie/analyze?persist=false", json=payload)
        body = resp.json()
        attention = [s for s in body["outcome"]["scores"] if s["requiresAttention"]]
        assert attention  # S2 must require attention


def test_report_without_upstream_is_honest_empty():
    # No KORENET_API_BASE_URL configured in the test env -> each upstream
    # surface is unavailable and left as None (partial-snapshot honesty).
    # The engine must NOT fabricate data: it returns an empty, signed report
    # with zero scored settlements rather than inventing settlements.
    with _client() as client:
        resp = client.get(
            "/api/v1/sie/report?window=2026-07-17T09:00Z/PT1H&persist=false"
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["outcome"]["scored"] == 0
        assert body["lickSignature"]["signature"]
