from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
RUNBOOK_PATH = REPO / "runbooks" / "RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py"
_spec = importlib.util.spec_from_file_location("metrobank_fideliter_runbook", RUNBOOK_PATH)
assert _spec and _spec.loader
runbook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runbook)


EXPECTED = f"CONFIRM RUNBOOK EXECUTION: {runbook.RUNBOOK_ID}"


def test_runbook_id_and_phrase():
    assert runbook.RUNBOOK_ID == "RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612"
    assert runbook.CONFIRMATION_PHRASE == EXPECTED


def test_dry_run_readiness_summary():
    summary = runbook.build_readiness_summary("test-corr-id", dry_run=True)
    assert summary["status"] == "READY"
    assert summary["amount"] == "500000000.00"
    assert summary["currency"] == "CHF"
    assert summary["beneficiary"]["account_number"] == "292-2-9200896-6"
    assert "FORCED_SETTLEMENT_INIT" in summary["gfo777ForceOps"]
    assert "FULL_RESYNC" in summary["globalResyncPhases"]


def test_confirmation_gate_rejects_wrong_phrase(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "WRONG PHRASE")
    with pytest.raises(RuntimeError, match="Confirmation mismatch"):
        runbook.gate_confirmation()


def test_scaffold_dry_run_script(capsys: pytest.CaptureFixture[str]):
    sys.path.insert(0, str(REPO / "Scripts"))
    import execute_metrobank_chf_500m_fideliter_global_resync_20260612_runbook as scaffold  # noqa: E402

    output = scaffold.execute({"dryRun": True})
    assert output["runbookId"] == runbook.RUNBOOK_ID
    assert output["status"] == "DRY_RUN_COMPLETE"
    assert output["parameters"]["purposeCode"] == "6110"
