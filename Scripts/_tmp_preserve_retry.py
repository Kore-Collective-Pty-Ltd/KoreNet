#!/usr/bin/env python3
"""Preserve chain-coupled KoreNet data sources before any KoreChain reset.

RB-KORENET-DATA-PRESERVE-001 — read-only export of every Azure SQL record that
references chain 7777, contract addresses, transaction hashes, wallet pairings,
or evidence anchors, plus integrity digests of the high-volume vault/ledger
tables. Emits a hash-addressed evidence document under KORENET_EVIDENCE_DIR.

A KoreChain reset is a chain replacement: transaction hashes, block numbers and
contract addresses in the retiring history become unverifiable. This export is
the durable link between the database records and that history, so it must run —
and its digest must be bound — before RB-KORECHAIN-GENESIS-RESET-001 proceeds.

Read-only against the database: SELECTs only, in autocommit mode. The
`execute` parameter controls whether the evidence document is written.

PostgreSQL is retired: every former logical database is a schema inside the
consolidated KoreNetProd Azure SQL database (the CRM estate lives in the
``crm`` schema), so a single connection string serves both the main export
and the CRM export.
"""
import hashlib
import json
import os
import re
import sys
import time as _time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
    resolve_sql_connection_string,
)

RUNBOOK_ID = "RB-KORENET-DATA-PRESERVE-001"
REQUESTED_ACTION = "PRESERVE_KORENET_DATA_SOURCES"
DISABLE_ENV = "RUNBOOK_DISABLE_KORENET_DATA_PRESERVE"

# Schema holding the CRM estate on the consolidated database.
CRM_SCHEMA = "crm"

# Columns whose name suggests the row may carry chain-coupled data. Tables in
# CHAIN_SCAN_TABLES are scanned for these columns; rows whose marker columns
# contain a chain signal are exported in full.
_MARKER_COLUMN = re.compile(
    r"(chain|contract|_tx_|txhash|transaction|block|anchor|wallet|address|"
    r"receipt|nonce|bridge|oracle|hash|token)",
    re.IGNORECASE,
)

# T-SQL approximation of the PostgreSQL '~*' chain signal:
#   7777 | korechain | kore_chain | 0x<6+ hex chars>
_HEX6 = "[0-9a-fA-F]" * 6
_HEX_PREFIX_RE = "%0x" + _HEX6 + "%"

# Small provisioning/finalisation tables exported in full so the September
# genesis run survives a chain replacement with its full context.
FULL_EXPORT_TABLES = (
    "account_records",
    "corridor_records",
    "institution_records",
    "treasury_profiles",
    "liquidity_routes",
    "signatory_records",
    "vault_hydration_events",
    "vault_records",
    "genesis_runs",
    "genesis_section_results",
    "genesis_anchors",
    "evidence_bundles",
    "forensic_events",
)

# Tables scanned for chain-coupled columns and exported row-by-row on signal.
CHAIN_SCAN_TABLES = (
    "instrument_registry",
    "bond_records",
    "bond_issuances",
    "kore_asset_full",
    "kore_network_full",
    "crypto_wallets",
    "crypto_transactions",
    "CardTransactions",
)

# High-volume authoritative tables: integrity digest only (row count +
# canonical sha256 over all rows). Rows themselves are not exported.
DIGEST_TABLES = (
    "Vaults",
    "ShadowLedgerEntries",
    "ledger_accounts",
)

# The whole CRM estate is in scope for preservation - every ``crm``-schema
# table exports in full except framework-internal migration bookkeeping.
# crm_payroll_employees carries the live employee field set; its column
# fingerprint is recorded so genesis can never proceed on a stale employee
# schema.
CRM_INTERNAL_TABLES = (
    "__ef_migrations_history",
    "persistence_schema_migrations",
    "crm_schema_migrations",
)
CRM_EMPLOYEE_TABLE = "crm_payroll_employees"

# Retryable SQL Server errors: deadlock victim (1205) and the ODBC SQLSTATE
# (40001) it surfaces through pyodbc.
_RETRYABLE_SQLSTATES = frozenset({"40001", "1205"})


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode(
        "utf-8"
    )


def digest_rows(rows) -> str:
    return hashlib.sha256(canonical(rows)).hexdigest()


def _is_deadlock(exc: Exception) -> bool:
    sqlstate = str(exc.args[0]) if getattr(exc, "args", None) else ""
    return sqlstate in _RETRYABLE_SQLSTATES or "deadlock" in str(exc).lower()


def connect_sql(raw: str):
    return pyodbc_connect(raw)


def _col0(row):
    return next(iter(row.values())) if isinstance(row, dict) else row[0]


def _fetch_dicts(cursor) -> list:
    """pyodbc equivalent of the former RealDictCursor fetches."""
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def resolve_table(cursor, name: str):
    """Return all schema-qualified ``[schema].[name]`` hits across user schemas."""
    cursor.execute(
        "SELECT s.name FROM sys.tables t "
        "JOIN sys.schemas s ON s.schema_id = t.schema_id "
        "WHERE t.name = ? ORDER BY s.name",
        (name,),
    )
    schemas = [_col0(row) for row in cursor.fetchall()]
    return [f"[{schema}].[{name}]" for schema in schemas]


def _split_qualified(qualified: str) -> tuple:
    schema, table = qualified.strip("[]").split("].[")
    return schema.strip("[]"), table.strip("[]")


def marker_columns(cursor, qualified: str) -> list[str]:
    schema, table = _split_qualified(qualified)
    cursor.execute(
        "SELECT c.name FROM sys.columns c "
        "JOIN sys.tables t ON t.object_id = c.object_id "
        "JOIN sys.schemas s ON s.schema_id = t.schema_id "
        "WHERE s.name = ? AND t.name = ?",
        (schema, table),
    )
    return [_col0(row) for row in cursor.fetchall() if _MARKER_COLUMN.search(_col0(row))]


def _chain_predicate(col: str) -> str:
    casted = f"CAST([{col}] AS NVARCHAR(MAX))"
    return (
        f"{casted} LIKE '%7777%' OR {casted} LIKE '%korechain%' "
        f"OR {casted} LIKE '%kore[_]chain%' OR PATINDEX('{_HEX_PREFIX_RE}', {casted}) > 0"
    )


def scan_table(cursor, qualified: str):
    markers = marker_columns(cursor, qualified)
    if not markers:
        return {"status": "NO_CHAIN_COLUMNS", "rows": []}
    predicates = " OR ".join(_chain_predicate(col) for col in markers)
    cursor.execute(f"SELECT * FROM {qualified} t WHERE {predicates}")
    rows = _fetch_dicts(cursor)
    return {
        "status": "EXPORTED",
        "markerColumns": sorted(markers),
        "rowCount": len(rows),
        "rowsSha256": digest_rows(rows),
        "rows": rows,
    }


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    raw_connection = resolve_sql_connection_string().strip()
    if not raw_connection:
        fail(
            "No SQL connection string is configured (set "
            "KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING)"
        )
    # The CRM estate is a schema inside the same consolidated database now;
    # a dedicated override stays available for split-database deployments.
    crm_connection = (
        os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
        or raw_connection
    )

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    execute = parameters.get("execute") is True
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )

    document = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "correlationId": correlation_id,
        "capturedAt": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Pre-reset preservation of every Azure SQL record carrying "
            "KoreChain-coupled references, plus integrity digests of "
            "authoritative vault/ledger tables"
        ),
        "fullExports": {},
        "chainCoupledExports": {},
        "integrityDigests": {},
        "crmExports": {},
        "crmEmployeeSnapshot": {},
    }

    connection = connect_sql(raw_connection)
    try:
        connection.autocommit = True
        cursor = connection.cursor()
        try:
            for name in FULL_EXPORT_TABLES:
                found = resolve_table(cursor, name)
                if not found:
                    document["fullExports"][name] = {"status": "ABSENT"}
                    continue
                for qualified in found:
                    cursor.execute(f"SELECT * FROM {qualified} t")
                    rows = _fetch_dicts(cursor)
                    document["fullExports"][qualified] = {
                        "rowCount": len(rows),
                        "rowsSha256": digest_rows(rows),
                        "rows": rows,
                    }

            for name in CHAIN_SCAN_TABLES:
                found = resolve_table(cursor, name)
                if not found:
                    document["chainCoupledExports"][name] = {"status": "ABSENT"}
                    continue
                for qualified in found:
                    document["chainCoupledExports"][qualified] = scan_table(
                        cursor, qualified
                    )

            for name in DIGEST_TABLES:
                found = resolve_table(cursor, name)
                if not found:
                    document["integrityDigests"][name] = {"status": "ABSENT"}
                    continue
                for qualified in found:
                    cursor.execute(f"SELECT * FROM {qualified} t")
                    rows = _fetch_dicts(cursor)
                    document["integrityDigests"][qualified] = {
                        "rowCount": len(rows),
                        "rowsSha256": digest_rows(rows),
                    }
        finally:
            cursor.close()
    finally:
        connection.close()

    # A live migrator periodically takes schema-modification locks on crm_*
    # tables; a snapshot export can deadlock against it. Retry the whole CRM
    # export on deadlock (SQLSTATE 40001 / error 1205) — a short ALTER window
    # eventually leaves a gap.
    crm_done = False
    for crm_attempt in range(1, 60):
        connection = None
        try:
            connection = connect_sql(crm_connection)
            connection.autocommit = True
            cursor = connection.cursor()
            try:
                placeholders = ", ".join("?" for _ in CRM_INTERNAL_TABLES)
                cursor.execute(
                    "SELECT t.name FROM sys.tables t "
                    "JOIN sys.schemas s ON s.schema_id = t.schema_id "
                    f"WHERE s.name = '{CRM_SCHEMA}' "
                    f"AND t.name NOT IN ({placeholders}) ORDER BY t.name",
                    tuple(CRM_INTERNAL_TABLES),
                )
                crm_tables = [_col0(row) for row in cursor.fetchall()]
                for name in crm_tables:
                    qualified = f"{CRM_SCHEMA}.{name}"
                    cursor.execute(f"SELECT * FROM [{CRM_SCHEMA}].[{name}] t")
                    rows = _fetch_dicts(cursor)
                    document["crmExports"][qualified] = {
                        "rowCount": len(rows),
                        "rowsSha256": digest_rows(rows),
                        "rows": rows,
                    }
                cursor.execute(
                    "SELECT c.name FROM sys.columns c "
                    "JOIN sys.tables t ON t.object_id = c.object_id "
                    "JOIN sys.schemas s ON s.schema_id = t.schema_id "
                    f"WHERE s.name = '{CRM_SCHEMA}' AND t.name = ? "
                    "ORDER BY c.column_id",
                    (CRM_EMPLOYEE_TABLE,),
                )
                employee_columns = [_col0(row) for row in cursor.fetchall()]
                employee_export = document["crmExports"].get(
                    f"{CRM_SCHEMA}.{CRM_EMPLOYEE_TABLE}", {}
                )
                document["crmEmployeeSnapshot"] = {
                    "table": CRM_EMPLOYEE_TABLE,
                    "rowCount": employee_export.get("rowCount", 0),
                    "columnCount": len(employee_columns),
                    "columnsSha256": digest_rows(employee_columns),
                    "columns": employee_columns,
                }
            finally:
                cursor.close()
            crm_done = True
            break
        except Exception as exc:  # noqa: BLE001 - classify then retry/fail
            if _is_deadlock(exc) and crm_attempt < 7:
                _time.sleep(min(2 ** min(crm_attempt, 4), 15))
                continue
            raise
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:  # noqa: BLE001 - best-effort close
                    pass
    if not crm_done:
        fail("crm export exhausted retries against deadlock")

    digest = hashlib.sha256(canonical(document)).hexdigest()
    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "documentSha256": digest,
        "tablesExported": len(document["fullExports"])
        + len(document["chainCoupledExports"])
        + len(document["crmExports"]),
        "digestsCaptured": len(document["integrityDigests"]),
        "crmTablesExported": len(document["crmExports"]),
        "crmEmployeeRows": document["crmEmployeeSnapshot"].get("rowCount", 0),
        "crmEmployeeColumns": document["crmEmployeeSnapshot"].get(
            "columnCount", 0
        ),
        "mode": "EXECUTED" if execute else "DRY_RUN",
    }
    if not execute:
        summary["note"] = "execute=true writes the evidence document"
        print(json.dumps(summary, sort_keys=True))
        return

    target_dir = Path(evidence_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"korenet-data-preserve-{digest[:16]}.json"
    target.write_text(
        json.dumps(document, sort_keys=True, default=str, allow_nan=False, indent=2),
        encoding="utf-8",
    )
    summary["evidenceFile"] = str(target)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
