"""Tests for Benjii Twin Federation (peer-instance registration + alignment).

Proves instances connect in and align under a valid KoreID, that a missing/
invalid KoreID is quarantined (fail-closed) not aligned, heartbeats sync, and
the alignment snapshot separates aligned vs quarantined instances.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import benjii_twin_router as fed_module
from korenet_infrastructure.api.benjii_twin_router import benjii_twin_router
from korenet_infrastructure.services.benjii_twin_federation import (
    PRIME_AUTHORITY,
    BenjiiTwinFederation,
    InstanceState,
    is_valid_koreid,
)

GOOD_KOREID = "KID-benjii-alpha-01"
UUID_KOREID = "7178fbe6-a8a9-4637-b28b-89f55ee03307"


# --------------------------------------------------------------------------- #
# KoreID validation (unit)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("kid", [GOOD_KOREID, UUID_KOREID, "KOREID-xyz123"])
def test_valid_koreids(kid):
    assert is_valid_koreid(kid) is True


@pytest.mark.parametrize("kid", [None, "", "nope", "KID-x", "12345"])
def test_invalid_koreids(kid):
    assert is_valid_koreid(kid) is False


# --------------------------------------------------------------------------- #
# Manager (unit)
# --------------------------------------------------------------------------- #


def test_register_valid_instance_aligns():
    fed = BenjiiTwinFederation()
    rec = fed.register(
        instance_id="benjii-2", endpoint="https://b2.twin.local", kore_id=GOOD_KOREID
    )
    assert rec["state"] == InstanceState.ALIGNED
    assert rec["alignedTo"] == PRIME_AUTHORITY
    assert rec["koreIdValid"] is True
    assert any(
        e["eventType"] == "korenet.benjii.twin.registered.v1" for e in fed.events()
    )


def test_register_without_koreid_is_quarantined_failclosed():
    fed = BenjiiTwinFederation()
    rec = fed.register(
        instance_id="benjii-bad", endpoint="https://x.twin.local", kore_id=None
    )
    assert rec["state"] == InstanceState.QUARANTINED
    assert rec["alignedTo"] is None
    assert rec["koreIdValid"] is False
    viol = [e for e in fed.events() if e["eventType"] == "koreid.policy.violation"]
    assert viol and viol[0]["auditTopic"] == "korenet-compliance-errors"


def test_heartbeat_and_alignment_snapshot():
    fed = BenjiiTwinFederation()
    fed.register(
        instance_id="b-ok", endpoint="https://ok.twin.local", kore_id=UUID_KOREID
    )
    fed.register(instance_id="b-bad", endpoint="https://bad.twin.local", kore_id="nope")
    hb = fed.heartbeat("b-ok", state_summary={"load": 0.2})
    assert hb["stateSummary"] == {"load": 0.2}

    snap = fed.alignment_snapshot()
    assert snap["authority"] == PRIME_AUTHORITY
    assert "b-ok" in snap["aligned"]
    assert "b-bad" in snap["quarantined"]


def test_heartbeat_unknown_instance_raises():
    fed = BenjiiTwinFederation()
    with pytest.raises(KeyError):
        fed.heartbeat("ghost")


def test_deregister():
    fed = BenjiiTwinFederation()
    fed.register(
        instance_id="b-x", endpoint="https://x.twin.local", kore_id=GOOD_KOREID
    )
    rec = fed.deregister("b-x")
    assert rec["state"] == InstanceState.DEREGISTERED
    assert rec["alignedTo"] is None


# --------------------------------------------------------------------------- #
# API (integration)
# --------------------------------------------------------------------------- #


@pytest.fixture
def fed_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(fed_module, "_federation", BenjiiTwinFederation())
    app = FastAPI()
    app.include_router(benjii_twin_router)  # anonymous in the test harness
    return TestClient(app)


def test_api_register_heartbeat_alignment(fed_client: TestClient):
    resp = fed_client.post(
        "/api/v1/benjii/twin/register",
        json={
            "instanceId": "benjii-3",
            "endpoint": "https://b3.twin.local",
            "koreId": GOOD_KOREID,
            "version": "v777",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["alignedTo"] == PRIME_AUTHORITY

    hb = fed_client.post(
        "/api/v1/benjii/twin/benjii-3/heartbeat", json={"stateSummary": {"ok": True}}
    )
    assert hb.status_code == 200

    snap = fed_client.get("/api/v1/benjii/twin/alignment").json()
    assert "benjii-3" in snap["aligned"]


def test_api_register_without_koreid_is_422(fed_client: TestClient):
    resp = fed_client.post(
        "/api/v1/benjii/twin/register",
        json={"instanceId": "benjii-bad", "endpoint": "https://bad.twin.local"},
    )
    assert resp.status_code == 422, resp.text
    assert resp.json()["detail"]["quarantined"] is True


def test_api_federation_discovery_exposes_global_url_honestly(
    fed_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("BENJII_GLOBAL_FEDERATION_URL", raising=False)
    resp = fed_client.get("/api/v1/benjii/twin/federation")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["globalUrl"] == "https://fastapi.korenet.cloud/api/v1/benjii/twin"
    assert body["endpoints"]["register"].endswith("/api/v1/benjii/twin/register")
    assert body["authentication"]["permission"] == "nexus:admin"
    assert body["externalGeneralBenjii"]["connection"] == "UNVERIFIED"
    assert body["externalGeneralBenjii"]["status"] == "NOT_VERIFIED"


def test_api_federation_discovery_honours_configured_global_url(
    fed_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv(
        "BENJII_GLOBAL_FEDERATION_URL", "https://federation.example.test/benjii/twin/"
    )
    body = fed_client.get("/api/v1/benjii/twin/federation").json()
    assert body["globalUrl"] == "https://federation.example.test/benjii/twin"
    assert body["endpoints"]["alignment"] == (
        "https://federation.example.test/benjii/twin/alignment"
    )
