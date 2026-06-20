# -*- coding: utf-8 -*-
"""Tests for sovereign vault pairing resolver."""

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

from korenet_infrastructure.sovereign.vault_pairing_resolver import (  # noqa: E402
    collect_all_vault_pairing_specs,
    resolve_all_vault_pairings,
    verify_emergency_payroll_pairing_local,
)
from korenet_infrastructure.sovereign.emergency_payroll_config import load_emergency_payroll_config


def test_collect_pairing_specs_includes_primary_hub_to_corridor():
    specs, config = collect_all_vault_pairing_specs()
    assert config.primary_vault().vault_id == "FNB_ZAR_NOMFC_PRIMARY"
    primary = [s for s in specs if s.emergency_payroll_primary]
    assert primary
    assert primary[0].from_vault_id == "FNB_ZAR_NOMFC_PRIMARY"
    assert primary[0].to_vault_id == "STANDBANK_ZAR_CORRIDOR"


def test_verify_emergency_payroll_pairing_local_passes():
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    ok, data, detail = verify_emergency_payroll_pairing_local(
        cfg,
        primary_vault_id="FNB_ZAR_NOMFC_PRIMARY",
        corridor_vault_id="STANDBANK_ZAR_CORRIDOR",
        runbook_id="EPR-TEST",
    )
    assert ok, detail
    assert data["pairing_chain"] == [
        "FNB_ZAR_NOMFC_PRIMARY",
        "STANDBANK_ZAR_CORRIDOR",
        "EMPLOYEE_ACCOUNT",
    ]


def test_resolve_all_vault_pairings_local_only(tmp_path):
    os.environ["LICK_HMAC_KEY"] = "0x" + "ab" * 32
    os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"] = str(tmp_path)
    report = resolve_all_vault_pairings(
        correlation_id="test-vpair",
        env=dict(os.environ),
        skip_api=True,
    )
    assert report.resolved_count >= 1
    assert report.ok
    assert Path(report.evidence_pack_dir, "vault-pairing-resolution-summary.json").is_file()
