"""Tests for sovereign stack config loader."""

from __future__ import annotations

from korenet_infrastructure.services.sovereign_stack_config import (
    load_stack_registry,
    probe_url,
    recommended_env,
    stack_mode,
)


def test_load_stack_registry():
    reg = load_stack_registry()
    assert reg.get("version") == "7.7.7"
    assert "omega777" in (reg.get("probeEndpoints") or {})


def test_probe_urls():
    assert probe_url("omega777") == "https://omega777.korenet.cloud/health"
    assert probe_url("godmode") == "https://api.korenet.cloud/api/v1/godmode/health"
    assert probe_url("lifeBridge") == "https://api.korenet.cloud/api/v1/LifeBridge/health"


def test_recommended_env_omega777():
    rec = recommended_env("omega777")
    assert rec.get("LIFE_BRIDGE_INTEGRATION_MODE") == "live"


def test_stack_mode_default(monkeypatch):
    monkeypatch.delenv("SOVEREIGN_STACK_MODE", raising=False)
    assert stack_mode() == "ETERNAL_GODMODE"
