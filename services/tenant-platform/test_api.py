"""tenant-platform — HTTP integration tests (FastAPI TestClient).

Run:
    cd services/tenant-platform
    PYTHONPATH="$PWD" pytest test_api.py -v
"""

from __future__ import annotations

import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def _slug() -> str:
    return "t-" + uuid.uuid4().hex[:10]


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["executionMode"] == "propose-only"


def _register(slug: str) -> str:
    r = client.post("/api/v1/tenants",
                    json={"slug": slug, "display_name": "Test Co",
                          "owner_kore_id": "kore:owner", "plan": "growth",
                          "isolation": "silo", "residency": "za-north"})
    assert r.status_code == 200, r.text
    return r.json()["tenant"]["aggregateId"]


def test_full_lifecycle_over_http():
    slug = _slug()
    tid = _register(slug)
    # duplicate slug rejected
    dup = client.post("/api/v1/tenants",
                      json={"slug": slug, "display_name": "Dup", "owner_kore_id": "kore:o"})
    assert dup.status_code == 409
    # lookup by slug
    assert client.get(f"/api/v1/tenants/by-slug/{slug}").json()["aggregateId"] == tid
    # activate -> change plan -> feature -> quota
    assert client.post(f"/api/v1/tenants/{tid}/activate").status_code == 200
    assert client.post(f"/api/v1/tenants/{tid}/plan",
                       json={"plan": "sovereign"}).json()["tenant"]["plan"] == "sovereign"
    assert client.post(f"/api/v1/tenants/{tid}/feature",
                       json={"feature": "swift-bridge", "enabled": True}).status_code == 200
    q = client.post(f"/api/v1/tenants/{tid}/quota", json={"quotas": {"apiRps": 99}})
    assert q.json()["tenant"]["quotas"]["apiRps"] == 99


def test_propose_provisioning_is_gated():
    tid = _register(_slug())
    client.post(f"/api/v1/tenants/{tid}/activate")
    r = client.post(f"/api/v1/tenants/{tid}/propose-provisioning")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["executionMode"] == "propose-only"
    assert body["gatedExecution"]["confirmationPhrase"] == \
        "CONFIRM RUNBOOK EXECUTION: RB-TENANT-PROVISION-001"
    assert body["proposedPlan"]["namespace"].startswith("tenant-")


def test_suspend_blocks_config_then_reactivate():
    tid = _register(_slug())
    client.post(f"/api/v1/tenants/{tid}/activate")
    client.post(f"/api/v1/tenants/{tid}/suspend", json={"reason": "billing"})
    # config change blocked while suspended
    assert client.post(f"/api/v1/tenants/{tid}/plan",
                       json={"plan": "enterprise"}).status_code == 409
    assert client.post(f"/api/v1/tenants/{tid}/reactivate").status_code == 200


def test_audit_trail_and_not_found():
    tid = _register(_slug())
    trail = client.get(f"/api/v1/tenants/{tid}/audit").json()
    assert trail["events"][0]["eventType"] == "korenet.tenant.tenant_registered.v1"
    assert client.get("/api/v1/tenants/does-not-exist").status_code == 404
