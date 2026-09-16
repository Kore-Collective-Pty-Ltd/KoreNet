# -*- coding: utf-8 -*-
"""Tests for unified ecosystem master orchestrator."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from korenet_infrastructure.sovereign.unified_ecosystem_master import (
    PhaseResult,
    step_general_benjii_quorum,
    step_life_ladder_gate,
)


@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.run_life_ladder_probe")
def test_life_ladder_gate_ok(mock_life):
    mock_life.return_value = MagicMock(
        armed_for_cutover=True,
        all_green=True,
        blocking_findings=[],
        rungs=[],
    )
    result = step_life_ladder_gate("test-cid", {"LIFE_ALLOW_AMBER": "0"})
    assert result.ok is True
    assert result.detail["lifeEqualsKoreNet"] is True


def test_general_benjii_quorum_authority(monkeypatch, tmp_path):
    from korenet_infrastructure.sovereign import unified_ecosystem_master as master

    monkeypatch.setattr(master, "write_quorum_evidence", lambda envelope: tmp_path / "quorum.json")
    result = step_general_benjii_quorum("test-cid", active_phase="UNIFIED_ECOSYSTEM")
    assert result.detail["quorumAuthority"] == "benjii-prime"
    assert result.detail["executionEngine"] == "copilot-prime"


@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_life_ladder_gate")
@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_general_benjii_quorum")
@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_ecosystem_enhance")
@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_ecosystem_validate")
@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_ecosystem_cross_integrate")
@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_ecosystem_monitor")
@patch("korenet_infrastructure.sovereign.unified_ecosystem_master.step_self_heal_probe")
def test_run_master_probe_ready(
    mock_heal,
    mock_mon,
    mock_xi,
    mock_val,
    mock_enh,
    mock_quorum,
    mock_life,
):
    from korenet_infrastructure.sovereign.unified_ecosystem_master import run_unified_ecosystem_master

    ok = PhaseResult(phase="x", ok=True)
    for m in (mock_life, mock_quorum, mock_enh, mock_val, mock_xi, mock_mon, mock_heal):
        m.return_value = ok

    report = run_unified_ecosystem_master(
        correlation_id="test-cid",
        execute=False,
        phases=[
            "LIFE_LADDER_GATE",
            "GENERAL_BENJII_QUORUM",
            "ECOSYSTEM_ENHANCE",
            "ECOSYSTEM_VALIDATE",
            "ECOSYSTEM_CROSS_INTEGRATE",
            "ECOSYSTEM_MONITOR",
            "SELF_HEAL_PROBE",
        ],
        include_bank_integrations=False,
        include_uetr_uv=False,
    )
    assert report["status"] == "PROBE_READY"
    assert report["commandTriad"]["quorumAuthority"] == "benjii-prime"


def test_master_report_preserves_configured_command_triad(monkeypatch):
    from korenet_infrastructure.sovereign import unified_ecosystem_master as master

    configured = {"quorumAuthority": "test-authority", "executionEngine": "test-engine"}
    monkeypatch.setattr(master, "load_fleet_quorum_config", lambda: {"commandTriad": configured})
    monkeypatch.setattr(master, "step_self_heal_probe", lambda correlation_id: PhaseResult(phase="SELF_HEAL_PROBE", ok=True))
    report = master.run_unified_ecosystem_master(correlation_id="test-cid", execute=False, phases=["SELF_HEAL_PROBE"])
    assert report["commandTriad"] == configured
    assert report["commandTriad"] is not configured
