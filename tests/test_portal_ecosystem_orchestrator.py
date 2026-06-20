"""Tests for portal ecosystem orchestrator and integration mesh."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SHARED = Path(__file__).resolve().parents[1] / "services" / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from portal_ecosystem_orchestrator import (  # noqa: E402
    cross_integrate,
    deploy,
    enhance,
    monitor,
    orchestrate_triple_validate_monitor_deploy,
    validate,
)
from portal_integration_mesh import build_integration_status, probe_portal  # noqa: E402
from portal_sovereign_profile import (  # noqa: E402
    CANONICAL_PASSPORT_TIER,
    get_omega777_frameworks,
)


def test_sovereign_frameworks_include_portal_mesh():
    frameworks = get_omega777_frameworks()
    assert any("Portal Ecosystem" in f for f in frameworks)
    assert any("OneKore" in f for f in frameworks)


def test_build_integration_status_structure():
    status = build_integration_status("admin", no_recurse=True)
    assert status["portal"] == "admin"
    assert status["passport_tier"] == CANONICAL_PASSPORT_TIER
    assert "peers" in status
    assert "sovereign_profile" in status
    assert status["federation_grade"]


def test_enhance_returns_portal_inventory():
    result = enhance(correlation_id="test-corr-enhance")
    assert result["operation"] == "ENHANCE"
    assert result["correlationId"] == "test-corr-enhance"
    assert result["portalCount"] >= 1
    assert "frameworks" in result


def test_validate_fail_open_offline():
    result = validate(correlation_id="test-corr-val", fail_closed=False)
    assert "valid" in result
    assert result["operation"] == "VALIDATE"
    assert "peerMatrix" in result


def test_cross_integrate_targets():
    result = cross_integrate(correlation_id="test-corr-xi", targets=["OneKore", "Passport"])
    assert result["operation"] == "CROSS_INTEGRATE"
    assert result["targetsTotal"] == 2
    assert len(result["results"]) == 2


def test_deploy_manifest_inventory():
    result = deploy(correlation_id="test-corr-dep")
    assert result["operation"] == "DEPLOY"
    assert isinstance(result["manifests"], list)
    assert len(result["manifests"]) >= 1


def test_monitor_returns_status():
    result = monitor(correlation_id="test-corr-mon")
    assert result["operation"] == "MONITOR"
    assert "portalsTotal" in result
    assert result["status"] in ("OPERATIONAL", "DEGRADED")


def test_triple_cycle_three_iterations():
    result = orchestrate_triple_validate_monitor_deploy(
        correlation_id="test-corr-triple",
        repeat=3,
    )
    assert result["operation"] == "TRIPLE_VALIDATE_MONITOR_DEPLOY"
    assert len(result["cycleResults"]) == 3
    for i, cycle in enumerate(result["cycleResults"], start=1):
        assert cycle["cycle"] == i
        assert "validate" in cycle
        assert "monitor" in cycle
        assert "deploy" in cycle


def test_probe_portal_unreachable_host(monkeypatch):
    monkeypatch.setenv("ADMIN_PORTAL_PUBLIC_URL", "http://127.0.0.1:1")
    probe = probe_portal("admin", path="/health", use_https=False, timeout=0.5)
    assert probe["key"] == "admin"
    assert probe["reachable"] is False
