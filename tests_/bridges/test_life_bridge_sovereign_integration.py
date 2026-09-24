"""Tests for L.I.F.E. Bridge sovereign-stack cross-integration."""

from __future__ import annotations

import pytest

from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
    SOVEREIGN_CROSS_TARGETS,
    cross_integrate_sovereign_stack,
    monitor_sovereign_bridge,
    orchestrate_sovereign_maximum,
    probe_life_bridge_health,
    stamp_post_settlement_envelope,
    validate_sovereign_stack,
)


@pytest.fixture(autouse=True)
def _bridge_env(monkeypatch):
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("KORENET_JWT_SECRET", "dev-jwt-secret")
    monkeypatch.setenv(
        "LIFE_BRIDGE_ORACLE_SIGNERS",
        '{"s1":"key1","s2":"key2","s3":"key3"}',
    )


def test_probe_life_bridge_health_in_process():
    probe = probe_life_bridge_health(correlation_id="test-probe-1")
    assert probe.get("healthy") is True
    assert probe.get("module") == "LifeBridge"
    assert "KUSD" in str(probe.get("assets", []))


def test_cross_integrate_includes_life_bridge_target():
    result = cross_integrate_sovereign_stack(correlation_id="test-xint-1")
    targets = {r["target"] for r in result["results"]}
    assert "LifeBridge" in targets
    assert "Omega777" in targets
    assert "OneKore" in targets
    assert result["targetsTotal"] == len(SOVEREIGN_CROSS_TARGETS)
    life = next(r for r in result["results"] if r["target"] == "LifeBridge")
    assert life.get("synced") is True


def test_validate_sovereign_stack_with_pnr_disabled():
    result = validate_sovereign_stack(correlation_id="test-val-1", fail_closed=False)
    assert result["correlationId"] == "test-val-1"
    assert result["lifeBridge"]["healthy"] is True
    assert any(c["layer"] == "LifeBridge" for c in result["checks"])


def test_monitor_sovereign_bridge():
    result = monitor_sovereign_bridge(correlation_id="test-mon-1")
    assert result["correlationId"] == "test-mon-1"
    assert "lifeBridge" in result
    assert "sovereignStack" in result


def test_orchestrate_maximum_enhancement_single_cycle():
    result = orchestrate_sovereign_maximum(
        correlation_id="test-orch-1",
        repeat=1,
        phases=["ENHANCE", "VALIDATE", "MONITOR"],
    )
    assert result["maximumEnhancement"] is True
    assert len(result["cycles"]) == 1
    assert "omega777" in result
    assert result["cycles"][0]["phases"]["ENHANCE"]["lifeBridge"]["healthy"] is True


def test_orchestrate_maximum_enhancement_five_cycles():
    result = orchestrate_sovereign_maximum(correlation_id="test-orch-5", repeat=5)
    assert len(result["cycles"]) == 5
    for idx, cycle in enumerate(result["cycles"], start=1):
        assert cycle["cycle"] == idx


def test_stamp_post_settlement_envelope():
    envelope = stamp_post_settlement_envelope(
        transfer_id="LB-TEST-1",
        correlation_id="corr-1",
        kore_id="KORE-1",
        lane="LOCK_MINT",
    )
    assert envelope["transferId"] == "LB-TEST-1"
    assert envelope["oneKore"]["module"] == "LifeBridge"
    assert "omega777" in envelope
