from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
RUNBOOK_PATH = REPO / "runbooks" / "RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py"
EXPECTED = "CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612"


@pytest.fixture
def runbook(monkeypatch, tmp_path):
    monkeypatch.setenv("PNR_PREFLIGHT_TOKEN", "test-only-not-a-token")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "test-only-not-a-signing-key")

    def unexpected_process(*args, **kwargs):
        pytest.fail("Readiness unit tests must not invoke external commands")

    monkeypatch.setattr(subprocess, "run", unexpected_process)
    original_path = list(sys.path)
    spec = importlib.util.spec_from_file_location("metrobank_fideliter_runbook", RUNBOOK_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = original_path
    module.DEFAULT_PAYLOAD = tmp_path / "payload.json"
    return module


def test_runbook_id_and_phrase(runbook):
    assert runbook.RUNBOOK_ID == "RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612"
    assert runbook.CONFIRMATION_PHRASE == EXPECTED


def test_dry_run_readiness_summary(runbook):
    runbook.DEFAULT_PAYLOAD.write_text(json.dumps({
        "amount": "1.00", "currency": "CHF", "beneficiaryName": "Synthetic Test Beneficiary",
        "beneficiaryAccount": "test-account", "beneficiarySwift": "TESTCHZZ",
    }), encoding="utf-8")
    summary = runbook.build_readiness_summary("test-corr-id", dry_run=True)
    assert summary["status"] == "READY"
    assert summary["amount"] == "1.00"
    assert summary["currency"] == "CHF"
    assert summary["beneficiary"]["account_number"] == "test-account"
    assert "FORCED_SETTLEMENT_INIT" in summary["gfo777ForceOps"]
    assert "FULL_RESYNC" in summary["globalResyncPhases"]


@pytest.mark.parametrize("content", [None, "[]", "{invalid-json"])
def test_readiness_rejects_missing_or_malformed_payload(runbook, content):
    if content is not None:
        runbook.DEFAULT_PAYLOAD.write_text(content, encoding="utf-8")
    summary = runbook.build_readiness_summary("test-corr-id", dry_run=True)
    assert summary["status"] == "NOT_READY"
    assert summary["correlationId"] == "test-corr-id"
    assert summary["error"]


def test_confirmation_gate_rejects_wrong_phrase(monkeypatch: pytest.MonkeyPatch, runbook):
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "WRONG PHRASE")
    with pytest.raises(RuntimeError, match="Confirmation mismatch"):
        runbook.gate_confirmation()


def test_scaffold_dry_run_script(capsys: pytest.CaptureFixture[str], monkeypatch, runbook):
    monkeypatch.syspath_prepend(str(REPO / "Scripts"))
    import execute_metrobank_chf_500m_fideliter_global_resync_20260612_runbook as scaffold  # noqa: E402

    output = scaffold.execute({"dryRun": True})
    assert output["runbookId"] == runbook.RUNBOOK_ID
    assert output["status"] == "DRY_RUN_COMPLETE"
    assert output["parameters"]["purposeCode"] == "6110"
