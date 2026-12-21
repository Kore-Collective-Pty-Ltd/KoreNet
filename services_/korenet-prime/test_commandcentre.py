"""Inspector Gadget Command Centre tests (#4) — rollups, posture, staleness."""

from __future__ import annotations

import time

import pytest

from commandcentre import CommandCentre, CommandCentreError


def test_empty_centre_is_green():
    cc = CommandCentre()
    ov = cc.overview()
    assert ov["posture"] == "GREEN"
    assert ov["fleet"]["total"] == 0


def test_fleet_health_counts():
    cc = CommandCentre()
    cc.record_heartbeat("a", "healthy")
    cc.record_heartbeat("b", "degraded")
    cc.record_heartbeat("c", "healthy")
    fh = cc.fleet_health()
    assert fh["total"] == 3
    assert fh["counts"]["healthy"] == 2
    assert fh["counts"]["degraded"] == 1
    assert 0.66 < fh["healthyRatio"] < 0.67


def test_heartbeat_staleness_detection():
    cc = CommandCentre(stale_seconds=1)
    cc.record_heartbeat("a", "healthy", ts=time.time() - 5)
    fh = cc.fleet_health()
    assert fh["counts"]["stale"] == 1
    assert fh["counts"]["healthy"] == 0


def test_down_agent_forces_red():
    cc = CommandCentre()
    cc.record_heartbeat("a", "down")
    assert cc.overview()["posture"] == "RED"


def test_critical_alert_forces_red():
    cc = CommandCentre()
    cc.record_alert("alert-1", "CRITICAL", "sentinel", "intrusion")
    ov = cc.overview()
    assert ov["posture"] == "RED"
    assert ov["threats"]["bySeverity"]["CRITICAL"] == 1


def test_high_alert_is_amber():
    cc = CommandCentre()
    cc.record_alert("alert-1", "HIGH", "sentinel", "suspicious")
    assert cc.overview()["posture"] == "AMBER"


def test_clear_alert():
    cc = CommandCentre()
    cc.record_alert("alert-1", "HIGH", "sentinel", "x")
    assert cc.clear_alert("alert-1") is True
    assert cc.threat_centre()["active"] == 0
    assert cc.clear_alert("nope") is False


def test_compliance_fail_forces_red():
    cc = CommandCentre()
    cc.record_compliance("PCI-1", "FAIL", "PCI-DSS")
    ov = cc.overview()
    assert ov["posture"] == "RED"
    assert ov["compliance"]["byStatus"]["FAIL"] == 1
    assert ov["compliance"]["failing"][0]["checkId"] == "PCI-1"


def test_risk_critical_forces_red():
    cc = CommandCentre()
    cc.record_risk("r-1", "CRITICAL", "liquidity", "shortfall")
    assert cc.overview()["posture"] == "RED"


def test_invalid_enums_fail_closed():
    cc = CommandCentre()
    with pytest.raises(CommandCentreError):
        cc.record_heartbeat("a", "sleepy")
    with pytest.raises(CommandCentreError):
        cc.record_alert("x", "SEVERE", "s", "y")
    with pytest.raises(CommandCentreError):
        cc.record_compliance("c", "MAYBE", "GDPR")
    with pytest.raises(CommandCentreError):
        cc.record_risk("r", "EXTREME", "cat", "s")


def test_missing_id_fail_closed():
    cc = CommandCentre()
    with pytest.raises(CommandCentreError):
        cc.record_heartbeat("", "healthy")
