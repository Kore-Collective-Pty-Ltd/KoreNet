"""RB-KOREONE-CHIP-SQL-SYNC-001 is retired; it must stay fail-closed.

Its migration adapter (Scripts/chip_sql_migration.py) read PostgreSQL as the
port source and is now a PostgreSQL-era tool kept for provenance only; KoreNetProd
(Azure SQL) is authoritative. The SQL-only successor is RB-KOREONE-CHIP-ROLLOUT-001
(tests/test_koreone_chip_rollout_runbook.py). These tests pin that the retired
path cannot be loaded, executed or packaged into the executor candidate image.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "Scripts"
RETIRED_SCRIPTS = ROOT / "retired" / "pg-scripts"
RETIRED = "RETIRED: PostgreSQL-era tool"


def test_retired_migration_adapter_fails_closed_on_import():
    path = RETIRED_SCRIPTS / "chip_sql_migration.py"
    spec = importlib.util.spec_from_file_location("chip_sql_migration", path)
    module = importlib.util.module_from_spec(spec)
    with pytest.raises(RuntimeError, match=RETIRED):
        spec.loader.exec_module(module)


def test_retired_runbook_handler_cannot_load(monkeypatch):
    monkeypatch.syspath_prepend(str(RETIRED_SCRIPTS))
    for name in ("chip_sql_migration", "rb_koreone_chip_sql_sync_001"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    with pytest.raises(RuntimeError, match=RETIRED):
        importlib.import_module("rb_koreone_chip_sql_sync_001")
    assert "rb_koreone_chip_sql_sync_001" not in sys.modules


def test_executor_does_not_register_or_dispatch_retired_runbook():
    index = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    registry = (
        ROOT / "Tools" / "runbook-executor" / "src" / "scriptRunbookRegistry.ts"
    ).read_text(encoding="utf-8")
    assert "RB-KOREONE-CHIP-SQL-SYNC-001" not in index
    assert "KOREONE_CHIP_SQL_SYNC_RUNBOOK_ID" not in index
    assert "rb_koreone_chip_sql_sync_001.py" not in index
    assert "parseBooleanEnv('RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC', false)" not in (
        index
    )
    assert "RB-KOREONE-CHIP-SQL-SYNC-001" not in registry
    assert "rb_koreone_chip_sql_sync_001.py" not in registry


def test_candidate_image_excludes_retired_path_and_enables_only_successor():
    directory = ROOT / "Tools" / "runbook-executor"
    candidate = (directory / "Dockerfile.chip-sql-sync").read_text()
    ignore = (directory / "Dockerfile.chip-sql-sync.dockerignore").read_text()
    successor = yaml.safe_load(
        (ROOT / "config" / "runbooks" / "RB-KOREONE-CHIP-ROLLOUT-001.yaml").read_text()
    )
    assert "ENV RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC=true" in candidate
    assert "RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC=false" not in candidate
    for retired in ("chip_sql_migration.py", "rb_koreone_chip_sql_sync_001.py"):
        assert retired not in candidate
        assert retired not in ignore
    assert "RB-KOREONE-CHIP-SQL-SYNC-001.yaml" not in candidate
    assert "COPY Scripts/ " not in candidate
    assert "COPY . ." not in candidate
    assert ignore.splitlines()[0] == "**"
    assert successor["effects"]["sqlServerOnly"] is True
    assert successor["gate"]["pnrPreflightRequired"] is True
