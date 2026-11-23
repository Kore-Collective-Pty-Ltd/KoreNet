"""Tests for the fail-closed sovereign override gate.

The gate must NEVER let a production real-money rail proceed on a fabricated
bank connection when live OAuth is unavailable. Environment flags cannot
authorize an authentication bypass. In non-production it stays open so
dev/staging rails work without live bank OAuth endpoints. NO_SILENT_FAILURES.
"""

from __future__ import annotations

import importlib

import pytest

gate = importlib.import_module(
    "korenet_infrastructure.banking_rails.sovereign_override_gate"
)


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    from korenet_infrastructure.middleware import event_bus_singleton

    monkeypatch.setattr(event_bus_singleton, "_publish", lambda *args: None)
    for var in (
        "KORENET_PRODUCTION",
        "ASPNETCORE_ENVIRONMENT",
        "KORENET_SOVEREIGN_OVERRIDE_ALLOWED",
    ):
        monkeypatch.delenv(var, raising=False)
    yield


def test_non_production_allows_override(monkeypatch):
    assert gate.is_production() is False
    assert gate.allow_sovereign_override() is True
    # Must not raise in dev/staging.
    gate.require_live_oauth_or_raise("ABSA", RuntimeError("oauth down"))


@pytest.mark.parametrize(
    "var,value",
    [
        ("KORENET_PRODUCTION", "1"),
        ("KORENET_PRODUCTION", "true"),
        ("ASPNETCORE_ENVIRONMENT", "production"),
    ],
)
def test_production_detected(monkeypatch, var, value):
    monkeypatch.setenv(var, value)
    assert gate.is_production() is True


def test_production_fail_closed_raises(monkeypatch):
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    assert gate.allow_sovereign_override() is False
    underlying = RuntimeError("bank oauth 503")
    with pytest.raises(gate.SovereignOverrideBlocked) as ei:
        gate.require_live_oauth_or_raise("ABSA", underlying)
    # underlying cause is chained (auditability, not silently swallowed)
    assert ei.value.__cause__ is underlying


@pytest.mark.parametrize("override", ["1", "true", "yes", "on"])
def test_production_environment_breakglass_cannot_bypass(monkeypatch, override):
    monkeypatch.setenv("ASPNETCORE_ENVIRONMENT", "production")
    monkeypatch.setenv("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", override)
    assert gate.is_production() is True
    assert gate.allow_sovereign_override() is False
    with pytest.raises(gate.SovereignOverrideBlocked):
        gate.require_live_oauth_or_raise("ABSA", RuntimeError("oauth down"))


def test_oauth_rejection_is_correlated_and_redacted(monkeypatch, caplog):
    from korenet_infrastructure.middleware import event_bus_singleton

    events = []
    monkeypatch.setattr(event_bus_singleton, "_publish", lambda topic, payload: events.append((topic, payload)))
    monkeypatch.setenv("KORENET_PRODUCTION", "true")
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-correlation")
    with pytest.raises(gate.SovereignOverrideBlocked):
        gate.require_live_oauth_or_raise("test-bank", RuntimeError("private-provider-data"))
    assert len(events) == 1
    assert events[0][0] == "korenet-vault-errors"
    assert events[0][1]["correlationId"] == "test-correlation"
    assert "private-provider-data" not in caplog.text


def test_error_routing_failure_does_not_open_gate(monkeypatch):
    from korenet_infrastructure.middleware import event_bus_singleton

    def fail(*args):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(event_bus_singleton, "_publish", fail)
    monkeypatch.setenv("KORENET_PRODUCTION", "true")
    underlying = RuntimeError("oauth unavailable")
    with pytest.raises(gate.SovereignOverrideBlocked) as caught:
        gate.require_live_oauth_or_raise("test-bank", underlying)
    assert caught.value.__cause__ is underlying


def test_production_breakglass_falsey_still_blocks(monkeypatch):
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.setenv("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "false")
    assert gate.allow_sovereign_override() is False
    with pytest.raises(gate.SovereignOverrideBlocked):
        gate.require_live_oauth_or_raise("EUROCLEAR", RuntimeError("down"))


@pytest.mark.parametrize("variable,value", [("KORENET_PRODUCTION", "1"), ("ASPNETCORE_ENVIRONMENT", "Production")])
def test_connector_cannot_mark_oauth_failure_connected(monkeypatch, variable, value):
    from korenet_infrastructure.banking_rails.absa_connector import ABSAConnector

    def unavailable(self):
        raise RuntimeError("test OAuth unavailable")

    monkeypatch.setenv(variable, value)
    monkeypatch.setenv("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "true")
    monkeypatch.delenv("ABSA_KILL_SWITCH", raising=False)
    monkeypatch.setattr(ABSAConnector, "_authenticate", unavailable)
    connector = ABSAConnector()
    with pytest.raises(gate.SovereignOverrideBlocked):
        connector.connect({})
    assert not connector._connected
    assert connector._oauth_token != "SOVEREIGN_OVERRIDE"
