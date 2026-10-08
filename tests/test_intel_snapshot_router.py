"""Tests for the intelligence domain-snapshot router.

Covers the publish/read registry backing GET /api/v1/<domain>/snapshot used
by the omega*-intelligence upstream clients (fail-closed until published).
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api.intel_snapshot_router import intel_snapshot_router
from korenet_infrastructure.middleware.auth_middleware import bearer_auth_dependency


def _client() -> TestClient:
    app = FastAPI()
    app.dependency_overrides[bearer_auth_dependency] = lambda: {
        "user_id": "test-publisher"
    }
    app.include_router(intel_snapshot_router)
    return TestClient(app)


def test_publish_then_read_roundtrip() -> None:
    client = _client()
    payload = {
        "parties": [{"id": "p-1", "name": "Triple Seven Capital LLC"}],
        "watchlist": [{"id": "w-1", "name": "OFAC SDN", "source": "ofac"}],
    }
    put = client.put("/api/v1/sanc/snapshot", json=payload)
    assert put.status_code == 200
    body = put.json()
    assert body["domain"] == "sanc"
    assert body["published"] is True
    assert body["updatedBy"] == "test-publisher"

    get = client.get("/api/v1/sanc/snapshot")
    assert get.status_code == 200
    snap = get.json()
    assert snap["parties"] == payload["parties"]
    assert snap["watchlist"] == payload["watchlist"]
    assert snap["capturedAt"]
    assert snap["correlationId"]


def test_unpublished_domain_fails_closed_404() -> None:
    client = _client()
    resp = client.get("/api/v1/resilience/snapshot")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "SNAPSHOT_NOT_PUBLISHED"


def test_unknown_domain_has_no_route() -> None:
    client = _client()
    resp = client.get("/api/v1/not-a-domain/snapshot")
    assert resp.status_code == 404


def test_nested_and_collection_paths() -> None:
    client = _client()
    for path in (
        "/api/v1/platform/health/snapshot",
        "/api/v1/korenet/compliance/snapshot",
        "/api/v1/fleet/cognition/snapshot",
        "/api/v1/fleet/observability/snapshot",
        "/api/v1/dr-readiness/inventory",
        "/api/v1/lineage/inventory",
        "/api/v1/obs-coverage/inventory",
        "/api/v1/incident-pattern/history",
        "/api/v1/fleet/signals/recent",
    ):
        put = client.put(path, json={"seed": path})
        assert put.status_code == 200, path
        get = client.get(path)
        assert get.status_code == 200, path
        assert get.json()["seed"] == path


def test_put_rejects_non_object_and_empty_body() -> None:
    client = _client()
    resp = client.put(
        "/api/v1/kyc/snapshot",
        content="[]",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "SNAPSHOT_BODY_INVALID"
    resp = client.put("/api/v1/kyc/snapshot", json={})
    assert resp.status_code == 400


def test_index_lists_registered_and_published() -> None:
    client = _client()
    client.put("/api/v1/vendor/snapshot", json={"vendors": []})
    resp = client.get("/api/v1/intel/snapshots")
    assert resp.status_code == 200
    body = resp.json()
    assert "vendor" in body["registered"]
    assert "sanc" in body["registered"]
    published_domains = {p["domain"] for p in body["published"]}
    assert "vendor" in published_domains


def test_correlation_id_passthrough() -> None:
    client = _client()
    client.put("/api/v1/aml/snapshot", json={"alerts": []})
    resp = client.get("/api/v1/aml/snapshot", headers={"X-Correlation-Id": "corr-123"})
    assert resp.json()["correlationId"] == "corr-123"


def test_put_requires_auth_when_dependency_not_overridden() -> None:
    app = FastAPI()
    app.include_router(intel_snapshot_router)
    client = TestClient(app)
    resp = client.put("/api/v1/sanc/snapshot", json={"x": 1})
    assert resp.status_code == 503
