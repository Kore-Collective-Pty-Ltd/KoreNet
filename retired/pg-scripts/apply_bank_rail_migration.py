"""Apply the bank-rail Agent.Node migration to Azure SQL (KoreNetProd).

Structural and idempotent. Creates no rows, moves no data, touches no existing
table outside the six railsync.bank_* tables. Prints a before/after object
inventory so the change is evidenced rather than asserted. Never prints the
connection string.

PostgreSQL is retired. Schema sources, in order:

  * TABLES — owned by ``db/azure-sql/010_consolidated.sql``. They are NOT
    duplicated here: the six idempotent ``IF OBJECT_ID(...) IS NULL CREATE
    TABLE`` blocks are extracted from that file at run time (fail-closed if any
    is missing).
  * GUARDS — the integrity guards of the retired PostgreSQL migration
    (``retired/pg-fabric-migrations/20260914000001_AddBankRailAgentNode.sql``:
    UNIQUE idempotency key, single-posting filtered unique index, append-only
    triggers, CHECK constraints, FKs, column defaults) have NO counterpart in
    ``db/azure-sql``. Their T-SQL translation is ``GUARD_BATCHES`` below.

  python Scripts/apply_bank_rail_migration.py --check     # inspect only
  python Scripts/apply_bank_rail_migration.py --apply
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
TABLE_MIGRATION = REPO_ROOT / "db" / "azure-sql" / "010_consolidated.sql"
RETIRED_PG_MIGRATION = (
    REPO_ROOT
    / "retired"
    / "pg-fabric-migrations"
    / "20260914000001_AddBankRailAgentNode.sql"
)
DATABASE = "KoreNetProd"

OBJECTS = (
    "railsync.bank_agent_node",
    "railsync.bank_node_readiness",
    "railsync.bank_shadow_ledger",
    "railsync.bank_ledger_sync",
    "railsync.bank_reconciliation",
    "railsync.bank_vault_binding",
)

SCHEMA_BATCH = "IF SCHEMA_ID(N'railsync') IS NULL EXEC(N'CREATE SCHEMA [railsync];');"

_TABLE_BLOCK = re.compile(
    r"IF OBJECT_ID\(N'railsync\.(?P<name>bank_\w+)', 'U'\) IS NULL\s*\n"
    r"CREATE TABLE \[railsync\]\.\[(?P=name)\] \(.*?\n\);",
    re.DOTALL,
)


def connection_string() -> str:
    """Resolve the Azure SQL connection string, fail-closed. Never printed.

    Env first (KORENET_SQL_CONNECTION_STRING et al. via _sql_env), then the
    cluster secret default/korenet-secrets key ``sql-connection-string``.
    """
    env_value = try_sql_connection_string()
    if env_value:
        return env_value
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "default",
            "get",
            "secret",
            "korenet-secrets",
            "-o",
            "jsonpath={.data.sql-connection-string}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if not raw:
        raise RuntimeError(
            "FAIL-CLOSED: default/korenet-secrets has no sql-connection-string"
        )
    return base64.b64decode(raw).decode()


def table_batches(source: Path | None = None) -> list[str]:
    """Extract the six railsync.bank_* CREATE TABLE blocks from 010_consolidated.

    Fail-closed: raises unless every table in OBJECTS is found exactly once.
    """
    source = source or TABLE_MIGRATION
    text = source.read_text(encoding="utf-8-sig")
    found: dict[str, str] = {}
    for match in _TABLE_BLOCK.finditer(text):
        name = f"railsync.{match.group('name')}"
        if name in OBJECTS:
            if name in found:
                raise RuntimeError(f"FAIL-CLOSED: {name} defined twice in {source}")
            found[name] = match.group(0)
    missing = [obj for obj in OBJECTS if obj not in found]
    if missing:
        raise RuntimeError(f"FAIL-CLOSED: {source} does not define {missing}")
    return [SCHEMA_BATCH] + [found[obj] for obj in OBJECTS]


# --------------------------------------------------------------------------
# T-SQL translation of the retired PostgreSQL guard DDL. Every batch is
# idempotent (guarded by a catalog probe) and fail-closed: narrowing a column
# or adding a WITH CHECK constraint errors — and rolls the whole apply back —
# if existing data would violate it. Nothing is truncated or coerced.
# --------------------------------------------------------------------------


def _tbl(table: str) -> str:
    return f"[railsync].[{table}]"


def _narrow(table: str, column: str, sql_type: str) -> str:
    # nvarchar(max) cannot be an index/UNIQUE/FK key; narrow only from max.
    return (
        "IF EXISTS (SELECT 1 FROM sys.columns "
        f"WHERE object_id = OBJECT_ID(N'railsync.{table}') "
        f"AND name = N'{column}' AND max_length = -1)\n"
        f"    ALTER TABLE {_tbl(table)} ALTER COLUMN [{column}] {sql_type} NOT NULL;"
    )


def _default(table: str, column: str, expr: str) -> str:
    return (
        "IF NOT EXISTS (SELECT 1 FROM sys.default_constraints "
        f"WHERE parent_object_id = OBJECT_ID(N'railsync.{table}') "
        "AND parent_column_id = COLUMNPROPERTY("
        f"OBJECT_ID(N'railsync.{table}'), N'{column}', 'ColumnId'))\n"
        f"    ALTER TABLE {_tbl(table)} ADD CONSTRAINT [DF_{table}_{column}] "
        f"DEFAULT ({expr}) FOR [{column}];"
    )


def _constraint(table: str, name: str, kind: str, body: str) -> str:
    return (
        f"IF OBJECT_ID(N'railsync.{name}', '{kind}') IS NULL\n"
        f"    ALTER TABLE {_tbl(table)} WITH CHECK ADD CONSTRAINT [{name}] {body};"
    )


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"N'{v}'" for v in values)


def _index(table: str, name: str, body: str) -> str:
    return (
        "IF NOT EXISTS (SELECT 1 FROM sys.indexes "
        f"WHERE object_id = OBJECT_ID(N'railsync.{table}') AND name = N'{name}')\n"
        f"    {body};"
    )


READINESS_STATES = (
    "NOT_CONFIGURED",
    "CONFIGURED",
    "CREDENTIAL_PENDING",
    "ENDPOINT_PENDING",
    "NETWORK_BLOCKED",
    "AUTH_PENDING",
    "NODE_REACHABLE",
    "BANK_AGENT_REACHABLE",
    "VAULT_READY",
    "LEDGER_READY",
    "SERVICEBUS_READY",
    "SYNC_READY",
    "PRODUCTION_READY",
    "DEGRADED",
    "FAILED",
)
LEDGER_STATES = (
    "OBSERVED",
    "CANONICALIZED",
    "PUBLISHED",
    "SYNCED",
    "SYNC_FAILED",
    "DEAD_LETTERED",
)
VERDICTS = (
    "MATCHED",
    "MISSING",
    "DUPLICATE",
    "AMOUNT_MISMATCH",
    "CURRENCY_MISMATCH",
    "REFERENCE_MISMATCH",
    "STATE_MISMATCH",
    "TIMESTAMP_EXCEPTION",
    "UNRESOLVED",
)
SYNC_OUTCOMES = (
    "POSTED",
    "ALREADY_POSTED",
    "REJECTED",
    "RETRYABLE_FAILURE",
    "DEAD_LETTERED",
)
VAULT_PERMISSIONS = (
    "READ_LEDGER",
    "READ_BALANCE",
    "RECONCILE",
    "PUBLISH_LEDGER_EVENT",
    "REQUEST_POSTING",
    "REQUEST_SETTLEMENT",
)

# The OBSERVATION (what the bank said) — identical column list to the PG
# trigger. Only ledger_state, reconciliation_state, processing_attempts and
# servicebus_message_id (the derived projection) may move.
OBSERVATION_COLUMNS = (
    "shadow_id",
    "idempotency_key",
    "bank_id",
    "environment",
    "source_node_id",
    "destination_node_id",
    "bank_transaction_id",
    "uetr",
    "end_to_end_id",
    "account_id",
    "value_date",
    "amount",
    "currency",
    "direction",
    "event_timestamp",
    "received_timestamp",
    "raw_payload_sha256",
    "canonical_sha256",
    "canonical_payload",
    "correlation_id",
    "schema_version",
)

# THROW numbers raised by the append-only triggers (user range, >= 50000).
APPEND_ONLY_DELETE_ERROR = 51001
APPEND_ONLY_UPDATE_ERROR = 51002

_OBS = ", ".join(f"[{c}]" for c in OBSERVATION_COLUMNS)

# PG: CHECK (permissions <@ ARRAY[allow-list]) on a text[] column. Here the
# column is nvarchar(max) holding a JSON array of strings; CHECK constraints
# cannot contain subqueries, so the subset test lives in a scalar function.
PERMISSIONS_FUNCTION = (
    "IF OBJECT_ID(N'railsync.bank_vault_permissions_allowed', 'FN') IS NULL\n"
    "EXEC(N'CREATE FUNCTION [railsync].[bank_vault_permissions_allowed] "
    "(@permissions nvarchar(max))\n"
    "RETURNS bit\n"
    "AS\n"
    "BEGIN\n"
    "    IF @permissions IS NULL OR ISJSON(@permissions) = 0\n"
    "       OR LEFT(LTRIM(@permissions), 1) <> N''[''\n"
    "        RETURN 0;\n"
    "    IF EXISTS (SELECT 1 FROM OPENJSON(@permissions)\n"
    "               WHERE [type] <> 1 OR [value] NOT IN ("
    + ", ".join(f"N''{p}''" for p in VAULT_PERMISSIONS)
    + "))\n"
    "        RETURN 0;\n"
    "    RETURN 1;\n"
    "END');"
)

NO_DELETE_TRIGGER = f"""CREATE OR ALTER TRIGGER [railsync].[bank_shadow_ledger_no_delete]
ON [railsync].[bank_shadow_ledger]
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM deleted) RETURN;
    DECLARE @shadow_id nvarchar(36) = (
        SELECT TOP (1) CONVERT(nvarchar(36), [shadow_id]) FROM deleted ORDER BY [shadow_id]
    );
    DECLARE @msg nvarchar(2048) = CONCAT(
        N'railsync.bank_shadow_ledger is append-only; DELETE rejected on shadow_id ',
        @shadow_id
    );
    THROW {APPEND_ONLY_DELETE_ERROR}, @msg, 1;
END"""

IMMUTABLE_OBSERVATION_TRIGGER = f"""CREATE OR ALTER TRIGGER [railsync].[bank_shadow_ledger_immutable_observation]
ON [railsync].[bank_shadow_ledger]
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    -- EXCEPT treats NULLs as equal: the T-SQL form of ROW(...) IS DISTINCT FROM ROW(...).
    IF EXISTS (SELECT {_OBS} FROM inserted EXCEPT SELECT {_OBS} FROM deleted)
    BEGIN
        DECLARE @shadow_id nvarchar(36) = (
            SELECT TOP (1) CONVERT(nvarchar(36), [shadow_id]) FROM deleted ORDER BY [shadow_id]
        );
        DECLARE @msg nvarchar(2048) = CONCAT(
            N'railsync.bank_shadow_ledger observation columns are immutable (shadow_id ',
            @shadow_id,
            N')'
        );
        THROW {APPEND_ONLY_UPDATE_ERROR}, @msg, 1;
    END
END"""

NOW = "SYSUTCDATETIME()"

GUARD_BATCHES: tuple[str, ...] = (
    # Key-able column widths (nvarchar(max) cannot be indexed / referenced).
    _narrow("bank_shadow_ledger", "idempotency_key", "nvarchar(450)"),
    _narrow("bank_ledger_sync", "idempotency_key", "nvarchar(450)"),
    _narrow("bank_ledger_sync", "outcome", "nvarchar(32)"),
    _narrow("bank_node_readiness", "node_id", "nvarchar(450)"),
    _narrow("bank_vault_binding", "node_id", "nvarchar(450)"),
    _narrow("bank_vault_binding", "vault_id", "nvarchar(256)"),
    # Column defaults (PG DEFAULT clauses).
    _default("bank_agent_node", "capabilities", "N'[]'"),
    _default("bank_agent_node", "schema_versions", "N'[]'"),
    _default("bank_agent_node", "enabled", "CAST(0 AS bit)"),
    _default("bank_agent_node", "production_enabled", "CAST(0 AS bit)"),
    _default("bank_agent_node", "registered_at", NOW),
    _default("bank_node_readiness", "blocking_gaps", "N'[]'"),
    _default("bank_node_readiness", "evaluated_at", NOW),
    _default("bank_shadow_ledger", "received_timestamp", NOW),
    _default("bank_shadow_ledger", "ledger_state", "N'OBSERVED'"),
    _default("bank_shadow_ledger", "reconciliation_state", "N'UNRESOLVED'"),
    _default("bank_shadow_ledger", "processing_attempts", "0"),
    _default("bank_ledger_sync", "started_at", NOW),
    _default("bank_reconciliation", "evaluated_at", NOW),
    _default("bank_vault_binding", "reconciliation_policy", "N'{}'"),
    _default("bank_vault_binding", "granted_at", NOW),
    # CHECK constraints — the measured value is stored; no force path.
    _constraint(
        "bank_agent_node",
        "bank_agent_node_side_chk",
        "C",
        "CHECK ([node_side] IN (N'KORENET', N'BANK_FACING'))",
    ),
    _constraint(
        "bank_agent_node",
        "bank_agent_node_env_chk",
        "C",
        "CHECK ([environment] IN (N'production', N'qa', N'development'))",
    ),
    _constraint(
        "bank_node_readiness",
        "bank_node_readiness_state_chk",
        "C",
        f"CHECK ([state] IN ({_in(READINESS_STATES)}))",
    ),
    _constraint(
        "bank_shadow_ledger",
        "bank_shadow_ledger_direction_chk",
        "C",
        "CHECK ([direction] IN (N'DEBIT', N'CREDIT'))",
    ),
    _constraint(
        "bank_shadow_ledger",
        "bank_shadow_ledger_ledger_state_chk",
        "C",
        f"CHECK ([ledger_state] IN ({_in(LEDGER_STATES)}))",
    ),
    _constraint(
        "bank_shadow_ledger",
        "bank_shadow_ledger_recon_state_chk",
        "C",
        f"CHECK ([reconciliation_state] IN ({_in(VERDICTS)}))",
    ),
    _constraint(
        "bank_ledger_sync",
        "bank_ledger_sync_outcome_chk",
        "C",
        f"CHECK ([outcome] IN ({_in(SYNC_OUTCOMES)}))",
    ),
    _constraint(
        "bank_reconciliation",
        "bank_reconciliation_verdict_chk",
        "C",
        f"CHECK ([verdict] IN ({_in(VERDICTS)}))",
    ),
    PERMISSIONS_FUNCTION,
    _constraint(
        "bank_vault_binding",
        "bank_vault_binding_perm_chk",
        "C",
        "CHECK ([railsync].[bank_vault_permissions_allowed]([permissions]) = 1)",
    ),
    # UNIQUE: one row per observed bank event; one row per attempt.
    _constraint(
        "bank_shadow_ledger",
        "bank_shadow_ledger_idempotency_key_key",
        "UQ",
        "UNIQUE ([idempotency_key])",
    ),
    _constraint(
        "bank_ledger_sync",
        "bank_ledger_sync_attempt_uq",
        "UQ",
        "UNIQUE ([shadow_id], [attempt])",
    ),
    _constraint(
        "bank_vault_binding",
        "bank_vault_binding_active_uq",
        "UQ",
        "UNIQUE ([node_id], [vault_id], [currency])",
    ),
    # Foreign keys.
    _constraint(
        "bank_node_readiness",
        "bank_node_readiness_node_id_fkey",
        "F",
        "FOREIGN KEY ([node_id]) REFERENCES [railsync].[bank_agent_node] ([node_id])",
    ),
    _constraint(
        "bank_ledger_sync",
        "bank_ledger_sync_shadow_id_fkey",
        "F",
        "FOREIGN KEY ([shadow_id]) "
        "REFERENCES [railsync].[bank_shadow_ledger] ([shadow_id])",
    ),
    _constraint(
        "bank_reconciliation",
        "bank_reconciliation_shadow_id_fkey",
        "F",
        "FOREIGN KEY ([shadow_id]) "
        "REFERENCES [railsync].[bank_shadow_ledger] ([shadow_id])",
    ),
    _constraint(
        "bank_vault_binding",
        "bank_vault_binding_node_id_fkey",
        "F",
        "FOREIGN KEY ([node_id]) REFERENCES [railsync].[bank_agent_node] ([node_id])",
    ),
    # Indexes on key-able columns.
    _index(
        "bank_ledger_sync",
        "bank_ledger_sync_key_idx",
        "CREATE NONCLUSTERED INDEX [bank_ledger_sync_key_idx] "
        "ON [railsync].[bank_ledger_sync] ([idempotency_key])",
    ),
    # At most one successful posting per observed bank event — enforced by the
    # database independently of application logic.
    _index(
        "bank_ledger_sync",
        "bank_ledger_sync_single_posting_uq",
        "CREATE UNIQUE NONCLUSTERED INDEX [bank_ledger_sync_single_posting_uq] "
        "ON [railsync].[bank_ledger_sync] ([idempotency_key]) "
        "WHERE [outcome] = N'POSTED'",
    ),
    # Append-only guard on the shadow of the bank's book.
    NO_DELETE_TRIGGER,
    IMMUTABLE_OBSERVATION_TRIGGER,
)


def migration_batches() -> list[str]:
    return table_batches() + list(GUARD_BATCHES)


def inventory(cur) -> dict:
    out = {}
    for obj in OBJECTS:
        cur.execute(
            "SELECT CASE WHEN OBJECT_ID(?, 'U') IS NOT NULL THEN 1 ELSE 0 END",
            (obj,),
        )
        out[obj] = bool(cur.fetchone()[0])
    cur.execute(
        "SELECT name FROM sys.indexes "
        "WHERE object_id = OBJECT_ID(N'railsync.bank_ledger_sync') "
        "AND name = N'bank_ledger_sync_single_posting_uq'"
    )
    out["index:bank_ledger_sync_single_posting_uq"] = cur.fetchone() is not None
    cur.execute(
        "SELECT name FROM sys.triggers "
        "WHERE parent_id = OBJECT_ID(N'railsync.bank_shadow_ledger') AND name IN "
        "(N'bank_shadow_ledger_no_delete', "
        "N'bank_shadow_ledger_immutable_observation')"
    )
    out["triggers"] = sorted(r[0] for r in cur.fetchall())
    return out


def _connect(conn_string: str):
    return _sql_connect(conn_string, autocommit=False, database=DATABASE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not (args.apply or args.check):
        parser.error("specify --check or --apply")

    conn_string = connection_string()

    with _connect(conn_string) as conn, conn.cursor() as cur:
        before = inventory(cur)
    print("BEFORE:", json.dumps(before, indent=2))

    if args.check:
        return 0

    batches = migration_batches()  # fail-closed before touching the database
    with _connect(conn_string) as conn, conn.cursor() as cur:
        for batch in batches:
            cur.execute(batch)
        conn.commit()

    with _connect(conn_string) as conn, conn.cursor() as cur:
        after = inventory(cur)
    print("AFTER:", json.dumps(after, indent=2))

    missing = [k for k, v in after.items() if isinstance(v, bool) and not v]
    if missing:
        print(f"FAILED: objects still absent: {missing}", file=sys.stderr)
        return 1
    print("OK: bank-rail Agent.Node schema present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
