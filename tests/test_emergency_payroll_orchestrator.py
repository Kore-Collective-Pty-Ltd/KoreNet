# -*- coding: utf-8 -*-
"""Tests for emergency payroll sovereign orchestration."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_config import load_emergency_payroll_config
from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (
    EmergencyPayrollOrchestrator,
    HumanApproval,
    REQUIRED_APPROVAL_STATEMENT,
    CEO_AUTHORITY,
    CFO_AUTHORITY,
)


def test_config_loads_waypoints_and_vaults():
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    assert cfg.primary_vault().vault_id == "FNB_ZAR_NOMFC_PRIMARY"
    assert cfg.corridor_vault().vault_id == "STANDBANK_ZAR_CORRIDOR"
    assert len(cfg.waypoints) >= 10
    assert cfg.execution_mode == "AUTOMATED"
    assert cfg.operator_handover_required is False


def test_automated_run_reaches_ready(tmp_path):
    os.environ["LICK_HMAC_KEY"] = "0x" + "ab" * 32
    os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"] = str(tmp_path)
    os.environ["KIP_SKIP_LIVE_HANDSHAKE"] = "1"
    os.environ["PAYROLL_OPERATOR_HANDOVER_REQUIRED"] = "0"
    os.environ["PAYROLL_AUTO_COMPLETE"] = "1"

    orch = EmergencyPayrollOrchestrator()
    result = orch.execute(
        approvals=[
            HumanApproval(CEO_AUTHORITY, REQUIRED_APPROVAL_STATEMENT, "2026-05-19T00:00:00Z"),
            HumanApproval(CFO_AUTHORITY, REQUIRED_APPROVAL_STATEMENT, "2026-05-19T00:00:00Z"),
        ],
        payroll_funds_zar=1_000_000.0,
    )
    assert result.execution_status == "READY"
    assert result.human_bank_submission_required is False
    assert "DISPATCH" in result.phases_completed
    assert "AUDIT" in result.phases_completed
    assert len(result.waypoints_completed) >= 1
    assert Path(result.evidence_pack_dir, "audit_certificate.txt").exists()
    assert result.parallel_tier == "PARALLEL_40"
