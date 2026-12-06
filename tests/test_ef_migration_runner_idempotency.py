"""Tests for migration-runner EF history-drift reconciliation (SQL 2714 repair).

Covers the honest idempotency fix: when 'dotnet ef database update' replays
initial CREATE TABLE migrations because __EFMigrationsHistory rows are missing,
the runner verifies each unapplied migration's created tables against the live
schema and inserts the missing history rows for the contiguous drifted prefix
before retrying the update.
"""

import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "ef_migration_runner",
    ROOT / "Infrastructure/migration-runner/migration_runner.py",
)
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


SQLSERVER_SCRIPT = """IF OBJECT_ID(N'[__EFMigrationsHistory]') IS NULL
BEGIN
    CREATE TABLE [__EFMigrationsHistory] (
        [MigrationId] nvarchar(150) NOT NULL,
        [ProductVersion] nvarchar(32) NOT NULL,
        CONSTRAINT [PK___EFMigrationsHistory] PRIMARY KEY ([MigrationId])
    );
END;
GO

IF NOT EXISTS(SELECT * FROM [__EFMigrationsHistory] WHERE [MigrationId] = N'20260101000000_InitialLedger')
BEGIN
    CREATE TABLE [LedgerEntries] (
        [Id] uniqueidentifier NOT NULL,
        CONSTRAINT [PK_LedgerEntries] PRIMARY KEY ([Id])
    );
END;
GO

IF NOT EXISTS(SELECT * FROM [__EFMigrationsHistory] WHERE [MigrationId] = N'20260101000000_InitialLedger')
BEGIN
    CREATE TABLE [dbo].[LedgerAudit] (
        [Id] uniqueidentifier NOT NULL,
        CONSTRAINT [PK_LedgerAudit] PRIMARY KEY ([Id])
    );
END;
GO

IF NOT EXISTS(SELECT * FROM [__EFMigrationsHistory] WHERE [MigrationId] = N'20260101000000_InitialLedger')
BEGIN
    INSERT INTO [__EFMigrationsHistory] ([MigrationId], [ProductVersion])
    VALUES (N'20260101000000_InitialLedger', N'10.0.0');
END;
GO

IF NOT EXISTS(SELECT * FROM [__EFMigrationsHistory] WHERE [MigrationId] = N'20260201000000_AddIndexes')
BEGIN
    CREATE INDEX [IX_LedgerEntries_Id] ON [LedgerEntries] ([Id]);
END;
GO

IF NOT EXISTS(SELECT * FROM [__EFMigrationsHistory] WHERE [MigrationId] = N'20260201000000_AddIndexes')
BEGIN
    INSERT INTO [__EFMigrationsHistory] ([MigrationId], [ProductVersion])
    VALUES (N'20260201000000_AddIndexes', N'10.0.0');
END;
GO
"""

POSTGRES_SCRIPT = """CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260101000000_InitialLedger') THEN
    CREATE TABLE "LedgerEntries" (
        "Id" uuid NOT NULL,
        CONSTRAINT "PK_LedgerEntries" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260101000000_InitialLedger') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260101000000_InitialLedger', '10.0.0');
    END IF;
END $EF$;
"""

SCHEMA_SQLSERVER_SCRIPT = """IF OBJECT_ID(N'[ledger].[__EFMigrationsHistory]') IS NULL
BEGIN
    CREATE TABLE [ledger].[__EFMigrationsHistory] (
        [MigrationId] nvarchar(150) NOT NULL,
        [ProductVersion] nvarchar(32) NOT NULL
    );
END;
GO

IF NOT EXISTS(SELECT * FROM [ledger].[__EFMigrationsHistory] WHERE [MigrationId] = N'20260101000000_InitialLedger')
BEGIN
    CREATE TABLE [ledger].[LedgerEntries] (
        [Id] uniqueidentifier NOT NULL,
        CONSTRAINT [PK_LedgerEntries] PRIMARY KEY ([Id])
    );
END;
GO

IF NOT EXISTS(SELECT * FROM [ledger].[__EFMigrationsHistory] WHERE [MigrationId] = N'20260101000000_InitialLedger')
BEGIN
    INSERT INTO [ledger].[__EFMigrationsHistory] ([MigrationId], [ProductVersion])
    VALUES (N'20260101000000_InitialLedger', N'10.0.0');
END;
GO
"""


def test_parse_sqlserver_script_ordered_with_tables_and_versions():
    migrations = runner.parse_ef_idempotent_script(SQLSERVER_SCRIPT)
    assert [m["id"] for m in migrations] == [
        "20260101000000_InitialLedger",
        "20260201000000_AddIndexes",
    ]
    initial = migrations[0]
    assert initial["version"] == "10.0.0"
    assert initial["tables"] == ["dbo.ledgerentries", "dbo.ledgeraudit"]
    # Index-only migration creates no tables - not verifiable, never reconciled.
    assert migrations[1]["tables"] == []


def test_history_table_create_is_not_counted_as_migration_table():
    migrations = runner.parse_ef_idempotent_script(SQLSERVER_SCRIPT)
    for mig in migrations:
        assert "__efmigrationshistory" not in mig["tables"]


def test_parse_preserves_schema_and_history_table_location():
    migrations = runner.parse_ef_idempotent_script(SCHEMA_SQLSERVER_SCRIPT)
    assert migrations[0]["tables"] == ["ledger.ledgerentries"]
    assert runner.parse_ef_history_table(SCHEMA_SQLSERVER_SCRIPT) == (
        "ledger",
        "__EFMigrationsHistory",
    )


def test_schema_qualified_tables_do_not_match_wrong_schema():
    migrations = runner.parse_ef_idempotent_script(SCHEMA_SQLSERVER_SCRIPT)
    assert (
        runner.plan_history_reconciliation(
            migrations,
            applied=set(),
            existing_tables={"dbo.ledgerentries"},
        )
        == []
    )
    plan = runner.plan_history_reconciliation(
        migrations,
        applied=set(),
        existing_tables={"ledger.ledgerentries"},
    )
    assert [m["id"] for m in plan] == ["20260101000000_InitialLedger"]


def test_plan_reconciles_contiguous_drifted_prefix_only():
    migrations = runner.parse_ef_idempotent_script(SQLSERVER_SCRIPT)
    # Both initial tables exist -> initial reconciled; index-only migration
    # cannot be verified -> stops the prefix, left for EF to apply for real.
    plan = runner.plan_history_reconciliation(
        migrations,
        applied=set(),
        existing_tables={"dbo.ledgerentries", "dbo.ledgeraudit"},
    )
    assert [m["id"] for m in plan] == ["20260101000000_InitialLedger"]


def test_plan_stops_at_first_unverifiable_migration():
    migrations = runner.parse_ef_idempotent_script(SQLSERVER_SCRIPT)
    # Only one of the two initial tables exists -> nothing reconciled.
    plan = runner.plan_history_reconciliation(
        migrations, applied=set(), existing_tables={"dbo.ledgerentries"}
    )
    assert plan == []


def test_plan_skips_already_applied_migrations():
    migrations = runner.parse_ef_idempotent_script(SQLSERVER_SCRIPT)
    plan = runner.plan_history_reconciliation(
        migrations,
        applied={"20260101000000_InitialLedger"},
        existing_tables=set(),
    )
    # Initial already applied; index migration unverifiable -> empty plan.
    assert plan == []


@pytest.mark.parametrize(
    "output",
    [
        "There is already an object named 'LedgerEntries' in the database.",
        "Microsoft.Data.SqlClient.SqlException (0x80131904): error 2714",
        'Npgsql.PostgresException: 42P07: relation "LedgerEntries" already exists',
    ],
)
def test_object_exists_error_detection_positive(output):
    assert runner._has_object_exists_error(output) is True


@pytest.mark.parametrize(
    "output",
    [
        "Build succeeded. Applying migrations...",
        "The model has pending changes that have not been scaffolded",
        "login failed for user",
    ],
)
def test_object_exists_error_detection_negative(output):
    assert runner._has_object_exists_error(output) is False


def test_dialect_detection():
    assert (
        runner._detect_sql_dialect(
            "Server=tcp:sql.example,1433;Initial Catalog=korenet;User ID=u;Password=p"
        )
        == "sqlserver"
    )
    # PostgreSQL purged (2180633dc3): a postgres connection string must fail
    # closed — never classified as a reconcilable dialect.
    assert (
        runner._detect_sql_dialect(
            "Host=pg.example;Port=5432;Database=korenet;Username=u;Password=p"
        )
        is None
    )
    assert runner._detect_sql_dialect("") is None


class _FakeCursor:
    def __init__(self, conn):
        self._conn = conn
        self._rows = []

    def execute(self, sql, *args):
        lowered = sql.lower()
        if "sys.tables" in lowered or "pg_tables" in lowered:
            self._rows = [(t,) for t in sorted(self._conn.existing_tables)]
        elif "select" in lowered and "__efmigrationshistory" in lowered:
            if not self._conn.history_exists:
                raise RuntimeError("invalid object name '__EFMigrationsHistory'")
            self._rows = [(m,) for m in sorted(self._conn.applied)]
        elif "insert into" in lowered and "__efmigrationshistory" in lowered:
            self._conn.inserted.append(sql)
        return self

    def fetchall(self):
        return self._rows


class _FakeConn:
    def __init__(self, existing_tables, applied, history_exists=True):
        self.existing_tables = existing_tables
        self.applied = applied
        self.history_exists = history_exists
        self.inserted = []
        self.committed = False
        self.closed = False

    def cursor(self):
        return _FakeCursor(self)

    def commit(self):
        self.committed = True
        # Inserts are applied at commit so rollbacks discard them.
        for sql in self.inserted:
            for mig_id in (
                "20260101000000_InitialLedger",
                "20260201000000_AddIndexes",
            ):
                if mig_id in sql:
                    self.applied.add(mig_id)
                    self.history_exists = True

    def rollback(self):
        pass

    def close(self):
        self.closed = True


def test_reconcile_inserts_rows_for_verified_drift(monkeypatch):
    conn = _FakeConn(
        existing_tables={"dbo.ledgerentries", "dbo.ledgeraudit"}, applied=set()
    )
    monkeypatch.setattr(
        runner, "_open_reconcile_connection", lambda cs: (conn, "sqlserver")
    )
    result = runner.reconcile_ef_migration_history(
        "Server=tcp:x,1433;Initial Catalog=korenet", SQLSERVER_SCRIPT
    )
    assert result["attempted"] is True
    assert result["reconciled"] == ["20260101000000_InitialLedger"]
    assert conn.committed is True
    assert conn.closed is True
    assert any("InitialLedger" in sql for sql in conn.inserted)
    assert any("10.0.0" in sql for sql in conn.inserted)


def test_reconcile_uses_schema_qualified_history_table(monkeypatch):
    conn = _FakeConn(existing_tables={"ledger.ledgerentries"}, applied=set())
    monkeypatch.setattr(
        runner, "_open_reconcile_connection", lambda cs: (conn, "sqlserver")
    )
    result = runner.reconcile_ef_migration_history(
        "Server=tcp:x,1433;Initial Catalog=korenet", SCHEMA_SQLSERVER_SCRIPT
    )
    assert result["reconciled"] == ["20260101000000_InitialLedger"]
    assert result["historyTable"] == "ledger.__EFMigrationsHistory"
    assert any("[ledger].[__EFMigrationsHistory]" in sql for sql in conn.inserted)


def test_reconcile_recreates_missing_history_table(monkeypatch):
    conn = _FakeConn(
        existing_tables={"dbo.ledgerentries", "dbo.ledgeraudit"},
        applied=set(),
        history_exists=False,
    )
    monkeypatch.setattr(
        runner, "_open_reconcile_connection", lambda cs: (conn, "sqlserver")
    )
    result = runner.reconcile_ef_migration_history("Server=tcp:x", SQLSERVER_SCRIPT)
    assert result["reconciled"] == ["20260101000000_InitialLedger"]


def test_reconcile_noop_without_verifiable_drift(monkeypatch):
    conn = _FakeConn(existing_tables=set(), applied=set())
    monkeypatch.setattr(
        runner, "_open_reconcile_connection", lambda cs: (conn, "sqlserver")
    )
    result = runner.reconcile_ef_migration_history("Server=tcp:x", SQLSERVER_SCRIPT)
    assert result["reconciled"] == []
    assert result["reason"]
    assert result["firstUnverifiedMigration"] == "20260101000000_InitialLedger"
    assert result["missingTables"] == ["dbo.ledgerentries", "dbo.ledgeraudit"]
    assert result["firstUnverifiedReason"] == "created tables missing from live schema"
    assert conn.inserted == []


def test_reconcile_degrades_when_connection_unavailable(monkeypatch):
    def boom(_cs):
        raise RuntimeError("no driver")

    monkeypatch.setattr(runner, "_open_reconcile_connection", boom)
    result = runner.reconcile_ef_migration_history("Server=tcp:x", SQLSERVER_SCRIPT)
    assert result["attempted"] is False
    assert "no driver" in result["reason"]


# ---------------------------------------------------------------------------
# End-to-end execute_ef_migrations flow with a mocked dotnet CLI + database.
# ---------------------------------------------------------------------------


class _Proc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


@pytest.fixture
def ef_project_tree(tmp_path, monkeypatch):
    proj_dir = tmp_path / "src/modules/KoreNet.Test/KoreNet.Test.Infrastructure"
    proj_dir.mkdir(parents=True)
    csproj = proj_dir / "KoreNet.Test.Infrastructure.csproj"
    csproj.write_text("<Project />")
    monkeypatch.setattr(runner, "SCRIPTS_DIR", str(tmp_path))
    monkeypatch.setattr(
        runner,
        "EF_PROJECTS",
        [
            {
                "id": "efcore-testdbcontext",
                "rel_path": "src/modules/KoreNet.Test/KoreNet.Test.Infrastructure/KoreNet.Test.Infrastructure.csproj",
                "context": "TestDbContext",
            }
        ],
    )
    monkeypatch.setattr(runner, "which", lambda name: "/usr/bin/dotnet")
    monkeypatch.setattr(runner, "_ensure_dotnet_ef", lambda env: None)
    monkeypatch.setattr(runner, "hydrate_generated_migrations", lambda logger: 0)
    monkeypatch.setattr(runner, "MIGRATION_AUTO_ADD", False)
    return tmp_path


def _dotnet_dispatch(state, script_text):
    """Fake subprocess.run dispatching on the dotnet CLI invocation."""

    def fake_run(cmd, **kwargs):
        state.setdefault("commands", []).append(cmd)
        if "restore" in cmd:
            return _Proc(0, "restored")
        if cmd[:4] == ["dotnet", "ef", "migrations", "script"]:
            out_path = cmd[cmd.index("--output") + 1]
            Path(out_path).write_text(script_text)
            return _Proc(0, "script written")
        if cmd[:3] == ["dotnet", "ef", "database"]:
            state["update_calls"] += 1
            if state["update_calls"] == 1:
                return _Proc(
                    1,
                    stderr=(
                        "Microsoft.Data.SqlClient.SqlException (0x80131904): "
                        "There is already an object named 'LedgerEntries' in the "
                        "database. Error 2714"
                    ),
                )
            return _Proc(0, "Applying migrations... Done.")
        return _Proc(0, "")

    return fake_run


def test_drifted_update_is_reconciled_and_retried(ef_project_tree, monkeypatch):
    state = {"update_calls": 0}
    monkeypatch.setattr(
        runner.subprocess, "run", _dotnet_dispatch(state, SQLSERVER_SCRIPT)
    )
    conn = _FakeConn(
        existing_tables={"dbo.ledgerentries", "dbo.ledgeraudit"}, applied=set()
    )
    monkeypatch.setattr(
        runner, "_open_reconcile_connection", lambda cs: (conn, "sqlserver")
    )
    result = runner.execute_ef_migrations(
        {"host": "x", "database": "korenet"}, dry_run=False
    )
    assert result["Success"] is True
    project = result["Projects"][0]
    assert project["Success"] is True
    assert state["update_calls"] == 2
    ef_commands = [cmd for cmd in state["commands"] if cmd[:2] == ["dotnet", "ef"]]
    assert ef_commands
    assert all("--no-build" in cmd for cmd in ef_commands)
    assert conn.committed is True
    assert "history reconciliation" in project["output"]
    assert "InitialLedger" in project["output"]


def test_update_failure_without_drift_marker_not_retried(ef_project_tree, monkeypatch):
    def fake_run(cmd, **kwargs):
        if "restore" in cmd:
            return _Proc(0)
        if cmd[:3] == ["dotnet", "ef", "database"]:
            return _Proc(1, stderr="login failed for user 'korenet'")
        return _Proc(0)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    connect = MagicMock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(runner, "_open_reconcile_connection", connect)
    result = runner.execute_ef_migrations({"host": "x"}, dry_run=False)
    assert result["Success"] is False
    connect.assert_not_called()


def test_failed_retry_after_reconcile_is_reported(ef_project_tree, monkeypatch):
    def fake_run(cmd, **kwargs):
        if "restore" in cmd:
            return _Proc(0)
        if cmd[:4] == ["dotnet", "ef", "migrations", "script"]:
            out_path = cmd[cmd.index("--output") + 1]
            Path(out_path).write_text(SQLSERVER_SCRIPT)
            return _Proc(0)
        if cmd[:3] == ["dotnet", "ef", "database"]:
            return _Proc(1, stderr="There is already an object named 'LedgerEntries'")
        return _Proc(0)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    conn = _FakeConn(
        existing_tables={"dbo.ledgerentries", "dbo.ledgeraudit"}, applied=set()
    )
    monkeypatch.setattr(
        runner, "_open_reconcile_connection", lambda cs: (conn, "sqlserver")
    )
    result = runner.execute_ef_migrations({"host": "x"}, dry_run=False)
    # Even though reconciliation inserted rows, the retry still failing is an
    # honest failure - never masked.
    assert result["Success"] is False
    assert result["Projects"][0]["Success"] is False


def test_successful_update_never_triggers_reconcile(ef_project_tree, monkeypatch):
    def fake_run(cmd, **kwargs):
        return _Proc(0)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    connect = MagicMock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(runner, "_open_reconcile_connection", connect)
    result = runner.execute_ef_migrations({"host": "x"}, dry_run=False)
    assert result["Success"] is True
    connect.assert_not_called()


def test_common_fabric_genesis_bootstrapper_owned_schema_is_exempt():
    # GenesisActivationDbContext is compiled into Common.Fabric, but
    # GenesisSchemaBootstrapper.EnsureSchemaAsync owns posting_core history
    # reconciliation at service startup. The bulk runner must not double-own it.
    assert "Common.Fabric" in runner.EF_PROJECTS_EXEMPT


def test_fabric_drift_contexts_are_explicitly_exempt():
    # Fabric drift is real production schema/history divergence, not a warning
    # to suppress. PaymentFinality is a legacy shim over the same fabric/finality
    # store, so neither may be bulk-migrated outside the dedicated remediation
    # program documented in docs/architecture/fabric-dbcontext-drift-remediation.md.
    active_projects = {project["rel_path"] for project in runner.EF_PROJECTS}
    assert "Fabric.Data/Fabric.Data.csproj" not in active_projects
    assert "PaymentFinality.Module/PaymentFinality.Module.csproj" not in active_projects
    assert "Fabric.Data" in runner.EF_PROJECTS_EXEMPT
    assert "PaymentFinality.Module" in runner.EF_PROJECTS_EXEMPT


def test_auto_model_sync_scaffolding_is_opt_in():
    # Model-drift scaffolding can generate large destructive migrations. It must
    # require an explicit MIGRATION_AUTO_ADD=true rather than firing by default.
    assert runner.MIGRATION_AUTO_ADD is False


def test_legacy_raw_script_inventory_is_not_bulk_executed():
    # The former raw-script inventory mixed PostgreSQL DDL, Fabric-owned schema,
    # arbitrary operations orchestrators, and card/payment business mutations.
    # Unordered bulk execution would violate the additive-only production rail.
    assert runner.SQL_MIGRATION_SOURCES == []
    for deferred in (
        "ops/scripts",
        "db/migrations",
        "Fabric.Data/Migrations",
        "KoreNet.Governance/Migrations",
        "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/Persistence/Migrations",
        "Infrastructure/k8s/migrations",
    ):
        assert deferred in runner.SQL_SOURCES_DEFERRED


def test_legacy_standalone_ull_postgres_script_is_not_bulk_executed(monkeypatch):
    # deploy_ull_schema.sql is PostgreSQL DDL. Even when the file is present in
    # the baked repository, the SQL Server runner must not execute it simply
    # because it sits at the repository root.
    monkeypatch.setattr(runner.os.path, "isfile", lambda path: True)
    assert runner.find_migration_scripts() == []


def test_aad_sqlserver_reconcile_uses_sqlclient_adapter(monkeypatch):
    marker = object()
    monkeypatch.setattr(runner, "_SqlClientReconcileConnection", lambda cs: marker)
    conn, dialect = runner._open_reconcile_connection(
        "Server=tcp:example.database.windows.net,1433;Database=KoreNet;"
        "Authentication=Active Directory Service Principal;User Id=client;Password=secret"
    )
    assert conn is marker
    assert dialect == "sqlserver"
