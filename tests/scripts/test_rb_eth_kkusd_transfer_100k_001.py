from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
RUNBOOK_PATH = REPO / "runbooks" / "RB-ETH-KKUSD-TRANSFER-100K-001.py"
_spec = importlib.util.spec_from_file_location("eth_kkusd_transfer_runbook", RUNBOOK_PATH)
runbook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runbook)


def test_runbook_id_and_phrase():
    assert runbook.RUNBOOK_ID == "RB-ETH-KKUSD-TRANSFER-100K-001"
    assert runbook.CONFIRMATION_PHRASE == (
        "CONFIRM RUNBOOK EXECUTION: RB-ETH-KKUSD-TRANSFER-100K-001"
    )


def test_readiness_summary_defaults():
    summary = runbook.build_readiness_summary("test-corr-id", dry_run=True)
    assert summary["status"] == "READY"
    assert summary["defaultAmount"] == "100000"
    assert summary["tokenContract"].lower() == runbook.KKUSD_CONTRACT.lower()


def test_confirmation_gate_rejects_wrong_phrase():
    with pytest.raises(runbook.RunbookGateError):
        runbook.gate_confirmation("WRONG")


def test_recipient_blocks_token_contract():
    with pytest.raises(runbook.RunbookGateError):
        runbook.gate_recipient(runbook.KKUSD_CONTRACT)


def test_recipient_blocks_null_address():
    with pytest.raises(runbook.RunbookGateError):
        runbook.gate_recipient("0x0000000000000000000000000000000000000000")


def test_recipient_accepts_wallet():
    runbook.gate_recipient("0x189e68461cde198755291c35933a2191ac7915d0")


def test_mcp_registry():
    mcp = (REPO / "infra/mcp-watchdog/servers/runbook-mcp.js").read_text(encoding="utf-8")
    assert "RB-ETH-KKUSD-TRANSFER-100K-001" in mcp


def test_config_yaml_present():
    yaml_path = REPO / "config/runbooks/rb-eth-kkusd-transfer-100k-001.yaml"
    assert yaml_path.exists()
    text = yaml_path.read_text(encoding="utf-8")
    assert "RB-ETH-KKUSD-TRANSFER-100K-001" in text
    assert runbook.KKUSD_CONTRACT.lower() in text.lower()


def test_dry_run_payload_seal(monkeypatch):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "to_address": "0x189e68461cde198755291c35933a2191ac7915d0",
                "amount_kkusd": 100000,
                "dryRun": True,
                "correlationId": "corr-test-001",
            }
        ),
    )
    payload = runbook.build_transfer_payload(
        corr_id="corr-test-001",
        to_address="0x189e68461cde198755291c35933a2191ac7915d0",
        amount=runbook.DEFAULT_AMOUNT,
        source_wallet=runbook.DEFAULT_TREASURY,
        dry_run=True,
    )
    assert payload.get("status") != "EXECUTED_ONCHAIN"
    assert payload["dry_run"] is True
    assert payload["lick_signature"]
