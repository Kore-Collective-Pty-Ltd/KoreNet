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
    # The arm claims a durable (period, target-runbook) idempotency key in
    # data/payment-idempotency.jsonl. A prior run that finished "acknowledged"
    # makes every later identical claim return status="duplicate" — the
    # ALREADY_ARMED_DEDUPE report carries no envUpdates key (KeyError). Point
    # the store at tmp_path so each test run starts from a clean claim while
    # still exercising the real PaymentGuard claim/finish path.
    monkeypatch.setenv(
        "KORENET_PAYMENT_IDEMPOTENCY_PATH", str(tmp_path / "idem.jsonl")
    )

    with patch.dict(sys.modules):
        from Scripts import arm_payroll_live_rail_v1 as mod

    import korenet_infrastructure.sovereign.payroll_funding_attestation as pfa
    from types import SimpleNamespace

    monkeypatch.setattr(mod, "_resolve_lick_key", lambda: None)
    monkeypatch.setattr(mod, "_update_dotenv", lambda updates: updates)
    monkeypatch.setattr(mod, "_record_corridor_ack", lambda *a, **k: {"recorded": True})
    # Keep the funding attestation hermetic: the real one rewrites .env and
    # drops artifact/evidence files under the repo on every call.
    monkeypatch.setattr(
        pfa,
        "attest_payroll_funding",
        lambda **kwargs: SimpleNamespace(
            ok=True,
            env_updates={"PAYROLL_VAULT_BALANCE_ZAR": "0"},
            evidence_path=str(tmp_path / "funding-attestation.json"),
            currencies=[],
        ),
    )
    # record_script_decision appends to the durable outcome log; not under test.
    monkeypatch.setattr(mod, "record_script_decision", None)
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
