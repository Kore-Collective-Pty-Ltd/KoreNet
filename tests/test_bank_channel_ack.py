# -*- coding: utf-8 -*-
"""Unit tests for Standard Bank corridor bank channel ACK gate."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.bank_channel_ack import (  # noqa: E402
    CORRIDOR_ACK_FILENAME,
    allow_payroll_synthetic_completion,
    assert_corridor_bank_channel_ack,
    is_api_transport_failure,
    is_payment_bank_ack_satisfied,
    is_synthetic_ack_reference,
    is_valid_ack_reference,
    record_corridor_bank_channel_ack,
    resolve_corridor_bank_channel_ack,
)
from korenet_infrastructure.sovereign.emergency_payroll_config import (  # noqa: E402
    load_emergency_payroll_config,
)


def _config():
    return load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )


def test_valid_ack_reference_prefixes():
    assert is_valid_ack_reference("MT199-ACK-STD-20260520")
    assert is_valid_ack_reference("ACK-CHANNEL-001")
    assert not is_valid_ack_reference("short")
    assert not is_valid_ack_reference("ACK-SOVEREIGN-OVERRIDE-DEV")
    assert not is_valid_ack_reference("ACK-AUTO-EPR-RB-TEST-EMP1")
    assert is_synthetic_ack_reference("ACK-AUTO-batch-1")


def test_transport_failure_blocks_synthetic_completion():
    detail = "[WinError 10061] No connection could be made because the target machine actively refused it"
    assert is_api_transport_failure(detail)
    env = {"PAYROLL_AUTO_COMPLETE": "1", "PAYROLL_ALLOW_SOVEREIGN_FALLBACK": "1"}
    assert not allow_payroll_synthetic_completion(env, detail)


def test_synthetic_payment_ack_not_settled_without_harness():
    env = {"PAYROLL_REQUIRE_PAYMENT_BANK_ACK": "1"}
    assert not is_payment_bank_ack_satisfied("ACK-AUTO-EPR-1", env)


def test_missing_corridor_ack_blocks_dispatch():
    cfg = _config()
    corridor = cfg.corridor_vault()
    with tempfile.TemporaryDirectory() as td:
        pack = Path(td)
        env = {"PAYROLL_RUNBOOK_ID": "EPR-TEST-ACK"}
        ok, ack, detail = assert_corridor_bank_channel_ack(
            config=cfg, corridor=corridor, pack_dir=pack, env=env
        )
        assert not ok
        assert ack is None
        assert "missing_bank_ack" in detail


def test_env_corridor_ack_satisfies_gate():
    cfg = _config()
    corridor = cfg.corridor_vault()
    with tempfile.TemporaryDirectory() as td:
        env = {
            "PAYROLL_RUNBOOK_ID": "EPR-TEST-ACK",
            "PAYROLL_CORRIDOR_BANK_ACK": "MT199-ACK-UNIT-TEST",
            "PAYROLL_CORRIDOR_BANK_ACK_BY": "The Operator Ops",
        }
        ok, ack, detail = assert_corridor_bank_channel_ack(
            config=cfg, corridor=corridor, pack_dir=Path(td), env=env
        )
        assert ok
        assert ack is not None
        assert ack.ack_reference == "MT199-ACK-UNIT-TEST"
        assert "PAYROLL_CORRIDOR_BANK_ACK" in detail


def test_evidence_pack_corridor_ack():
    cfg = _config()
    corridor = cfg.corridor_vault()
    hmac = bytes.fromhex("ab" * 32)
    with tempfile.TemporaryDirectory() as td:
        pack = Path(td)
        record_corridor_bank_channel_ack(
            hmac_key=hmac,
            pack_dir=pack,
            runbook_id="EPR-EVIDENCE",
            corridor_vault_id=corridor.vault_id,
            ack_reference="BANK-CHANNEL-ACK-001",
            acknowledged_by="Standard Bank Ops",
        )
        assert (pack / CORRIDOR_ACK_FILENAME).is_file()
        ok, ack, detail = assert_corridor_bank_channel_ack(
            config=cfg, corridor=corridor, pack_dir=pack, env={}
        )
        assert ok
        assert ack is not None
        assert ack.source in ("EVIDENCE", "MANUAL")
        assert "evidence pack" in detail


def test_payment_ack_distinct_from_corridor():
    env = {"PAYROLL_REQUIRE_PAYMENT_BANK_ACK": "1"}
    # W24: provenance is mandatory — a bare "ACK*" string with no dispatch
    # response no longer satisfies the gate (fail-closed).
    assert not is_payment_bank_ack_satisfied("ACK-EFT-12345", env)
    assert not is_payment_bank_ack_satisfied(
        "ACK-EFT-12345", env, dispatch_response={"unrelated": "field"}
    )
    # ACK present in a real dispatch response ack field -> satisfied.
    assert is_payment_bank_ack_satisfied(
        "ACK-EFT-12345", env, dispatch_response={"bankAck": "ACK-EFT-12345"}
    )
    assert not is_payment_bank_ack_satisfied("", env)
    assert is_payment_bank_ack_satisfied("", {"PAYROLL_REQUIRE_PAYMENT_BANK_ACK": "0"})


def test_preflight_requires_ack_and_bearer():
    from korenet_infrastructure.sovereign.emergency_payroll_preflight import (
        run_emergency_payroll_preflight,
    )

    ok, errors = run_emergency_payroll_preflight({})
    assert not ok
    assert any("PAYROLL_CORRIDOR_BANK_ACK" in e for e in errors)
    assert any("SENTINEL_BEARER" in e for e in errors)


def test_preflight_readiness_skips_ack_and_bearer():
    from korenet_infrastructure.sovereign.emergency_payroll_preflight import (
        run_emergency_payroll_preflight,
    )

    ok, errors = run_emergency_payroll_preflight({}, readiness_only=True, probe_health=False)
    assert ok
    assert errors == []


def test_config_loads_bank_ack_waypoint():
    cfg = _config()
    phases = [w.phase for w in cfg.waypoints]
    assert "BANK_CHANNEL_ACK" in phases
    bank_wp = next(w for w in cfg.waypoints if w.waypoint_id == "WP-BANK-ACK")
    assert bank_wp.api_step == "ack-chain-validate"
    assert cfg.raw_pairing_steps
    assert any(s.get("require_bank_ack") for s in cfg.raw_pairing_steps if isinstance(s, dict))
