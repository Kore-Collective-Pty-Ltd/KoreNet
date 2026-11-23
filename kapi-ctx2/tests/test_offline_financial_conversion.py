"""Static conversion and local-only runtime contract tests."""

import hashlib
import json
import ast
import argparse
import builtins
import io
import os
import socket
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from offline_financial_proposal import build_proposal, run_cli
from Scripts import convert_offline_financial_proposals as converter
from Scripts.convert_offline_financial_proposals import extract_definition, plan, render_adapter, scalar_literal


@pytest.mark.parametrize("expression", ["os.getenv('TOKEN')", "100 * 2", "f'{secret}'", "[1, 2]", "{'a': 1}"])
def test_expressions_are_never_evaluated(expression):
    assert scalar_literal(expression) is None


@pytest.mark.parametrize("expression,expected", [
    ('-10.5000,', ("numericLexeme", "-10.5000")),
    ('+100_000,', ("numericLexeme", "+100_000")),
    ('("source "\n "description"),', ("string", "source description")),
    ('"USD"}', ("string", "USD")),
])
def test_static_scalar_recovery(expression, expected):
    assert scalar_literal(expression) == expected


def test_multiline_literal_recovery_keeps_runtime_dependencies_unresolved():
    definition = extract_definition("sample.py", b'PURPOSE = (\n "first "\n "second"\n)\nAMOUNT = request.amount\nCURRENCY = lookup()\n')
    assert definition["candidates"][0]["value"] == "first second"
    assert "runtime object" in definition["unresolvedFields"][0]["reason"]
    assert "not executed" in definition["unresolvedFields"][1]["reason"]


def test_extraction_preserves_numeric_lexeme_conflicts_and_omits_secrets():
    source = b'AMOUNT_USD = 100_000.00\n"amount": 10.5000,\n"currency": "USD",\nJWT_SECRET = "DO-NOT-EXPOSE"\nself.amount = request.amount\nself.from broken import shim\n'
    definition = extract_definition("sample.py", source)
    assert [item["value"] for item in definition["candidates"]] == ["100_000.00", "10.5000", "USD"]
    assert definition["unresolvedFields"][0]["line"] == 5
    assert "DO-NOT-EXPOSE" not in render_adapter(definition)
    assert definition["sha256BeforeConversion"] == hashlib.sha256(source).hexdigest()


def test_draft_masks_nested_account_candidates_and_does_not_mutate_definition():
    definition = extract_definition("sample.py", b'SOURCE_ACCOUNT="123456789012"\nAMOUNT=100000\n')
    before = json.dumps(definition)
    result = build_proposal(definition, correlation_id="TEST", timestamp_utc="2026-09-13T00:00:00Z")
    assert "123456789012" not in json.dumps(result)
    assert result["sourceLiteralCandidates"][1]["value"] == "100000"
    assert result["executionPerformed"] is False and result["signed"] is False
    assert result["bankVerified"] is False
    assert json.dumps(definition) == before


def test_manifest_drift_refuses_conversion(tmp_path):
    (tmp_path / "sample.py").write_text("AMOUNT=1")
    with pytest.raises(ValueError, match="Source changed"):
        plan({"entries": [{"path": "sample.py", "sha256": "0" * 64}]}, tmp_path)


def test_operation_descriptions_remain_unclassified_not_completed():
    definition = extract_definition("operations.py", b'"name": "DISCOVERY",\n"description": "Discover registered records",\n')
    assert len(definition["candidates"]) == 2
    proposal = build_proposal(definition, correlation_id="TEST", timestamp_utc="TEST")
    assert proposal["sourceLiteralCandidates"][0]["value"] == "[REDACTED]"
    assert proposal["sourceLiteralCandidates"][1]["role"] == "UNCLASSIFIED_SOURCE_CANDIDATE"
    assert proposal["executionPerformed"] is False


@pytest.mark.parametrize("argument", ["--execute", "--execute=SYNTHETIC-SECRET", "--live", "--sign", "--out", "SYNTHETIC-SECRET"])
def test_execution_and_unknown_arguments_do_not_echo_secrets(argument, capsys):
    with pytest.raises(SystemExit) as error:
        run_cli({}, [argument])
    assert error.value.code == 2
    assert "SYNTHETIC-SECRET" not in capsys.readouterr().err


def test_explicit_output_is_exclusive_and_stdout_only_default(tmp_path, monkeypatch, capsys):
    definition = extract_definition("sample.py", b'AMOUNT=1\n')
    monkeypatch.chdir(tmp_path)
    assert run_cli(definition, []) == 0
    assert not list(tmp_path.iterdir())
    capsys.readouterr()
    target = tmp_path / "draft.json"
    assert run_cli(definition, ["--output", str(target)]) == 0
    assert target.read_text() == capsys.readouterr().out
    original = target.read_bytes()
    assert run_cli(definition, ["--output", str(target)]) == 1
    assert target.read_bytes() == original
    assert json.loads(capsys.readouterr().err)["errorType"] == "FileExistsError"


def test_free_text_never_exposes_unstructured_identifiers():
    definition = extract_definition("sample.py", b'PURPOSE="IBAN AB12 1234 password=private"\nREFERENCE="Bearer secret"\nAMOUNT="10.5000"\nCURRENCY="USD"\n')
    values = build_proposal(definition, correlation_id="TEST", timestamp_utc="TEST")["sourceLiteralCandidates"]
    assert [item["value"] for item in values] == ["[REDACTED]", "[REDACTED]", "10.5000", "USD"]


def test_parallel_application_verifies_backups_and_receipt(tmp_path, monkeypatch, capsys):
    docs = tmp_path / "docs/omega-gap-matrix"
    docs.mkdir(parents=True)
    original = b'AMOUNT=100_000.00\nself.from broken import shim\n'
    entries = []
    for name in ("first.py", "second.py"):
        (tmp_path / name).write_bytes(original)
        entries.append({"path": name, "sha256": hashlib.sha256(original).hexdigest()})
    manifest = docs / "REMAINING_INPUT_BLOCKERS.json"
    manifest.write_text(json.dumps({"entries": entries}))
    monkeypatch.setattr(converter, "ROOT", tmp_path)
    monkeypatch.setattr(converter, "MANIFEST", manifest)
    monkeypatch.setattr("sys.argv", ["converter", "--apply"])
    assert converter.main() == 0
    assert json.loads(capsys.readouterr().out)["converted"] == 2
    receipt = json.loads((docs / "OFFLINE_CONVERSION_RECEIPT.json").read_text())
    assert len(receipt["scripts"]) == 2
    for entry in receipt["scripts"]:
        assert (tmp_path / ".tmp/offline-proposal-originals" / entry["path"]).read_bytes() == original
        converted = (tmp_path / entry["path"]).read_bytes()
        assert hashlib.sha256(converted).hexdigest() == entry["adapterSha256"]
        ast.parse(converted)
    monkeypatch.setattr("sys.argv", ["converter", "--refresh", "--apply"])
    assert converter.main() == 0
    refreshed = json.loads((docs / "OFFLINE_CONVERSION_RECEIPT.json").read_text())
    assert refreshed["previousReceiptSha256"]
    assert list((tmp_path / ".tmp/offline-proposal-originals").glob("receipt-*.json"))
    (tmp_path / "first.py").write_bytes(b"changed by another editor")
    with pytest.raises(ValueError, match="Adapter changed"):
        converter.main()


def test_conflicting_backup_prevents_all_adapter_writes(tmp_path, monkeypatch):
    docs = tmp_path / "docs/omega-gap-matrix"
    docs.mkdir(parents=True)
    source = tmp_path / "sample.py"
    original = b'AMOUNT=1\n'
    source.write_bytes(original)
    manifest = docs / "REMAINING_INPUT_BLOCKERS.json"
    manifest.write_text(json.dumps({"entries": [{"path": source.name, "sha256": hashlib.sha256(original).hexdigest()}]}))
    archive = tmp_path / ".tmp/offline-proposal-originals"
    archive.mkdir(parents=True)
    (archive / source.name).write_bytes(b"different original")
    monkeypatch.setattr(converter, "ROOT", tmp_path)
    monkeypatch.setattr(converter, "MANIFEST", manifest)
    monkeypatch.setattr("sys.argv", ["converter", "--apply"])
    with pytest.raises(ValueError, match="Existing backup differs"):
        converter.main()
    assert source.read_bytes() == original
    assert not (docs / "OFFLINE_CONVERSION_RECEIPT.json").exists()


ROOT = Path(__file__).resolve().parents[1]
BATCH_ENTRIES = [entry for entry in json.loads((ROOT / "docs/omega-gap-matrix/REMAINING_INPUT_BLOCKERS.json").read_text())['entries']
                 if entry['path'] not in (converter.PILOT, '_korenet_api_openapi.json')]


@pytest.mark.parametrize("entry", BATCH_ENTRIES, ids=lambda entry: entry["path"])
def test_every_adapter_has_verified_provenance_and_no_runtime_io(entry, monkeypatch, capsys):
    archive = ROOT / ".tmp/offline-proposal-originals" / entry["path"]
    current = (ROOT / entry["path"]).read_bytes()
    tree = ast.parse(current)
    assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
                      and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "DEFINITION")
    definition = json.loads(assignment.value.args[0].value)
    assert definition["sha256BeforeConversion"] == entry["sha256"]
    if archive.exists():
        original = archive.read_bytes()
        assert hashlib.sha256(original).hexdigest() == entry["sha256"]
        assert definition == extract_definition(entry["path"], original)
    rendered = render_adapter(definition).encode("utf-8")
    assert current == rendered
    tree = ast.parse(rendered)
    assert [node.names[0].name for node in tree.body if isinstance(node, ast.Import)] == ["json"]
    assert [node.module for node in tree.body if isinstance(node, ast.ImportFrom)] == ["offline_financial_proposal"]
    code = compile(tree, entry["path"], "exec")

    def forbidden(*args, **kwargs):
        pytest.fail("Offline adapter attempted file, environment, network or process access")

    with monkeypatch.context() as guard:
        guard.setattr(argparse, "_", lambda text: text)
        guard.setattr(shutil, "get_terminal_size", lambda *args, **kwargs: os.terminal_size((80, 24)))
        for owner, attribute in ((builtins, "open"), (io, "open"), (os, "open"), (os, "getenv"),
                                 (os, "mkdir"), (os, "makedirs"), (os, "system"), (os, "stat"),
                                 (socket, "socket"), (socket, "create_connection"), (subprocess, "Popen"),
                                 (type(os.environ), "__getitem__")):
            guard.setattr(owner, attribute, forbidden)
        namespace = {"__name__": "offline_adapter_under_test"}
        exec(code, namespace)
        assert capsys.readouterr().out == ""
        assert namespace["main"]([]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == "DRAFT_REQUIRES_REVIEW"
        assert result["mode"] == "OFFLINE_PROPOSAL_ONLY"
        assert result["executionPerformed"] is result["signed"] is result["bankVerified"] is False
        assert all(value is None for value in result["transactionIdentifiers"].values())
        assert result["sourceProvenance"]["sha256BeforeConversion"] == entry["sha256"]
        assert len(result["sourceLiteralCandidates"]) == len(definition["candidates"])
        for candidate in result["sourceLiteralCandidates"]:
            assert candidate["role"] == "UNCLASSIFIED_SOURCE_CANDIDATE"
        with pytest.raises(SystemExit) as error:
            namespace["main"](["--execute=SYNTHETIC-SECRET"])
        assert error.value.code == 2
        assert "SYNTHETIC-SECRET" not in capsys.readouterr().err


def test_batch_receipt_matches_exact_scope_and_current_bytes():
    receipt = json.loads((ROOT / "docs/omega-gap-matrix/OFFLINE_CONVERSION_RECEIPT.json").read_text())
    expected = {entry["path"]: entry["sha256"] for entry in BATCH_ENTRIES}
    assert len(receipt["scripts"]) == len(expected)
    assert {entry["path"] for entry in receipt["scripts"]} == set(expected)
    assert receipt["executionPerformed"] is False
    for entry in receipt["scripts"]:
        assert entry["sourceSha256"] == expected[entry["path"]]
        assert hashlib.sha256((ROOT / entry["path"]).read_bytes()).hexdigest() == entry["adapterSha256"]


def test_all_adapters_in_fresh_processes_parallel(tmp_path):
    def invoke(entry):
        result = subprocess.run([sys.executable, "-B", str(ROOT / entry["path"])],
                                cwd=tmp_path, capture_output=True, text=True, timeout=15)
        assert result.returncode == 0, entry["path"]
        assert result.stderr == "", entry["path"]
        proposal = json.loads(result.stdout)
        assert proposal["mode"] == "OFFLINE_PROPOSAL_ONLY"
        assert proposal["executionPerformed"] is proposal["signed"] is proposal["bankVerified"] is False
        assert proposal["sourceProvenance"]["sha256BeforeConversion"] == entry["sha256"]
        return proposal["correlationId"]

    with ThreadPoolExecutor(max_workers=8) as workers:
        correlations = list(workers.map(invoke, BATCH_ENTRIES))
    assert len(set(correlations)) == len(BATCH_ENTRIES)
    assert not list(tmp_path.iterdir())