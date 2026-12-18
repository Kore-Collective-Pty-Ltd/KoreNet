"""Tests for the NEXUS fabric global-audit + sovereign gateway receiver services."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import nexus_fabric_router as nexus_mod
from korenet_infrastructure.api import sovereign_gateway_router as gw_mod
from korenet_infrastructure.api.nexus_fabric_router import nexus_fabric_router
from korenet_infrastructure.api.sovereign_gateway_router import sovereign_gateway_router
from korenet_infrastructure.services.nexus_fabric import GENESIS_HASH, NexusFabric
from korenet_infrastructure.services.sovereign_gateway import (
    SovereignGateway,
    validate_envelope,
)

GOOD_KOREID = "KID-benjii-alpha-01"


def _env(mid="m1", **over):
    e = {"memoryId": mid, "koreId": GOOD_KOREID, "kind": "semantic", "text": "corridor"}
    e.update(over)
    return e


# --------------------------------------------------------------------------- #
# NEXUS fabric (unit)
# --------------------------------------------------------------------------- #


def test_nexus_anchors_and_chains():
    nx = NexusFabric()
    r1 = nx.anchor({"nexusAudit": {"planesSynced": 2}})
    r2 = nx.anchor({"nexusAudit": {"planesSynced": 3}})
    assert r1["height"] == 1 and r2["height"] == 2
    assert r1["prevHash"] == GENESIS_HASH
    assert r2["prevHash"] == r1["hash"]  # chained
    v = nx.verify_chain()
    assert v["valid"] is True and v["height"] == 2
    assert nx.stats()["totalPlanesSynced"] == 5


def test_nexus_detects_tamper():
    nx = NexusFabric()
    nx.anchor({"nexusAudit": {"planesSynced": 1}})
    nx.anchor({"nexusAudit": {"planesSynced": 1}})
    # Tamper with the first record's payload.
    nx._chain[0]["audit"]["nexusAudit"]["planesSynced"] = 999
    v = nx.verify_chain()
    assert v["valid"] is False
    assert v["brokenAt"] == 0


def test_nexus_durable_roundtrip(tmp_path):
    p = str(tmp_path / "nexus.json")
    nx = NexusFabric(persist_path=p)
    nx.anchor({"nexusAudit": {"planesSynced": 4}})
    nx2 = NexusFabric(persist_path=p)
    assert nx2.stats()["height"] == 1
    assert nx2.verify_chain()["valid"] is True


# --------------------------------------------------------------------------- #
# Sovereign gateway (unit)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "env,ok",
    [
        (_env(), True),
        (_env(koreId=None), False),
        (_env(kind="bad"), False),
        (_env(text="  "), False),
    ],
)
def test_gateway_validation(env, ok):
    assert validate_envelope(env)[0] is ok


def test_gateway_mirror_accept_and_reject():
    gw = SovereignGateway()
    ok = gw.mirror(_env())
    assert ok["accepted"] is True and ok["mirrorId"]
    bad = gw.mirror(_env(koreId=None))
    assert bad["accepted"] is False and bad["reason"] == "missing-koreId"
    s = gw.stats()
    assert s["accepted"] == 1 and s["rejected"] == 1
    viol = [e for e in gw.events() if e["eventType"] == "gateway.mirror.rejected.v1"]
    assert viol and viol[0]["auditTopic"] == "korenet-compliance-errors"


# --------------------------------------------------------------------------- #
# API (integration) — every endpoint the fan-out client references
# --------------------------------------------------------------------------- #


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(nexus_mod, "_nexus", NexusFabric())
    monkeypatch.setattr(gw_mod, "_gateway", SovereignGateway())
    app = FastAPI()
    app.include_router(nexus_fabric_router)
    app.include_router(sovereign_gateway_router)
    return TestClient(app)


def test_api_nexus_full_cycle(client: TestClient):
    a = client.post(
        "/api/v1/nexus/audit",
        json={
            "nexusAudit": {"memoryId": "m1", "planesSynced": 2},
            "correlationId": "c1",
        },
    )
    assert a.status_code == 200, a.text
    audit_id = a.json()["auditId"]
    assert client.get(f"/api/v1/nexus/audit/{audit_id}").status_code == 200
    assert client.get("/api/v1/nexus/verify").json()["valid"] is True
    assert client.get("/api/v1/nexus/stats").json()["height"] == 1
    assert client.get("/api/v1/nexus/health").json()["status"] == "healthy"
    assert client.get("/api/v1/nexus/audit").json()["count"] == 1


def test_api_gateway_mirror_and_reject(client: TestClient):
    ok = client.post("/api/v1/gateway/mirror", json={"envelope": _env()})
    assert ok.status_code == 200, ok.text
    mid = ok.json()["mirrorId"]
    assert ok.json()["nexus"]["anchored"] is True
    assert ok.json()["nexus"]["audit"]["height"] == 1
    anchored = client.get("/api/v1/nexus/audit").json()["audits"][0]["audit"]
    assert anchored["sovereignGatewayMirror"]["mirrorId"] == mid
    assert "text" not in anchored["sovereignGatewayMirror"]
    assert client.get(f"/api/v1/gateway/mirrors/{mid}").status_code == 200

    bad = client.post("/api/v1/gateway/mirror", json={"envelope": _env(koreId=None)})
    assert bad.status_code == 422
    assert bad.json()["detail"]["reason"] == "missing-koreId"

    health = client.get("/api/v1/gateway/health").json()
    assert health["accepted"] == 1 and health["rejected"] == 1


def test_mounted_receivers_accept_fanout_lick_signature(
    monkeypatch: pytest.MonkeyPatch,
):
    import json

    from fastapi import Depends

    from korenet_infrastructure.middleware.auth_middleware import AuthMiddleware
    from korenet_infrastructure.services.benjii_mesh_fanout import MeshFanout

    key = "integration-lick-key"
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", key)
    monkeypatch.setattr(nexus_mod, "_nexus", NexusFabric())
    monkeypatch.setattr(gw_mod, "_gateway", SovereignGateway())
    auth = AuthMiddleware(auth_engine=None)
    app = FastAPI()
    app.include_router(nexus_fabric_router, dependencies=[Depends(auth.require_auth)])
    app.include_router(
        sovereign_gateway_router, dependencies=[Depends(auth.require_auth)]
    )
    client = TestClient(app)

    payload = {"nexusAudit": {"memoryId": "m1", "planesSynced": 1}}
    body = json.dumps(payload).encode("utf-8")
    fanout = MeshFanout(env={"KORE_LICK_HMAC_KEY": key})
    headers = {"Content-Type": "application/json", **fanout._sign(body)}

    denied = client.post("/api/v1/nexus/audit", content=body)
    assert denied.status_code == 401
    accepted = client.post("/api/v1/nexus/audit", content=body, headers=headers)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["height"] == 1
