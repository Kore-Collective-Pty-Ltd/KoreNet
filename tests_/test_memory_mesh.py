"""Tests for the dedicated memory-mesh replication plane service."""

from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

import pytest

SERVICE_APP = (
    Path(__file__).resolve().parents[1] / "services" / "memory-mesh" / "app.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location("memory_mesh_app", SERVICE_APP)
    module = importlib.util.module_from_spec(spec)
    sys.modules["memory_mesh_app"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def mesh(tmp_path, monkeypatch):
    module = _load_module()
    monkeypatch.setattr(module, "_AUTH_ENFORCE", True)
    monkeypatch.setattr(module, "_JWT_SECRET", "test-mesh-jwt-secret")
    app = module.create_app(str(tmp_path / "mesh-log.jsonl"))
    from fastapi.testclient import TestClient

    return module, TestClient(app)


def _token(
    secret: str = "test-mesh-jwt-secret",
    iss: str = "korenet.cloud",
    aud: str = "api.korenet.cloud",
) -> str:
    import jwt as pyjwt

    now = int(time.time())
    return pyjwt.encode(
        {"iss": iss, "aud": aud, "sub": "test", "iat": now, "exp": now + 300},
        secret,
        algorithm="HS256",
    )


def _auth(secret: str = "test-mesh-jwt-secret") -> dict:
    return {"Authorization": f"Bearer {_token(secret)}"}


def _payload(**overrides):
    base = {
        "memoryId": "m-001",
        "koreId": "KID-TEST-MESH-01",
        "kind": "semantic",
        "text": "corridor liquidity observation",
        "metadata": {"source": "test"},
        "correlationId": "corr-1",
    }
    base.update(overrides)
    return base


def test_health_is_open_and_honest(mesh):
    _, client = mesh
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "memory-mesh"
    assert body["durable"] is True
    assert body["authEnforced"] is True


def test_store_requires_jwt_fail_closed(mesh):
    _, client = mesh
    assert client.post("/api/v1/mesh/store", json=_payload()).status_code == 401
    bad = {"Authorization": "Bearer not-a-token"}
    assert (
        client.post("/api/v1/mesh/store", json=_payload(), headers=bad).status_code
        == 401
    )
    wrong_key = {"Authorization": f"Bearer {_token('other-secret')}"}
    assert (
        client.post(
            "/api/v1/mesh/store", json=_payload(), headers=wrong_key
        ).status_code
        == 401
    )


def test_store_accepts_valid_record_and_reads_back(mesh):
    _, client = mesh
    resp = client.post("/api/v1/mesh/store", json=_payload(), headers=_auth())
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True and body["written"] is True

    fetched = client.get("/api/v1/mesh/record/m-001", headers=_auth())
    assert fetched.status_code == 200
    record = fetched.json()["record"]
    assert record["text"] == "corridor liquidity observation"
    assert record["koreId"] == "KID-TEST-MESH-01"
    assert len(record["textSha256"]) == 64


def test_compulsory_koreid_fail_closed(mesh):
    _, client = mesh
    resp = client.post(
        "/api/v1/mesh/store", json=_payload(koreId="not-a-koreid"), headers=_auth()
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "KOREID_INVALID"
    # nothing stored
    assert client.get("/api/v1/mesh/record/m-001", headers=_auth()).status_code == 404


def test_invalid_kind_rejected(mesh):
    _, client = mesh
    resp = client.post(
        "/api/v1/mesh/store", json=_payload(kind="financial-ledger"), headers=_auth()
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "KIND_INVALID"


def test_duplicate_write_is_idempotent(mesh):
    _, client = mesh
    assert (
        client.post("/api/v1/mesh/store", json=_payload(), headers=_auth()).json()[
            "written"
        ]
        is True
    )
    again = client.post("/api/v1/mesh/store", json=_payload(), headers=_auth()).json()
    assert again["written"] is False
    assert again["duplicate"] is True


def test_search_and_list_are_bounded(mesh):
    _, client = mesh
    for i in range(5):
        client.post(
            "/api/v1/mesh/store",
            json=_payload(
                memoryId=f"m-{i:03d}", text=f"observation {i} about liquidity"
            ),
            headers=_auth(),
        )
    hits = client.get("/api/v1/mesh/search?q=liquidity", headers=_auth()).json()["hits"]
    assert len(hits) == 5
    hits = client.get(
        "/api/v1/mesh/search?q=observation+2&limit=1", headers=_auth()
    ).json()["hits"]
    assert len(hits) == 1
    records = client.get("/api/v1/mesh/records?limit=3", headers=_auth()).json()[
        "records"
    ]
    assert len(records) == 3
    stats = client.get("/api/v1/mesh/stats", headers=_auth()).json()
    assert stats["recordCount"] == 5
    assert stats["byKind"]["semantic"] == 5


def test_durability_across_rehydrate(tmp_path, monkeypatch):
    """A second store instance over the same log sees prior records (replica convergence)."""
    module = _load_module()
    path = str(tmp_path / "mesh-log.jsonl")
    store1 = module.MeshStore(path)
    record = {
        "memoryId": "m-durable",
        "koreId": "KID-TEST-01",
        "kind": "semantic",
        "text": "durable",
        "textSha256": "x" * 64,
        "metadata": {},
        "correlationId": "c",
        "storedAt": "2026-12-19T00:00:00+00:00",
    }
    assert store1.store(record) is True
    store2 = module.MeshStore(path)
    assert store2.get("m-durable") is not None
    assert store2.get("m-durable")["text"] == "durable"


def test_cross_replica_refresh_visibility(tmp_path):
    """A write appended by one store becomes visible to another on read."""
    module = _load_module()
    path = str(tmp_path / "mesh-log.jsonl")
    writer = module.MeshStore(path)
    reader = module.MeshStore(path)
    record = {
        "memoryId": "m-cross",
        "koreId": "KID-TEST-02",
        "kind": "episodic",
        "text": "cross replica",
        "textSha256": "y" * 64,
        "metadata": {},
        "correlationId": "c2",
        "storedAt": "2026-12-19T00:00:00+00:00",
    }
    writer.store(record)
    assert reader.get("m-cross") is not None
