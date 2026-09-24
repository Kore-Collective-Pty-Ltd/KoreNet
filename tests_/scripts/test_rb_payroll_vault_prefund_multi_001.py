from __future__ import annotations
import importlib.util, json, sys
from pathlib import Path
import pytest
REPO = Path(__file__).resolve().parents[2]
RUNBOOK_PATH = REPO / "runbooks" / "RB-PAYROLL-VAULT-PREFUND-MULTI-001.py"
_spec = importlib.util.spec_from_file_location("payroll_prefund_runbook", RUNBOOK_PATH)
runbook = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(runbook)
def test_runbook_id_and_phrase():
    assert runbook.RUNBOOK_ID == "RB-PAYROLL-VAULT-PREFUND-MULTI-001"
def test_readiness_four_legs():
    assert runbook.build_readiness_summary("x")["legCount"] == 4
def test_confirmation_gate_rejects_wrong_phrase(monkeypatch):
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "WRONG")
    with pytest.raises(RuntimeError): runbook.gate_confirmation()
def test_mcp_registry():
    assert "RB-PAYROLL-VAULT-PREFUND-MULTI-001" in (REPO / "infra/mcp-watchdog/servers/runbook-mcp.js").read_text(encoding="utf-8")
def test_scaffold_dry_run():
    sys.path.insert(0, str(REPO / "Scripts"))
    import execute_payroll_vault_prefund_multi_001_runbook as scaffold
    assert scaffold.execute({"dryRun": True})["status"] == "DRY_RUN_COMPLETE"
def test_payload_template():
    payload = json.loads((REPO / "artifacts/runbooks/payroll-vault-prefund-multi-payload.json").read_text(encoding="utf-8"))
    assert payload["runbookId"] == runbook.RUNBOOK_ID
