"""Tests for the central NEXUS hub integration catalog and audit control plane."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import nexus_hub_router as hub_mod
from korenet_infrastructure.api.nexus_hub_router import nexus_hub_router
from korenet_infrastructure.middleware.auth_middleware import (
    _get_lick_key_bytes,
    _validate_lick_signature,
)
from korenet_infrastructure.services.benjii_mesh_fanout import MeshFanout
from korenet_infrastructure.services.nexus_fabric import NexusFabric
from korenet_infrastructure.services.nexus_hub import NexusHub


def _hub() -> NexusHub:
    return NexusHub(nexus=NexusFabric(), mesh_fanout=MeshFanout(env={}), env={})


def test_catalog_contains_mesh_core_inventory_and_afri():
    hub = _hub()
    assert hub.get("nexus-fabric") is not None
    assert hub.get("sovereign-gateway") is not None
    assert hub.get("mcp-fabric-proxy") is not None
    assert hub.get("omega-nexus") is not None
    afri = hub.get("afri-commodity-nexus")
    assert afri is not None
    assert "commodity-integration" in afri["capabilities"]
    assert "korechain" in afri["dependencies"]
    assert afri["endpoint"] == (
        "http://korenet-afri-commodity-nexus.default.svc.cluster.local"
    )
    assert afri["metadata"]["legacyInClusterService"] == (
        "afri-commodity-nexus.default.svc.cluster.local"
    )
    assert afri["metadata"]["nexusAuditPath"] == "/api/v1/nexus/quantum-global-audit"
    # Canonical Option-3 inventory is folded into the same catalog without
    # overwriting mesh-plane runtime posture for duplicate ids.
    assert hub.overview()["catalog"]["inventoryServices"] >= 50
    korechain = hub.get("korechain")
    assert korechain["kind"] == "mesh-plane"
    assert "chain-api" in korechain["capabilities"]
    assert "memory-fanout" in korechain["capabilities"]


def test_core_plane_runtime_contract_wins_over_inventory_metadata():
    hub = NexusHub(
        nexus=NexusFabric(),
        mesh_fanout=MeshFanout(env={}),
        env={"KORECHAIN_ANCHOR_URL": "http://korechain-anchor.local"},
    )
    korechain = hub.get("korechain")
    assert korechain is not None
    assert korechain["endpoint"] == "http://korechain-anchor.local"
    assert korechain["kind"] == "mesh-plane"
    assert korechain["configured"] is True
    assert "chain-api" in korechain["capabilities"]
    assert "memory-fanout" in korechain["capabilities"]
    assert "korechain-api" in korechain["aliases"]


def test_graph_is_connected_and_unresolved_free():
    graph = _hub().graph()
    assert graph["nodes"] >= 70
    assert graph["edges"] > 0
    assert graph["unresolvedDependencies"] == []
    assert graph["cycles"] == []
    assert graph["operational"] is True


def test_dynamic_registration_is_event_sourced_in_nexus_chain():
    nexus = NexusFabric()
    hub = NexusHub(nexus=nexus, mesh_fanout=MeshFanout(env={}), env={})
    result = hub.register_integration(
        {
            "integrationId": "test-integration",
            "kind": "service",
            "endpoint": "http://test.local",
            "dependencies": ["korenet-api"],
        },
        correlation_id="corr-register",
    )
    assert result["audit"]["height"] == 1
    assert hub.get("test-integration")["registrationState"] == "registered"
    assert nexus.verify_chain()["valid"] is True


def test_registration_rejects_secret_metadata_and_credentialed_endpoints():
    hub = _hub()
    with pytest.raises(ValueError, match="forbidden-metadata-key"):
        hub.register_integration(
            {
                "integrationId": "bad-secret-integration",
                "metadata": {"secret": "must-not-anchor"},
            }
        )
    with pytest.raises(ValueError, match="invalid-endpoint"):
        hub.register_integration(
            {
                "integrationId": "bad-credential-integration",
                "endpoint": "https://user:password@example.internal",
            }
        )


def test_integration_event_is_anchored_and_sensitive_keys_rejected():
    nexus = NexusFabric()
    hub = NexusHub(nexus=nexus, mesh_fanout=MeshFanout(env={}), env={})
    anchored = hub.record_integration_event(
        "afri-commodity-nexus",
        "commodity.integration.observed",
        {"commodityType": "maize", "quantity": 25, "unit": "tons"},
    )
    assert anchored["integrationId"] == "afri-commodity-nexus"
    assert anchored["audit"]["height"] == 1

    with pytest.raises(ValueError, match="forbidden-event-key"):
        hub.record_integration_event(
            "afri-commodity-nexus",
            "commodity.integration.bad",
            {"customerName": "must-not-store"},
        )


def test_probe_is_explicit_and_honest():
    def transport(url: str, timeout: float) -> Dict[str, Any]:
        return {"status": 403, "bodyPreview": "zero-trust"}

    hub = NexusHub(
        nexus=NexusFabric(),
        mesh_fanout=MeshFanout(env={}),
        probe_transport=transport,
        env={"NEXUS_FABRIC_URL": "http://nexus.local"},
    )
    probe = hub.probe("nexus-fabric")
    assert probe["probed"] is True
    assert probe["status"] == 403
    assert probe["state"] == "up"  # zero-trust 403 still proves the upstream answered

    no_endpoint = NexusHub(
        nexus=NexusFabric(), mesh_fanout=MeshFanout(env={}), env={}
    ).probe("nexus-fabric")
    assert no_endpoint["state"] == "unconfigured"
    assert no_endpoint["probed"] is False


def test_persistent_chain_merges_instances_without_split_brain(tmp_path):
    path = str(tmp_path / "nexus.json")
    first = NexusFabric(persist_path=path)
    second = NexusFabric(persist_path=path)
    first.anchor({"nexusAudit": {"planesSynced": 1}})
    second.anchor({"nexusAudit": {"planesSynced": 2}})
    assert first.stats()["height"] == 2
    assert second.verify_chain()["valid"] is True
    assert first.stats()["totalPlanesSynced"] == 3


def test_auth_middleware_resolves_universal_lick_alias(monkeypatch: pytest.MonkeyPatch):
    for name in (
        "KORE_LICK_HMAC_KEY",
        "KORE-LICK-HMAC-KEY",
        "KORENET_LICK_HMAC_KEY",
        "LICK_HMAC_KEY",
        "LICK_HMAC_SECRET",
        "LICK__HmacKey",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("UNIVERSAL_LICK_HMAC_KEY", "universal-test-key")
    assert _get_lick_key_bytes() == b"universal-test-key"


def test_mesh_fanout_signature_matches_auth_middleware_contract():
    seen: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        seen.append({"payload": payload, "headers": headers})
        return {"ok": True}

    key = "dev-lick-key"
    fanout = MeshFanout(
        transport=fake,
        env={"KOREMESH_URL": "http://koremesh.local", "KORE_LICK_HMAC_KEY": key},
    )
    fanout.fan_out(
        {
            "memoryId": "m1",
            "koreId": "KID-benjii-alpha-01",
            "kind": "semantic",
            "text": "corridor",
        }
    )
    call = seen[0]
    body = json.dumps(call["payload"]).encode("utf-8")
    assert _validate_lick_signature(
        body,
        call["headers"]["x-lick-sig"],
        call["headers"]["x-lick-ts"],
        key.encode("utf-8"),
    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    hub = _hub()
    monkeypatch.setattr(hub_mod, "_hub", hub)
    app = FastAPI()
    app.include_router(nexus_hub_router)
    return TestClient(app)


def test_api_catalog_registration_event_and_afri_status(client: TestClient):
    catalog = client.get("/api/v1/nexus/hub/integrations").json()
    assert catalog["count"] >= 70

    registered = client.post(
        "/api/v1/nexus/hub/integrations",
        json={"integrationId": "api-test", "endpoint": "http://api-test.local"},
    )
    assert registered.status_code == 200, registered.text
    assert registered.json()["integration"]["registrationState"] == "registered"

    event = client.post(
        "/api/v1/nexus/hub/afri-commodity-nexus/events",
        json={
            "eventType": "commodity.integration.test",
            "data": {"commodityType": "sorghum", "quantity": 3},
        },
    )
    assert event.status_code == 200, event.text
    assert event.json()["audit"]["height"] == 2

    afri = client.get("/api/v1/nexus/hub/afri-commodity-nexus/status").json()
    assert afri["integration"]["integrationId"] == "afri-commodity-nexus"
    assert afri["liveProbed"] is False

    registered_afri = client.post("/api/v1/nexus/hub/afri-commodity-nexus/register")
    assert registered_afri.status_code == 200, registered_afri.text
    assert registered_afri.json()["audit"]["height"] == 3
    afri_after = client.get("/api/v1/nexus/hub/afri-commodity-nexus/status").json()
    assert afri_after["integration"]["registrationState"] == "registered"

    graph = client.get("/api/v1/nexus/hub/graph").json()
    assert graph["operational"] is True


def test_benjii_federation_catalog_carries_global_receiver_url_honestly():
    hub = _hub()
    twin = hub.get("benjii-twin-federation")
    assert twin is not None
    assert twin["metadata"]["globalFederationUrl"] == (
        "https://fastapi.korenet.cloud/api/v1/benjii/twin"
    )
    assert twin["metadata"]["discoveryPath"] == "/api/v1/benjii/twin/federation"
    assert twin["metadata"]["externalGeneralBenjiiConnection"] == "UNVERIFIED"
    assert twin["metadata"]["receiverIsNotExternalIdentityEvidence"] is True
