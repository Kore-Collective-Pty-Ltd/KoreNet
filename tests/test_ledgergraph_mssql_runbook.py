from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_ledgergraph_mssql_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("ledgergraph_runbook", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dry_run_requires_exact_migration_hash(monkeypatch) -> None:
    module = load_module()
    parameters = {
        "migrationSha256": module.migration_hash(ROOT),
        "expectSchemaAbsent": True,
        "execute": False,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "movesMoney": False,
        },
    }
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.CONFIRMATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test")
    assert module.main() == 0


def test_rejects_hash_drift() -> None:
    module = load_module()
    parameters = {
        "migrationSha256": "0" * 64,
        "expectSchemaAbsent": True,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "movesMoney": False,
        },
    }
    try:
        module.validate_parameters(parameters, ROOT)
    except module.ValidationError as exc:
        assert "migrationSha256" in str(exc)
    else:
        raise AssertionError("hash drift was accepted")


def test_runbook_is_additive_and_excludes_sensitive_fields() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "expectSchemaAbsent" in text
    assert "DROP SCHEMA IF EXISTS korenet_graph" in text
    assert "REQUIRED_SOURCE_COLUMNS" in text
    assert "EXCLUDED_VIEW_TOKENS" in text
    assert "KORENET_SQL_CONNECTION_STRING" in text
    assert "KORENET_PG_CONNECTION_STRING" not in text
    assert "INSERT" not in (
        ROOT / "db/migrations/2026_10_08_ledger_graph_materialization_mssql.sql"
    ).read_text(encoding="utf-8")


def test_executor_registers_discovers_dispatches_and_packages_runbook() -> None:
    executor = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )

    assert "const LEDGERGRAPH_MSSQL_RUNBOOK_ID" in executor
    assert executor.count("runbookId: LEDGERGRAPH_MSSQL_RUNBOOK_ID") == 2
    assert "runbookId === LEDGERGRAPH_MSSQL_RUNBOOK_ID" in executor
    assert "Scripts', 'rb_ledgergraph_mssql_001.py" in executor
    assert "CONFIRM RUNBOOK EXECUTION: RB-LEDGERGRAPH-MSSQL-001" in executor
    assert "LEDGERGRAPH_POSTGRES" not in executor
    assert "rb_ledgergraph_postgres_001.py" not in executor
    # The executor stages its runtime payload through a curated manifest
    # rather than per-file Dockerfile COPY layers.
    manifest = (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(
        encoding="utf-8"
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_ledgergraph_mssql_001.py",
        "config/runbooks/RB-LEDGERGRAPH-MSSQL-001.yaml",
        "db/migrations/2026_10_08_ledger_graph_materialization_mssql.sql",
    ):
        assert f"{asset}|{asset}" in manifest.splitlines()
