"""Static/unit tests for Scripts/apply_bank_rail_migration.py (Azure SQL port).

Never touches a database: connect() and subprocess are replaced with fakes.
"""

from __future__ import annotations

import base64
import importlib.util
import re
import sys
from pathlib import Path

import pytest
from Scripts.guards.check_no_postgres import FORBIDDEN_PYTHON_DRIVER

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "apply_bank_rail_migration.py"


def _load():
    spec = importlib.util.spec_from_file_location("apply_bank_rail_migration", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def mod():
    return _load()


class FakeCursor:
    def __init__(self, db):
        self.db = db
        self._rows: list[tuple] = []

    def execute(self, sql, params=None):
        self.db.statements.append((sql, params))
        query = sql.lstrip().startswith("SELECT")  # inventory reads only
        if query and "OBJECT_ID(?, 'U')" in sql:
            self._rows = [(1 if params[0] in self.db.tables else 0,)]
        elif query and "FROM sys.indexes" in sql and "single_posting" in sql:
            self._rows = (
                [("bank_ledger_sync_single_posting_uq",)] if self.db.index else []
            )
        elif query and "FROM sys.triggers" in sql:
            self._rows = [(t,) for t in self.db.triggers]
        else:
            self.db.ddl.append(sql)
            self._rows = []
        return self

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    def __init__(self, db):
        self.db = db

    def cursor(self):
        return FakeCursor(self.db)

    def commit(self):
        self.db.commits += 1

    def rollback(self):
        self.db.rollbacks += 1

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *rest):
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        return False


class FakeDb:
    def __init__(self, tables=(), index=False, triggers=(), on_apply=None):
        self.tables = set(tables)
        self.index = index
        self.triggers = list(triggers)
        self.on_apply = on_apply
        self.statements: list = []
        self.ddl: list[str] = []
        self.commits = 0
        self.rollbacks = 0
        self.connects: list = []


def _wire(monkeypatch, mod, db):
    def fake_connect(connstr, autocommit=False, database=None, **_):
        db.connects.append((connstr, autocommit, database))
        if db.ddl and db.on_apply:
            db.on_apply(db)
        return FakeConn(db)

    monkeypatch.setattr(mod, "_sql_connect", fake_connect)
    monkeypatch.setattr(mod, "connection_string", lambda: "Server=fake;Database=x")


# --------------------------------------------------------------------- source


def test_no_postgres_driver_or_secret_reference():
    text = SCRIPT.read_text(encoding="utf-8")
    assert FORBIDDEN_PYTHON_DRIVER not in text
    assert "mcp-postgres-db" not in text
    assert "POSTGRES_CONNECTION_STRING" not in text
    assert "to_regclass" not in text and "pg_indexes" not in text
    assert "pg_trigger" not in text
    assert "korenet-secrets" in text and "sql-connection-string" in text


def test_connection_string_prefers_env(monkeypatch, mod):
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", "Server=env;Database=KoreNetProd"
    )

    def boom(*a, **k):  # pragma: no cover - must not be reached
        raise AssertionError("kubectl must not run when env is set")

    monkeypatch.setattr(mod.subprocess, "run", boom)
    assert mod.connection_string() == "Server=env;Database=KoreNetProd"


def test_connection_string_falls_back_to_korenet_secrets(monkeypatch, mod):
    monkeypatch.setattr(mod, "try_sql_connection_string", lambda: "")
    seen = {}

    class Done:
        stdout = base64.b64encode(b"Server=k8s;Database=KoreNetProd").decode()

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        return Done()

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.connection_string() == "Server=k8s;Database=KoreNetProd"
    cmd = seen["cmd"]
    assert cmd[cmd.index("-n") + 1] == "default"
    assert "korenet-secrets" in cmd
    assert "jsonpath={.data.sql-connection-string}" in cmd


def test_connection_string_fails_closed_on_empty_secret(monkeypatch, mod):
    monkeypatch.setattr(mod, "try_sql_connection_string", lambda: "")

    class Empty:
        stdout = ""

    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: Empty())
    with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
        mod.connection_string()


# ----------------------------------------------------------------- table DDL


def test_tables_come_from_existing_azure_sql_migration(mod):
    assert (
        mod.TABLE_MIGRATION == REPO_ROOT / "db" / "azure-sql" / "010_consolidated.sql"
    )
    assert mod.TABLE_MIGRATION.is_file()
    batches = mod.table_batches()
    assert batches[0] == mod.SCHEMA_BATCH
    assert len(batches) == 1 + len(mod.OBJECTS)
    for obj, batch in zip(mod.OBJECTS, batches[1:]):
        schema, table = obj.split(".")
        assert batch.startswith(f"IF OBJECT_ID(N'{obj}', 'U') IS NULL")
        assert f"CREATE TABLE [{schema}].[{table}] (" in batch
        assert batch.rstrip().endswith(");")
        # exactly one table per extracted block
        assert batch.count("CREATE TABLE") == 1


def test_table_extraction_fails_closed_when_table_missing(tmp_path, mod):
    source = mod.TABLE_MIGRATION.read_text(encoding="utf-8-sig")
    pruned = source.replace(
        "IF OBJECT_ID(N'railsync.bank_vault_binding', 'U') IS NULL",
        "-- removed",
    )
    fake = tmp_path / "010.sql"
    fake.write_text(pruned, encoding="utf-8")
    with pytest.raises(RuntimeError, match="bank_vault_binding"):
        mod.table_batches(fake)


# ----------------------------------------------------------------- guard DDL

PG_TOKENS = (
    "jsonb",
    "::",
    "now()",
    "IF NOT EXISTS railsync",
    "plpgsql",
    "RAISE EXCEPTION",
    "text[]",
    "timestamptz",
    "CREATE INDEX IF NOT EXISTS",
    "EXECUTE FUNCTION",
)


def test_guard_batches_are_tsql_and_idempotent(mod):
    for batch in mod.GUARD_BATCHES:
        for token in PG_TOKENS:
            assert token not in batch, (token, batch[:120])
        head = batch.lstrip().split("\n", 1)[0]
        assert head.startswith("IF ") or head.startswith("CREATE OR ALTER TRIGGER")


def test_guard_batches_cover_every_pg_guard(mod):
    blob = "\n".join(mod.GUARD_BATCHES)
    for name in (
        "bank_shadow_ledger_idempotency_key_key",
        "bank_ledger_sync_single_posting_uq",
        "bank_ledger_sync_attempt_uq",
        "bank_vault_binding_active_uq",
        "bank_vault_binding_perm_chk",
        "bank_reconciliation_verdict_chk",
        "bank_ledger_sync_outcome_chk",
        "bank_shadow_ledger_direction_chk",
        "bank_shadow_ledger_ledger_state_chk",
        "bank_shadow_ledger_recon_state_chk",
        "bank_node_readiness_state_chk",
        "bank_agent_node_side_chk",
        "bank_agent_node_env_chk",
        "bank_node_readiness_node_id_fkey",
        "bank_ledger_sync_shadow_id_fkey",
        "bank_reconciliation_shadow_id_fkey",
        "bank_vault_binding_node_id_fkey",
        "[railsync].[bank_shadow_ledger_no_delete]",
        "[railsync].[bank_shadow_ledger_immutable_observation]",
    ):
        assert name in blob, name
    # Single-posting index is filtered to successful postings only.
    single = next(b for b in mod.GUARD_BATCHES if "single_posting_uq]" in b)
    assert "CREATE UNIQUE NONCLUSTERED INDEX" in single
    assert "WHERE [outcome] = N'POSTED'" in single


def test_triggers_reject_delete_and_observation_rewrite(mod):
    assert "INSTEAD OF DELETE" in mod.NO_DELETE_TRIGGER
    assert f"THROW {mod.APPEND_ONLY_DELETE_ERROR}" in mod.NO_DELETE_TRIGGER
    assert "AFTER UPDATE" in mod.IMMUTABLE_OBSERVATION_TRIGGER
    assert f"THROW {mod.APPEND_ONLY_UPDATE_ERROR}" in mod.IMMUTABLE_OBSERVATION_TRIGGER
    assert "EXCEPT" in mod.IMMUTABLE_OBSERVATION_TRIGGER
    # Derived projection columns must remain movable.
    for projection in (
        "ledger_state",
        "reconciliation_state",
        "processing_attempts",
        "servicebus_message_id",
    ):
        assert projection not in mod.OBSERVATION_COLUMNS
        assert f"[{projection}]" not in mod.IMMUTABLE_OBSERVATION_TRIGGER


def test_observation_columns_match_retired_pg_trigger(mod):
    if not mod.RETIRED_PG_MIGRATION.is_file():
        pytest.skip("retired/ not checked out")
    pg = mod.RETIRED_PG_MIGRATION.read_text(encoding="utf-8")
    block = re.search(r"IF ROW \((.*?)\) IS DISTINCT FROM", pg, re.DOTALL).group(1)
    cols = tuple(c.strip().removeprefix("NEW.") for c in block.split(","))
    assert cols == mod.OBSERVATION_COLUMNS


def test_permission_allow_list_matches_pg(mod):
    assert mod.VAULT_PERMISSIONS == (
        "READ_LEDGER",
        "READ_BALANCE",
        "RECONCILE",
        "PUBLISH_LEDGER_EVENT",
        "REQUEST_POSTING",
        "REQUEST_SETTLEMENT",
    )
    for perm in mod.VAULT_PERMISSIONS:
        assert f"N''{perm}''" in mod.PERMISSIONS_FUNCTION
    assert "ADMIN" not in mod.PERMISSIONS_FUNCTION


def test_column_narrowing_precedes_keys_on_those_columns(mod):
    batches = list(mod.GUARD_BATCHES)

    def first(fragment):
        return next(i for i, b in enumerate(batches) if fragment in b)

    narrow = first("ALTER COLUMN [idempotency_key] nvarchar(450)")
    assert narrow < first("bank_shadow_ledger_idempotency_key_key")
    assert narrow < first("bank_ledger_sync_single_posting_uq")
    assert first("ALTER COLUMN [outcome] nvarchar(32)") < first(
        "bank_ledger_sync_single_posting_uq"
    )
    assert first("bank_vault_permissions_allowed', 'FN'") < first(
        "bank_vault_binding_perm_chk"
    )


# ---------------------------------------------------------------- inventory


def test_inventory_uses_sql_server_catalog(mod):
    db = FakeDb(
        tables=mod.OBJECTS,
        index=True,
        triggers=[
            "bank_shadow_ledger_no_delete",
            "bank_shadow_ledger_immutable_observation",
        ],
    )
    out = mod.inventory(FakeCursor(db))
    assert all(out[o] is True for o in mod.OBJECTS)
    assert out["index:bank_ledger_sync_single_posting_uq"] is True
    assert out["triggers"] == [
        "bank_shadow_ledger_immutable_observation",
        "bank_shadow_ledger_no_delete",
    ]
    for sql, params in db.statements:
        assert "%s" not in sql
        if params:
            assert "?" in sql


# --------------------------------------------------------------------- main


def test_check_mode_inspects_only(monkeypatch, capsys, mod):
    db = FakeDb()
    _wire(monkeypatch, mod, db)
    monkeypatch.setattr(sys, "argv", ["x", "--check"])
    assert mod.main() == 0
    assert db.ddl == []
    assert db.connects == [("Server=fake;Database=x", False, "KoreNetProd")]
    assert "BEFORE:" in capsys.readouterr().out


def test_requires_a_mode(monkeypatch, mod):
    monkeypatch.setattr(sys, "argv", ["x"])
    with pytest.raises(SystemExit):
        mod.main()


def _materialise(db):
    db.tables.update(
        (
            "railsync.bank_agent_node",
            "railsync.bank_node_readiness",
            "railsync.bank_shadow_ledger",
            "railsync.bank_ledger_sync",
            "railsync.bank_reconciliation",
            "railsync.bank_vault_binding",
        )
    )
    db.index = True
    db.triggers = [
        "bank_shadow_ledger_no_delete",
        "bank_shadow_ledger_immutable_observation",
    ]


def test_apply_runs_tables_then_guards_and_commits(monkeypatch, capsys, mod):
    db = FakeDb(on_apply=_materialise)
    _wire(monkeypatch, mod, db)
    monkeypatch.setattr(sys, "argv", ["x", "--apply"])
    assert mod.main() == 0
    assert db.ddl == mod.migration_batches()
    assert db.commits >= 1
    assert "OK: bank-rail Agent.Node schema present" in capsys.readouterr().out


def test_apply_fails_closed_when_guard_index_absent(monkeypatch, capsys, mod):
    def partial(db):
        _materialise(db)
        db.index = False

    db = FakeDb(on_apply=partial)
    _wire(monkeypatch, mod, db)
    monkeypatch.setattr(sys, "argv", ["x", "--apply"])
    assert mod.main() == 1
    err = capsys.readouterr().err
    assert "index:bank_ledger_sync_single_posting_uq" in err


def test_apply_fails_closed_before_db_when_source_missing(monkeypatch, tmp_path, mod):
    db = FakeDb()
    _wire(monkeypatch, mod, db)
    monkeypatch.setattr(mod, "TABLE_MIGRATION", tmp_path / "absent.sql")
    monkeypatch.setattr(sys, "argv", ["x", "--apply"])
    with pytest.raises(FileNotFoundError):
        mod.main()
    assert db.ddl == []
