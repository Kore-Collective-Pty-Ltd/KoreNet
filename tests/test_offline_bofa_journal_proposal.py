"""Offline-only behavior of the single-script conversion pilot."""

import ast
import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "execute_bofa_treasury_100k_usd_mlg_iolta_journal_entry_t0.py"


def load_module():
    spec = importlib.util.spec_from_file_location("offline_bofa_journal", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_import_does_not_write_or_read_credentials(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Import attempted file output or environment credential access")

    import os
    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(os, "getenv", forbidden)
    load_module()


def test_only_offline_standard_library_imports_remain():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module.split(".")[0])
    assert imported <= {"__future__", "argparse", "json", "sys", "uuid", "datetime", "pathlib", "typing"}
    assert not any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id in {"eval", "exec", "__import__"}
        for node in ast.walk(tree)
    )


def test_draft_is_deterministic_redacted_and_not_execution_evidence():
    module = load_module()
    arguments = {"correlation_id": "TEST-DRAFT", "timestamp_utc": "2026-09-13T00:00:00Z"}
    draft = module.build_proposal(**arguments)
    assert draft == module.build_proposal(**arguments)
    assert draft["proposedInputs"]["amount"] == "100000.00"
    assert draft["proposedInputs"]["currency"] == "USD"
    assert draft["executionPerformed"] is False
    assert draft["signed"] is False
    assert draft["bankVerified"] is False
    assert draft["postingReference"] is None
    for field in ("journalId", "koreId", "uetr", "trn"):
        assert draft["proposedInputs"][field] is None
    serialized = json.dumps(draft)
    assert module.SOURCE_ACCOUNT not in serialized
    assert module.DESTINATION_ACCOUNT not in serialized
    assert "executedAt" not in draft
    assert draft["auditDelivery"]["eventBusPublished"] is False


def test_default_cli_is_stdout_only(tmp_path, monkeypatch, capsys):
    module = load_module()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JWT_BEARER", "SYNTHETIC-DO-NOT-USE")
    monkeypatch.setenv("KORENET_EVIDENCE_DIR", str(tmp_path / "ignored"))
    assert module.main([]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["status"] == "DRAFT_REQUIRES_REVIEW"
    assert "SYNTHETIC-DO-NOT-USE" not in output.out
    assert list(tmp_path.iterdir()) == []


def test_output_is_explicit_and_existing_evidence_is_not_overwritten(tmp_path, capsys):
    module = load_module()
    target = tmp_path / "proposal.json"
    assert module.main(["--output", str(target)]) == 0
    assert target.read_text(encoding="utf-8") == capsys.readouterr().out
    original = target.read_bytes()
    assert module.main(["--output", str(target)]) == 1
    assert target.read_bytes() == original
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err)["errorType"] == "FileExistsError"


def test_cli_has_no_execution_switch(capsys):
    module = load_module()
    with pytest.raises(SystemExit) as error:
        module.main(["--execute"])
    assert error.value.code == 2


def test_missing_output_directory_is_not_created(tmp_path, capsys):
    module = load_module()
    target = tmp_path / "missing" / "proposal.json"
    assert module.main(["--output", str(target)]) == 1
    assert not target.parent.exists()
    assert json.loads(capsys.readouterr().err)["executionPerformed"] is False