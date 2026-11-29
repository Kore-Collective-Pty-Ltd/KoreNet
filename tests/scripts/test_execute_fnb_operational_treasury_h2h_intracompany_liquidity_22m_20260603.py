from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts"))

import execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603 as runbook  # noqa: E402


EXPECTED = f"CONFIRM RUNBOOK EXECUTION: {runbook.RUNBOOK_ID}"


def _set_common_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, parameters: dict) -> None:
    monkeypatch.setenv("REPO_ROOT", str(REPO))
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path))
    monkeypatch.setenv("KORENET_CORRELATION_ID", str(uuid.uuid4()))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", EXPECTED)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))


def test_dry_run_generates_ready_summary(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    _set_common_env(monkeypatch, tmp_path, {"dryRun": True})

    exit_code = runbook.main()
    assert exit_code == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "READY"
    assert payload["totals"]["transferCount"] == 15
    assert payload["totals"]["amount"] == "6060000000.00"


def test_runtime_transfers_are_verified_and_redacted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    _set_common_env(
        monkeypatch,
        tmp_path,
        {
            "valueDate": "2026-06-03",
            "feeBearer": "OUR",
            "transfers": [
                {"accountNumber": "63143136273", "amount": "2000000.00"},
                {"accountNumber": "63193789155", "amount": "5000000.00"},
                {"accountNumber": "63193784006", "amount": "5000000.00"},
                {"accountNumber": "63206085036", "amount": "5000000.00"},
                {"accountNumber": "63206084062", "amount": "5000000.00"},
                {"accountNumber": "63204842280", "amount": "1000000000.00"},
                {"accountNumber": "63042640359", "amount": "5000000000.00"},
                {"accountNumber": "62424051332", "amount": "5000000.00"},
                {"accountNumber": "63208182632", "amount": "5000000.00"},
                {"accountNumber": "62096635556", "amount": "5000000.00"},
                {"accountNumber": "62329963773", "amount": "5000000.00"},
                {"accountNumber": "53830012448", "amount": "5000000.00"},
                {"accountNumber": "62780639319", "amount": "5000000.00"},
                {"accountNumber": "62553917968", "amount": "4000000.00"},
                {"accountNumber": "62749749795", "amount": "4000000.00"}
            ]
        },
    )

    exit_code = runbook.main()
    assert exit_code == 0

    payload = json.loads(capsys.readouterr().out)
    # the dispatcher performs no rail dispatch; INSTRUCTION_RECORDED is the
    # honest terminal status (SUBMITTED would fabricate a transport claim)
    assert payload["status"] == "INSTRUCTION_RECORDED"
    rendered = json.dumps(payload)
    assert "63143136273" not in rendered
    assert "63193789155" not in rendered
    assert "63204842280" not in rendered
    assert "63042640359" not in rendered
    assert "62424051332" not in rendered
    assert "63208182632" not in rendered
    assert "62096635556" not in rendered
    assert "62329963773" not in rendered
    assert "53830012448" not in rendered
    assert "62780639319" not in rendered
    assert "62553917968" not in rendered
    assert "62749749795" not in rendered
    assert "*******6273" in rendered
    assert "*******9155" in rendered
    assert "*******2280" in rendered
    assert "*******0359" in rendered
    assert "*******1332" in rendered
    assert "*******2632" in rendered
    assert "*******5556" in rendered
    assert "*******3773" in rendered
    assert "*******2448" in rendered
    assert "*******9319" in rendered
    assert "*******7968" in rendered
    assert "*******9795" in rendered


def test_confirmation_phrase_mismatch_is_rejected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    _set_common_env(monkeypatch, tmp_path, {"dryRun": True})
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "CONFIRM RUNBOOK EXECUTION: nope")

    with pytest.raises(RuntimeError, match="Confirmation phrase mismatch"):
        runbook.main()
