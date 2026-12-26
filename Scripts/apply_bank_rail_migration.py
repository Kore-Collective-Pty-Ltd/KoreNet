"""Apply the bank-rail Agent.Node migration to KoreNetProd (Azure SQL).

Structural and idempotent. Creates no rows, moves no data. Table DDL is
extracted verbatim from db/azure-sql/010_consolidated.sql so the script
applies the migration of record rather than a second copy of it. Guard
batches (constraints, indexes, foreign keys, triggers, permission allow-list)
carry the pg-era object names so live drift is reconciled to the same
contract the retired Postgres migration enforced.

Prints a before/after object inventory so the change is evidenced rather
than asserted. Never prints the connection string.

  python Scripts/apply_bank_rail_migration.py --check     # inspect only
  python Scripts/apply_bank_rail_migration.py --apply
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from pathlib import Path


def try_sql_connection_string(env: str | None = None) -> str:
    """Resolve a SQL Server connection string, "" when unresolvable.

    Lazy wrapper over Scripts/_sql_env.py so this module imports cleanly when
    loaded standalone (spec_from_file_location) without Scripts/ on sys.path.
    """
    from _sql_env import try_sql_connection_string as _try

    return _try(env)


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

SCHEMA_BATCH = (
    "IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='railsync') "
    "EXEC('CREATE SCHEMA [railsync]');"
)

# Observation columns carried by the retired append-only trigger. Projection
# columns (ledger_state, reconciliation_state, processing_attempts,
# servicebus_message_id) are deliberately absent -- they must remain movable.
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

APPEND_ONLY_DELETE_ERROR = 51001
APPEND_ONLY_UPDATE_ERROR = 51002

_OBS_COLS = ", ".join(f"i.[{c}]" for c in OBSERVATION_COLUMNS)
_OBS_COLS_D = ", ".join(f"d.[{c}]" for c in OBSERVATION_COLUMNS)

NO_DELETE_TRIGGER = f"""CREATE OR ALTER TRIGGER [railsync].[bank_shadow_ledger_no_delete]
ON [railsync].[bank_shadow_ledger]
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    THROW {APPEND_ONLY_DELETE_ERROR}, N'railsync.bank_shadow_ledger is append-only; DELETE rejected', 1;
END"""

IMMUTABLE_OBSERVATION_TRIGGER = f"""CREATE OR ALTER TRIGGER [railsync].[bank_shadow_ledger_immutable_observation]
ON [railsync].[bank_shadow_ledger]
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT {_OBS_COLS} FROM inserted i
        EXCEPT
        SELECT {_OBS_COLS_D} FROM deleted d
    )
    THROW {APPEND_ONLY_UPDATE_ERROR}, N'railsync.bank_shadow_ledger observation columns are immutable', 1;
END"""

VAULT_PERMISSIONS = (
    "READ_LEDGER",
    "READ_BALANCE",
    "RECONCILE",
    "PUBLISH_LEDGER_EVENT",
    "REQUEST_POSTING",
    "REQUEST_SETTLEMENT",
)

_PERM_LIST = ", ".join(f"N''{p}''" for p in VAULT_PERMISSIONS)

PERMISSIONS_FUNCTION = f"""IF OBJECT_ID(N'railsync.bank_vault_permissions_allowed', 'FN') IS NULL
EXEC(N'CREATE FUNCTION [railsync].[bank_vault_permissions_allowed](@permissions nvarchar(max))
RETURNS int AS
BEGIN
    IF ISJSON(@permissions) <> 1 RETURN 0;
    IF EXISTS (
        SELECT 1 FROM OPENJSON(@permissions) j
        WHERE j.value NOT IN ({_PERM_LIST})
    ) RETURN 0;
    RETURN 1;
END')"""


def _if_absent_constraint(name: str, ddl: str) -> str:
    return (
        f"IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'{name}')\n"
        f"  {ddl}"
    )


def _if_absent_index(name: str, table: str, ddl: str) -> str:
    return (
        f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'{table}') "
        f"AND name = N'{name}')\n  {ddl}"
    )


def _if_absent_fk(name: str, ddl: str) -> str:
    return (
        f"IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'{name}')\n"
        f"  {ddl}"
    )


GUARD_BATCHES = (
    # -- type narrowing must precede every key/index built on those columns --
    "IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'railsync.bank_shadow_ledger') "
    "AND name = 'idempotency_key' AND max_length <> 900)\n"
    "  ALTER TABLE [railsync].[bank_shadow_ledger] ALTER COLUMN [idempotency_key] nvarchar(450) NOT NULL;",
    "IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'railsync.bank_ledger_sync') "
    "AND name = 'outcome' AND max_length <> 64)\n"
    "  ALTER TABLE [railsync].[bank_ledger_sync] ALTER COLUMN [outcome] nvarchar(32) NOT NULL;",
    # -- scalar allow-list function (checked before the permission constraint) --
    PERMISSIONS_FUNCTION,
    # -- unique constraints --------------------------------------------------
    _if_absent_index(
        "bank_shadow_ledger_idempotency_key_key",
        "railsync.bank_shadow_ledger",
        "ALTER TABLE [railsync].[bank_shadow_ledger] ADD CONSTRAINT "
        "bank_shadow_ledger_idempotency_key_key UNIQUE ([idempotency_key]);",
    ),
    _if_absent_index(
        "bank_ledger_sync_attempt_uq",
        "railsync.bank_ledger_sync",
        "ALTER TABLE [railsync].[bank_ledger_sync] ADD CONSTRAINT "
        "bank_ledger_sync_attempt_uq UNIQUE ([shadow_id], [attempt]);",
    ),
    _if_absent_index(
        "bank_vault_binding_active_uq",
        "railsync.bank_vault_binding",
        "ALTER TABLE [railsync].[bank_vault_binding] ADD CONSTRAINT "
        "bank_vault_binding_active_uq UNIQUE ([node_id], [vault_id], [currency]);",
    ),
    _if_absent_index(
        "bank_ledger_sync_single_posting_uq",
        "railsync.bank_ledger_sync",
        "CREATE UNIQUE NONCLUSTERED INDEX [bank_ledger_sync_single_posting_uq] "
        "ON [railsync].[bank_ledger_sync] ([idempotency_key]) "
        "WHERE [outcome] = N'POSTED';",
    ),
    # -- check constraints ----------------------------------------------------
    _if_absent_constraint(
        "bank_shadow_ledger_direction_chk",
        "ALTER TABLE [railsync].[bank_shadow_ledger] ADD CONSTRAINT "
        "bank_shadow_ledger_direction_chk CHECK ([direction] IN (N'DEBIT', N'CREDIT'));",
    ),
    _if_absent_constraint(
        "bank_shadow_ledger_ledger_state_chk",
        "ALTER TABLE [railsync].[bank_shadow_ledger] ADD CONSTRAINT "
        "bank_shadow_ledger_ledger_state_chk CHECK ([ledger_state] IN "
        "(N'OBSERVED', N'CANONICALIZED', N'PUBLISHED', N'SYNCED', N'SYNC_FAILED', N'DEAD_LETTERED'));",
    ),
    _if_absent_constraint(
        "bank_shadow_ledger_recon_state_chk",
        "ALTER TABLE [railsync].[bank_shadow_ledger] ADD CONSTRAINT "
        "bank_shadow_ledger_recon_state_chk CHECK ([reconciliation_state] IN "
        "(N'MATCHED', N'MISSING', N'DUPLICATE', N'AMOUNT_MISMATCH', N'CURRENCY_MISMATCH', "
        "N'REFERENCE_MISMATCH', N'STATE_MISMATCH', N'TIMESTAMP_EXCEPTION', N'UNRESOLVED'));",
    ),
    _if_absent_constraint(
        "bank_node_readiness_state_chk",
        "ALTER TABLE [railsync].[bank_node_readiness] ADD CONSTRAINT "
        "bank_node_readiness_state_chk CHECK ([state] IN "
        "(N'NOT_CONFIGURED', N'CONFIGURED', N'CREDENTIAL_PENDING', N'ENDPOINT_PENDING', "
        "N'NETWORK_BLOCKED', N'AUTH_PENDING', N'NODE_REACHABLE', N'BANK_AGENT_REACHABLE', "
        "N'VAULT_READY', N'LEDGER_READY', N'SERVICEBUS_READY', N'SYNC_READY', "
        "N'PRODUCTION_READY', N'DEGRADED', N'FAILED'));",
    ),
    _if_absent_constraint(
        "bank_agent_node_side_chk",
        "ALTER TABLE [railsync].[bank_agent_node] ADD CONSTRAINT "
        "bank_agent_node_side_chk CHECK ([node_side] IN (N'KORENET', N'BANK_FACING'));",
    ),
    _if_absent_constraint(
        "bank_agent_node_env_chk",
        "ALTER TABLE [railsync].[bank_agent_node] ADD CONSTRAINT "
        "bank_agent_node_env_chk CHECK ([environment] IN (N'production', N'qa', N'development'));",
    ),
    _if_absent_constraint(
        "bank_ledger_sync_outcome_chk",
        "ALTER TABLE [railsync].[bank_ledger_sync] ADD CONSTRAINT "
        "bank_ledger_sync_outcome_chk CHECK ([outcome] IN "
        "(N'POSTED', N'ALREADY_POSTED', N'REJECTED', N'RETRYABLE_FAILURE', N'DEAD_LETTERED'));",
    ),
    _if_absent_constraint(
        "bank_reconciliation_verdict_chk",
        "ALTER TABLE [railsync].[bank_reconciliation] ADD CONSTRAINT "
        "bank_reconciliation_verdict_chk CHECK ([verdict] IN "
        "(N'MATCHED', N'MISSING', N'DUPLICATE', N'AMOUNT_MISMATCH', N'CURRENCY_MISMATCH', "
        "N'REFERENCE_MISMATCH', N'STATE_MISMATCH', N'TIMESTAMP_EXCEPTION', N'UNRESOLVED'));",
    ),
    _if_absent_constraint(
        "bank_vault_binding_perm_chk",
        "ALTER TABLE [railsync].[bank_vault_binding] ADD CONSTRAINT "
        "bank_vault_binding_perm_chk CHECK "
        "([railsync].[bank_vault_permissions_allowed]([permissions]) = 1);",
    ),
    # -- foreign keys ----------------------------------------------------------
    _if_absent_fk(
        "bank_node_readiness_node_id_fkey",
        "ALTER TABLE [railsync].[bank_node_readiness] ADD CONSTRAINT "
        "bank_node_readiness_node_id_fkey FOREIGN KEY ([node_id]) "
        "REFERENCES [railsync].[bank_agent_node] ([node_id]);",
    ),
    _if_absent_fk(
        "bank_ledger_sync_shadow_id_fkey",
        "ALTER TABLE [railsync].[bank_ledger_sync] ADD CONSTRAINT "
        "bank_ledger_sync_shadow_id_fkey FOREIGN KEY ([shadow_id]) "
        "REFERENCES [railsync].[bank_shadow_ledger] ([shadow_id]);",
    ),
    _if_absent_fk(
        "bank_reconciliation_shadow_id_fkey",
        "ALTER TABLE [railsync].[bank_reconciliation] ADD CONSTRAINT "
        "bank_reconciliation_shadow_id_fkey FOREIGN KEY ([shadow_id]) "
        "REFERENCES [railsync].[bank_shadow_ledger] ([shadow_id]);",
    ),
    _if_absent_fk(
        "bank_vault_binding_node_id_fkey",
        "ALTER TABLE [railsync].[bank_vault_binding] ADD CONSTRAINT "
        "bank_vault_binding_node_id_fkey FOREIGN KEY ([node_id]) "
        "REFERENCES [railsync].[bank_agent_node] ([node_id]);",
    ),
    # -- append-only triggers ----------------------------------------------------
    NO_DELETE_TRIGGER,
    IMMUTABLE_OBSERVATION_TRIGGER,
)


def _sql_connect(connstr, autocommit=False, database=None, **kwargs):
    from _sql_env import connect

    return connect(connstr, autocommit=autocommit, database=database, **kwargs)


def connection_string() -> str:
    env = (os.environ.get("KORENET_SQL_CONNECTION_STRING") or "").strip()
    if env:
        return env
    resolved = try_sql_connection_string()
    if resolved:
        return resolved
    raw = subprocess.run(
        [
            "kubectl",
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
    conn = base64.b64decode(raw).decode() if raw else ""
    if not conn:
        raise RuntimeError(
            "FAIL-CLOSED: no SQL connection string resolvable "
            "(env, config, or korenet-secrets/sql-connection-string)"
        )
    return conn


def table_batches(path: Path | None = None) -> list[str]:
    source = (path or TABLE_MIGRATION).read_text(encoding="utf-8-sig")
    batches = [SCHEMA_BATCH]
    for obj in OBJECTS:
        marker = f"IF OBJECT_ID(N'{obj}', 'U') IS NULL"
        start = source.find(marker)
        if start < 0:
            raise RuntimeError(
                f"FAIL-CLOSED: table block for {obj.split('.')[1]} "
                f"absent in {(path or TABLE_MIGRATION).name}"
            )
        end = source.find("\n);", start)
        if end < 0:
            raise RuntimeError(f"FAIL-CLOSED: unterminated CREATE TABLE for {obj}")
        block = source[start : end + 3].strip()
        schema, table = obj.split(".")
        if f"CREATE TABLE [{schema}].[{table}] (" not in block:
            raise RuntimeError(f"FAIL-CLOSED: malformed block for {obj}")
        batches.append(block)
    return batches


def migration_batches() -> list[str]:
    return table_batches() + list(GUARD_BATCHES)


def inventory(cur) -> dict:
    out = {}
    for obj in OBJECTS:
        cur.execute(
            "SELECT CASE WHEN OBJECT_ID(?, 'U') IS NULL THEN 0 ELSE 1 END", (obj,)
        )
        out[obj] = bool(cur.fetchone()[0])
    cur.execute(
        "SELECT name FROM sys.indexes WHERE object_id = OBJECT_ID('railsync.bank_ledger_sync') "
        "AND name = 'bank_ledger_sync_single_posting_uq'"
    )
    out["index:bank_ledger_sync_single_posting_uq"] = cur.fetchone() is not None
    cur.execute(
        "SELECT name FROM sys.triggers WHERE name IN "
        "('bank_shadow_ledger_no_delete','bank_shadow_ledger_immutable_observation')"
    )
    out["triggers"] = sorted(r[0] for r in cur.fetchall())
    return out


def _batches(sql: str):
    for chunk in re_split_go(sql):
        if chunk.strip():
            yield chunk


def re_split_go(sql: str):
    import re

    return re.split(r"(?im)^\s*GO\s*$", sql)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not (args.apply or args.check):
        parser.error("specify --check or --apply")

    conn_string = connection_string()

    with _sql_connect(conn_string, False, DATABASE) as conn, conn.cursor() as cur:
        before = inventory(cur)
    print("BEFORE:", json.dumps(before, indent=2))

    if args.check:
        return 0

    batches = migration_batches()
    with _sql_connect(conn_string, False, DATABASE) as conn, conn.cursor() as cur:
        for batch in batches:
            cur.execute(batch)

    with _sql_connect(conn_string, False, DATABASE) as conn, conn.cursor() as cur:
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
