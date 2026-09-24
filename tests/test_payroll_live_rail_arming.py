# -*- coding: utf-8 -*-
"""Tests for payroll live rail arming."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def test_load_credit_line_ack_reference():
    with patch.dict(sys.modules):
        from Scripts.arm_payroll_live_rail_v1 import _load_credit_line_bank_ref

    ref = _load_credit_line_bank_ref()
    assert ref.startswith("MT199-ACK-")


def test_arm_payroll_live_rail_skips_network(monkeypatch, tmp_path):
    os.environ["LICK_HMAC_KEY"] = "0123456789abcdef0123456789abcdef"
    monkeypatch.setenv("LICK_HMAC_KEY", os.environ["LICK_HMAC_KEY"])

    with patch.dict(sys.modules):
        from Scripts import arm_payroll_live_rail_v1 as mod

    monkeypatch.setattr(mod, "_resolve_lick_key", lambda: None)
    monkeypatch.setattr(mod, "_update_dotenv", lambda updates: updates)
    monkeypatch.setattr(mod, "_record_corridor_ack", lambda *a, **k: {"recorded": True})
    monkeypatch.setattr(
        mod,
        "_execute_statutory_live",
        lambda cid, period: {
            "ok": True,
            "status": "EXECUTED_LIVE_DISPATCH",
            "liveRailEnabled": True,
            "dispatch": {"sars": {"status": "DISPATCHED"}},
            "evidencePath": str(tmp_path / "statutory.json"),
        },
    )
    monkeypatch.setattr(
        mod, "_run_readiness_probe", lambda: {"exit_code": 0, "result": {}}
    )
    monkeypatch.setattr(mod, "ARTIFACTS", tmp_path)

    report = mod.arm_payroll_live_rail(
        correlation_id="test-arm",
        period="2026-06",
        ack_reference="MT199-ACK-TESTREF01",
        acknowledged_by="Test Ops",
        balance_zar=200_000_000,
        evidence_root=tmp_path,
        runbook_id="EPR-RB-TEST",
        skip_statutory=False,
        skip_readiness=False,
    )
    assert report["ok"] is True
    assert report["envUpdates"]["PAYROLL_STATUTORY_LIVE_RAIL"] == "true"
    assert report["statutoryRemittance"]["liveRailEnabled"] is True
    assert (tmp_path / "live-rail-armed-latest.json").is_file()
