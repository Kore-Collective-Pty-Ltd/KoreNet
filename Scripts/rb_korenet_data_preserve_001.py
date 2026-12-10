#!/usr/bin/env python3
"""Preserve chain-coupled KoreNet data sources before any KoreChain reset.

RB-KORENET-DATA-PRESERVE-001 — read-only export of every Azure SQL record that
references chain 7777, contract addresses, transaction hashes, wallet pairings,
or evidence anchors, plus integrity digests of the high-volume vault/ledger
tables. Emits a hash-addressed evidence document under KORENET_EVIDENCE_DIR.

A KoreChain reset is a chain replacement: transaction hashes, block numbers and
contract addresses in the retiring history become unverifiable. This export is
the durable link between database records and that history, so it must run —
and its digest must be bound — before RB-KORECHAIN-GENESIS-RESET-001 proceeds.

Read-only against the database: SELECTs only, and the transaction is rolled
back, never committed. The `execute` parameter controls whether the evidence
document is written.

Persistence: Azure SQL (KoreNetProd) through Scripts/_sql_env.py. PostgreSQL is
retired (epic #7978). The former korenet_crm database is the [crm] schema of
KoreNetProd; every other schema stands in for the former korenet_fabric
database. Rows are captured as column -> value mappings (the PostgreSQL
row_to_json rendering cannot be reproduced on Azure SQL), so digests from a
PostgreSQL-era run are not comparable with digests from this run.
"""
import hashlib
import json
import os
import re
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RUNBOOK_ID = "RB-KORENET-DATA-PRESERVE-001"
REQUESTED_ACTION = "PRESERVE_KORENET_DATA_SOURCES"
DISABLE_ENV = "RUNBOOK_DISABLE_KORENET_DATA_PRESERVE"

# Columns whose name suggests the row may carry chain-coupled data. Tables in
# CHAIN_SCAN_TABLES are scanned for these columns; rows whose marker columns
# contain a chain signal are exported in full.
_MARKER_COLUMN = re.compile(
    r"(chain|contract|_tx_|txhash|transaction|block|anchor|wallet|address|"
    r"receipt|nonce|bridge|oracle|hash|token)",
    re.IGNORECASE,
)
_CHAIN_SIGNAL = re.compile(r"(7777|korechain|kore_chain|0x[0-9a-fA-F]{6,})")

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

# korenet_crm was a SEPARATE PostgreSQL database; on Azure SQL it is the [crm]
# schema of KoreNetProd. The whole CRM estate is in scope for preservation -
# every [crm] table exports in full except framework-internal migration
# bookkeeping. crm_payroll_employees carries the
# live employee field set; its column fingerprint is recorded so genesis can
# never proceed on a stale employee schema.
CRM_INTERNAL_TABLES = (
    "__ef_migrations_history",
    "persistence_schema_migrations",
    "crm_schema_migrations",
)
CRM_EMPLOYEE_TABLE = "crm_payroll_employees"

# Azure SQL (PostgreSQL is retired). The database is pinned so a connection
# string naming any other catalogue cannot silently redirect the export.
DATABASE = "KoreNetProd"
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
CRM_SCHEMA = "crm"
# PostgreSQL identifier matching is case-exact; the Azure SQL default
# collation is not. A binary collation keeps table resolution exact.
_BIN = "COLLATE Latin1_General_100_BIN2"
# Same pattern the PostgreSQL scan applied with `~*` (case-insensitive).
_SCAN_SIGNAL = re.compile(r"(7777|korechain|0x[0-9a-f]{6,})", re.IGNORECASE)


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode(
        "utf-8"
    )


def digest_rows(rows) -> str:
    return hashlib.sha256(canonical(rows)).hexdigest()


def _connection_string() -> str:
    """Resolve the Azure SQL connection string, fail closed. Never printed."""
    from _sql_env import try_sql_connection_string

    raw = try_sql_connection_string(SQL_ENV_VAR)
    if not raw:
        fail(f"{SQL_ENV_VAR} is not configured")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw):
        fail(
            "resolved connection string is not an Azure SQL connection string; "
            "PostgreSQL is retired"
        )
    return raw


def connect_sql(raw: str):
    """Open an Azure SQL connection for read-only use (always rolled back)."""
    from _sql_env import connect

    return connect(raw, autocommit=False, timeout=30, database=DATABASE)


def _col0(row):
    return next(iter(row.values())) if isinstance(row, dict) else row[0]


def _label(schema: str, table: str) -> str:
    return f'"{schema}"."{table}"'


def _split(qualified: str) -> tuple[str, str]:
    schema, table = qualified.strip('"').split('"."')
    return schema, table


def _bracket(qualified: str) -> str:
    schema, table = _split(qualified)
    return "[{}].[{}]".format(schema.replace("]", "]]"), table.replace("]", "]]"))


def fetch_rows(cursor, qualified: str) -> list:
    """Every row of a table as a column -> value mapping."""
    cursor.execute(f"SELECT * FROM {_bracket(qualified)}")
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def resolve_table(cursor, name: str):
    """Former korenet_fabric tables: every schema except [crm]."""
    cursor.execute(
        "SELECT TABLE_SCHEMA FROM INFORMATION_SCHEMA.TABLES "
        f"WHERE TABLE_NAME {_BIN} = ? AND TABLE_SCHEMA <> ? "
        "ORDER BY TABLE_SCHEMA",
        (name, CRM_SCHEMA),
    )
    schemas = [_col0(row) for row in cursor.fetchall()]
    return [_label(schema, name) for schema in schemas]


def marker_columns(cursor, qualified: str) -> list[str]:
    schema, table = _split(qualified)
    cursor.execute(
        "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
        f"WHERE TABLE_SCHEMA {_BIN} = ? AND TABLE_NAME {_BIN} = ?",
        (schema, table),
    )
    return [_col0(row) for row in cursor.fetchall() if _MARKER_COLUMN.search(_col0(row))]


def _as_text(value) -> str:
    """Text the chain-signal pattern is applied to (bytea rendered as hex,
    matching PostgreSQL's CAST(bytea AS text))."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "\\x" + bytes(value).hex()
    return str(value)


def scan_table(cursor, qualified: str):
    markers = marker_columns(cursor, qualified)
    if not markers:
        return {"status": "NO_CHAIN_COLUMNS", "rows": []}
    # T-SQL has no regular expressions: read the table and apply the exact
    # PostgreSQL predicate (any marker column matching the signal) in Python.
    rows = [
        row
        for row in fetch_rows(cursor, qualified)
        if any(
            row.get(col) is not None and _SCAN_SIGNAL.search(_as_text(row[col]))
            for col in markers
        )
    ]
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

    # One Azure SQL authority holds both estates; the [crm] schema must be
    # present or the CRM estate cannot be preserved (fail closed below).
    raw_connection = _connection_string()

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
    connection.set_session(readonly=True)
    try:
        with closing(connection.cursor()) as cursor:
            for name in FULL_EXPORT_TABLES:
                found = resolve_table(cursor, name)
                if not found:
                    document["fullExports"][name] = {"status": "ABSENT"}
                    continue
                for qualified in found:
                    rows = fetch_rows(cursor, qualified)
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
                    rows = fetch_rows(cursor, qualified)
                    document["integrityDigests"][qualified] = {
                        "rowCount": len(rows),
                        "rowsSha256": digest_rows(rows),
                    }

            cursor.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA "
                f"WHERE SCHEMA_NAME {_BIN} = ?",
                (CRM_SCHEMA,),
            )
            if not _col0(cursor.fetchone()):
                fail(
                    f"[{CRM_SCHEMA}] schema not found - korenet_crm estate must be "
                    "preserved too"
                )
            cursor.execute(
                "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                f"WHERE TABLE_SCHEMA {_BIN} = ? "
                "AND TABLE_NAME NOT IN (SELECT [value] FROM OPENJSON(?)) "
                "ORDER BY TABLE_NAME",
                (CRM_SCHEMA, json.dumps(list(CRM_INTERNAL_TABLES))),
            )
            crm_tables = [_col0(row) for row in cursor.fetchall()]
            for name in crm_tables:
                qualified = _label(CRM_SCHEMA, name)
                rows = fetch_rows(cursor, qualified)
                document["crmExports"][qualified] = {
                    "rowCount": len(rows),
                    "rowsSha256": digest_rows(rows),
                    "rows": rows,
                }
            cursor.execute(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                f"WHERE TABLE_SCHEMA {_BIN} = ? AND TABLE_NAME {_BIN} = ? "
                "ORDER BY ORDINAL_POSITION",
                (CRM_SCHEMA, CRM_EMPLOYEE_TABLE),
            )
            employee_columns = [_col0(row) for row in cursor.fetchall()]
            employee_export = document["crmExports"].get(
                _label(CRM_SCHEMA, CRM_EMPLOYEE_TABLE), {}
            )
            document["crmEmployeeSnapshot"] = {
                "table": CRM_EMPLOYEE_TABLE,
                "rowCount": employee_export.get("rowCount", 0),
                "columnCount": len(employee_columns),
                "columnsSha256": digest_rows(employee_columns),
                "columns": employee_columns,
            }
    finally:
        # Read-only by construction: never commit.
        connection.rollback()
        connection.close()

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
