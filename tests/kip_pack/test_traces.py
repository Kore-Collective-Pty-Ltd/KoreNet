import os
import json
import types
import pytest

from kip_pack.traces import fetch_traces, LEVEL_PRESETS, preset_levels


def test_preset_levels_defaults():
    assert preset_levels("standard") == LEVEL_PRESETS["standard"]
    assert preset_levels("deep") == LEVEL_PRESETS["deep"]
    assert preset_levels("unknown") == LEVEL_PRESETS["standard"]


def test_fetch_traces_disabled(monkeypatch):
    monkeypatch.delenv("SENTINEL_BEARER", raising=False)
    resp = fetch_traces("UETR-1", ["hummingbird:3"], ["wise"])
    assert resp["status"] == "disabled"
    assert resp["uetr"] == "UETR-1"


def test_fetch_traces_mock(monkeypatch):
    monkeypatch.setenv("SENTINEL_BEARER", "x")
    monkeypatch.setenv("SENTINEL_MODE", "mock")
    resp = fetch_traces("UETR-2", ["ledger:deep", "sniffsniff:5"], ["gbp"])
    assert resp["status"] == "ok"
    assert resp["mode"] == "mock"
    assert resp["uetr"] == "UETR-2"
    assert any(s["type"] == "ledger" for s in resp["sections"])


def test_fetch_traces_rest_monkeypatched(monkeypatch):
    class Resp:
        def __init__(self, status_code=200, data=None):
            self._data = data or {
                "status": "ok",
                "sections": [{"type": "hummingbird", "level": 3}],
            }

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    calls = {"n": 0}

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["n"] += 1
        return Resp()

    import kip_pack.traces as tr

    monkeypatch.setenv("SENTINEL_BEARER", "token")
    monkeypatch.setenv("SENTINEL_MODE", "rest")
    monkeypatch.setenv("SENTINEL_GRPC_URL", "https://sentinel.korenet.cloud:443")
    monkeypatch.setattr(tr, "requests", types.SimpleNamespace(post=fake_post))
    resp = fetch_traces("UETR-3", ["hummingbird:3"], ["tag"])
    assert resp["status"] == "ok"
    assert calls["n"] == 1
