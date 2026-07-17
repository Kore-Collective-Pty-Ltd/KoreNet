"""Tests for the fail-closed sovereign override gate.

The gate must NEVER let a production real-money rail proceed on a fabricated
bank connection when live OAuth is unavailable, unless an operator has
explicitly armed the break-glass override. In non-production it stays open so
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


def test_production_breakglass_allows(monkeypatch):
    monkeypatch.setenv("ASPNETCORE_ENVIRONMENT", "production")
    monkeypatch.setenv("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "1")
    assert gate.is_production() is True
    assert gate.allow_sovereign_override() is True
    # Armed break-glass: permitted, must not raise.
    gate.require_live_oauth_or_raise("ABSA", RuntimeError("oauth down"))


def test_production_breakglass_falsey_still_blocks(monkeypatch):
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.setenv("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "false")
    assert gate.allow_sovereign_override() is False
    with pytest.raises(gate.SovereignOverrideBlocked):
        gate.require_live_oauth_or_raise("EUROCLEAR", RuntimeError("down"))
