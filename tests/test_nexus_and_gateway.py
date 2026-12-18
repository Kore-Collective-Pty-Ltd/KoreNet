"""Tests for the NEXUS fabric global-audit + sovereign gateway receiver services."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import nexus_fabric_router as nexus_mod
from korenet_infrastructure.api import sovereign_gateway_router as gw_mod
from korenet_infrastructure.api.nexus_fabric_router import nexus_fabric_router
from korenet_infrastructure.api.sovereign_gateway_router import sovereign_gateway_router
from korenet_infrastructure.services.benjii_twin_federation import BenjiiTwinFederation
from korenet_infrastructure.services.benjii_vectormesh import BenjiiVectorMesh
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


# --------------------------------------------------------------------------- #
# Cross-process shared state (multi-pod / multi-worker coherence)
# --------------------------------------------------------------------------- #


def test_twin_federation_persistent_state_merges_instances(tmp_path):
    path = str(tmp_path / "federation.json")
    first = BenjiiTwinFederation(persist_path=path)
    second = BenjiiTwinFederation(persist_path=path)

    first.register(
        instance_id="alpha",
        endpoint="http://alpha.local",
        kore_id=GOOD_KOREID,
    )
    second.register(
        instance_id="beta",
        endpoint="http://beta.local",
        kore_id="KID-benjii-beta-01",
    )

    assert first.get("beta") is not None
    assert second.get("alpha") is not None
    snap = first.alignment_snapshot()
    assert sorted(snap["aligned"]) == ["alpha", "beta"]


def test_vectormesh_persistent_state_merges_instances(tmp_path):
    path = str(tmp_path / "vectormesh.json")
    first = BenjiiVectorMesh(persist_path=path)
    second = BenjiiVectorMesh(persist_path=path)

    r1 = first.ingest(
        instance_id="alpha",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "alpha fact", "kind": "semantic"}],
    )
    r2 = second.ingest(
        instance_id="beta",
        kore_id="KID-benjii-beta-01",
        aligned=True,
        entries=[{"text": "beta fact", "kind": "semantic"}],
    )

    stats = first.stats()
    assert stats["recallableEntries"] == 2
    assert stats["auditedEntries"] == 2
    assert set(stats["contributingInstances"]) == {"alpha", "beta"}
    assert first.lineage(r1["memoryIds"][0])["depth"] == 1
    assert second.lineage(r2["memoryIds"][0])["depth"] == 1


def test_sovereign_gateway_persistent_state_merges_instances(tmp_path):
    path = str(tmp_path / "gateway.json")
    first = SovereignGateway(persist_path=path)
    second = SovereignGateway(persist_path=path)

    accepted = first.mirror(_env("m-alpha"))
    rejected = second.mirror(_env("m-bad", koreId=None))

    assert accepted["accepted"] is True
    assert rejected["accepted"] is False
    stats = second.stats()
    assert stats["accepted"] == 1
    assert stats["rejected"] == 1
    assert stats["durable"] is True
    assert first.stats()["accepted"] == 1


def test_servicebus_event_sink_publishes_only_audited_events(monkeypatch):
    import sys
    import types

    from korenet_infrastructure.services.servicebus_event_sink import (
        ServiceBusEventSink,
    )

    messages = []

    class FakeMessage:
        def __init__(self, body, *, subject=None, correlation_id=None):
            self.body = body
            self.subject = subject
            self.correlation_id = correlation_id

    class FakeSender:
        def send_messages(self, message):
            messages.append(message)

    class FakeClient:
        def get_topic_sender(self, topic):
            assert topic == "korenet-infrastructure-errors"
            return FakeSender()

    fake_sb = types.ModuleType("azure.servicebus")
    fake_sb.ServiceBusMessage = FakeMessage
    monkeypatch.setitem(sys.modules, "azure.servicebus", fake_sb)

    sink = ServiceBusEventSink(client_factory=FakeClient)
    sink({"eventType": "ignored", "correlationId": "c0"})
    assert messages == []
    sink(
        {
            "eventType": "mesh.fanout.failed",
            "correlationId": "c1",
            "auditTopic": "korenet-infrastructure-errors",
            "data": {"plane": "korechain"},
        }
    )
    assert len(messages) == 1
    assert messages[0].subject == "mesh.fanout.failed"
    assert messages[0].correlation_id == "c1"
    assert "korechain" in messages[0].body


def test_nexus_router_mounts_require_dedicated_scope():
    from pathlib import Path

    app_src = Path("korenet_infrastructure/api/app.py").read_text(encoding="utf-8")
    assert app_src.count('require_permission("nexus:admin")') >= 4
