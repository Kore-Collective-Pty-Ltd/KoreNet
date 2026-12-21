"""OmegaPrime bridge tests (OmegaPrime Wave 002).

Covers the client contract (fail-closed when unconfigured, request shape,
error mapping) and the /api/v1/orchestrate/dispatch endpoint (Tier-2 refusal,
503 when unconfigured, staged AWAITING_APPROVAL happy path). The HTTP layer is
monkeypatched — no live omegaprime required.
"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

import app as app_module
import omegaprime_bridge as bridge

client = TestClient(app_module.app)


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ok(payload):
    return _Resp(json.dumps(payload).encode())


class _FakeBridge:
    """Stand-in client recording calls; returns canned API payloads."""

    def __init__(self, configured=True, fail=None):
        self._configured = configured
        self.fail = fail
        self.calls = []

    def configured(self):
        return self._configured

    def _record(self, name, *a, **kw):
        self.calls.append((name, a, kw))
        if self.fail == name:
            raise bridge.OmegaPrimeBridgeError("simulated downstream failure")
        return {"ok": True}

    def register_mission(self, **kw):
        return self._record("register_mission", **kw)

    def transition(self, *a, **kw):
        return self._record("transition", *a, **kw)


@pytest.fixture
def fake_bridge(monkeypatch):
    fb = _FakeBridge()
    monkeypatch.setattr(app_module, "_omegaprime", fb)
    return fb


# ---------------------------------------------------------------- client


def test_client_unconfigured_is_fail_closed(monkeypatch):
    monkeypatch.delenv("OMEGAPRIME_BASE_URL", raising=False)
    c = bridge.OmegaPrimeClient(base_url="")
    assert not c.configured()
    with pytest.raises(bridge.OmegaPrimeNotConfigured):
        c.health()


def test_client_request_shape(monkeypatch):
    sent = {}

    def fake_urlopen(req, timeout=None):
        sent["url"] = req.full_url
        sent["method"] = req.get_method()
        sent["body"] = json.loads(req.data.decode())
        return _ok({"missionId": sent["body"]["missionId"]})

    monkeypatch.setattr(bridge.urllib.request, "urlopen", fake_urlopen)
    c = bridge.OmegaPrimeClient(base_url="http://omegaprime:80", timeout=3)
    out = c.register_mission(
        mission_id="KPRIME-ABC",
        mission_name="test",
        requested_by="korenet-prime",
        accountable_owner="BENJII-PRIME",
        correlation_id="cid-1",
    )
    assert out["missionId"] == "KPRIME-ABC"
    assert sent["url"] == "http://omegaprime:80/api/v1/missions"
    assert sent["method"] == "POST"
    assert sent["body"]["requestedBy"] == "korenet-prime"


def test_client_maps_409_to_conflict(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            req.full_url, 409, "conflict", {}, io.BytesIO(b'{"detail":"dup"}')
        )

    monkeypatch.setattr(bridge.urllib.request, "urlopen", fake_urlopen)
    c = bridge.OmegaPrimeClient(base_url="http://x")
    with pytest.raises(bridge.OmegaPrimeConflict):
        c.get_mission("M1")


def test_client_maps_transport_error(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(bridge.urllib.request, "urlopen", fake_urlopen)
    c = bridge.OmegaPrimeClient(base_url="http://x")
    with pytest.raises(bridge.OmegaPrimeBridgeError):
        c.health()


# ---------------------------------------------------------------- endpoint


def test_dispatch_refuses_tier2_step(fake_bridge):
    r = client.post(
        "/api/v1/orchestrate/dispatch",
        json={"objective": "audit corridor", "steps": ["collect logs", "pay counterparty"]},
    )
    assert r.status_code == 422
    assert "Tier-2" in r.json()["detail"]
    assert fake_bridge.calls == []


def test_dispatch_refuses_tier2_objective(fake_bridge):
    r = client.post(
        "/api/v1/orchestrate/dispatch",
        json={"objective": "transfer funds to settlement account"},
    )
    assert r.status_code == 422


def test_dispatch_503_when_unconfigured(monkeypatch):
    monkeypatch.setattr(app_module, "_omegaprime", _FakeBridge(configured=False))
    r = client.post(
        "/api/v1/orchestrate/dispatch",
        json={"objective": "rebuild diagnostics pack"},
    )
    assert r.status_code == 503


def test_dispatch_stages_mission_to_awaiting_approval(fake_bridge):
    r = client.post(
        "/api/v1/orchestrate/dispatch",
        json={
            "objective": "produce weekly fleet health digest",
            "steps": ["collect agent heartbeats", "render digest"],
            "assignedAgent": "bryan-fury",
            "assignedFleet": "hardkore",
        },
        headers={"x-correlation-id": "test-cid-1"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["executionStatus"] == "AWAITING_APPROVAL"
    assert body["missionId"] == "KPRIME-TEST-CID-1"
    assert body["executed"] is False

    names = [c[0] for c in fake_bridge.calls]
    assert names == ["register_mission", "transition", "transition"]
    reg_kw = fake_bridge.calls[0][2]
    assert reg_kw["assigned_agent"] == "bryan-fury"
    assert reg_kw["assigned_fleet"] == "hardkore"
    assert reg_kw["execution_plan"]["steps"][0] == "collect agent heartbeats"
    assert fake_bridge.calls[1][1] == ("KPRIME-TEST-CID-1", "VALIDATED")
    assert fake_bridge.calls[2][1] == ("KPRIME-TEST-CID-1", "AWAITING_APPROVAL")


def test_dispatch_surfaces_downstream_error(monkeypatch):
    fb = _FakeBridge(fail="transition")
    monkeypatch.setattr(app_module, "_omegaprime", fb)
    r = client.post(
        "/api/v1/orchestrate/dispatch",
        json={"objective": "index engineering runbooks"},
    )
    assert r.status_code == 502
