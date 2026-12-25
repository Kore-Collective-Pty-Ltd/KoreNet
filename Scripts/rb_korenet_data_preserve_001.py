#!/usr/bin/env python3
"""Preserve chain-coupled KoreNet data sources before any KoreChain reset.

RB-KORENET-DATA-PRESERVE-001 — read-only export of every KoreNetProd record that
references chain 7777, contract addresses, transaction hashes, wallet pairings,
or evidence anchors, plus integrity digests of the high-volume vault/ledger
tables. Emits a hash-addressed evidence document under KORENET_EVIDENCE_DIR.

A KoreChain reset is a chain replacement: transaction hashes, block numbers and
contract addresses in the retiring history become unverifiable. This export is
the durable link between KoreNetProd records and that history, so it must run —
and its digest must be bound — before RB-KORECHAIN-GENESIS-RESET-001 proceeds.

Read-only against the database: SELECTs inside a read-only transaction that is
rolled back, never committed. The `execute` parameter controls whether the
evidence document is written.

Ported to Azure SQL in the PostgreSQL retirement (epic #7978): the pg estate's
korenet/korenet_crm databases are the [fabric]/[crm] schemas of KoreNetProd, so
a single connection now covers both. T-SQL has no regex operator, so the chain
signal scan reads marker columns and matches in Python — bytea values render in
the legacy \\x hex form so the signal semantics are identical to the pg era.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

DATABASE = "KoreNetProd"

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
# The pg-era scan used a case-insensitive regex operator; the port matches the
# same signal set in Python with identical case semantics.
_SCAN_SIGNAL = re.compile(r"(7777|korechain|kore_chain|0x[0-9a-f]{6,})", re.IGNORECASE)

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

# The whole CRM estate is in scope for preservation — every [crm] table exports
# in full except framework-internal migration bookkeeping. crm_payroll_employees
# carries the live employee field set; its column fingerprint is recorded so
# genesis can never proceed on a stale employee schema.
CRM_INTERNAL_TABLES = (
    "__ef_migrations_history",
    "persistence_schema_migrations",
    "crm_schema_migrations",
)
CRM_EMPLOYEE_TABLE = "crm_payroll_employees"


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


def digest_rows(rows) -> str:
    return hashlib.sha256(canonical(rows)).hexdigest()


def _as_text(value) -> str:
    """Render a column value as scan text, preserving pg-era semantics.

    bytea appears in the legacy \\x hex form; decimals ride through str() so
    '7777.00' still carries the chain-id signal exactly as the pg text cast did.
    """
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "\\x" + bytes(value).hex()
    return str(value)


def _connection_string() -> str:
    raw = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if not raw:
        import _sql_env

        raw = _sql_env.try_sql_connection_string()
    if not raw:
        fail("no Azure SQL connection string in environment")
    lowered = raw.lower()
    if lowered.startswith(("postgres://", "postgresql://")) or "host=" in lowered:
        fail(
            "PostgreSQL is retired — refusing pg-style connection input; "
            "provide an Azure SQL connstring (Server=...;Database=...)"
        )
    return raw


def connect_sql(raw: str):
    import _sql_env

    return _sql_env.connect(raw)


def _rows_as_dicts(cursor) -> list[dict]:
    columns = [d[0] for d in cursor.description or []]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def resolve_table(cursor, name: str) -> list[str]:
    """Schemas in which the table exists, as display-qualified '"schema"."name"' keys."""
    cursor.execute(
        "SELECT TABLE_SCHEMA FROM INFORMATION_SCHEMA.TABLES "
        "WHERE TABLE_NAME = ? AND TABLE_SCHEMA <> ? ORDER BY TABLE_SCHEMA",
        (name, "sys"),
    )
    return [f'"{row[0]}"."{name}"' for row in cursor.fetchall()]


def _sql_name(qualified: str) -> str:
    schema, table = qualified.strip('"').split('"."')
    return f"[{schema}].[{table}]"


def _read_table(cursor, qualified: str) -> list[dict]:
    cursor.execute(f"SELECT * FROM {_sql_name(qualified)} t")
    return _rows_as_dicts(cursor)


def scan_table(cursor, qualified: str):
    rows = _read_table(cursor, qualified)
    markers = sorted({col for row in rows for col in row if _MARKER_COLUMN.search(col)})
    if not markers:
        return {"status": "NO_CHAIN_COLUMNS", "rows": []}
    matched = [
        row
        for row in rows
        if any(_SCAN_SIGNAL.search(_as_text(row.get(col))) for col in markers)
    ]
    return {
        "status": "EXPORTED",
        "markerColumns": markers,
        "rowCount": len(matched),
        "rowsSha256": digest_rows(matched),
        "rows": matched,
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
            "Pre-reset preservation of every KoreNetProd record carrying "
            "KoreChain-coupled references, plus integrity digests of "
            "authoritative vault/ledger tables"
        ),
        "fullExports": {},
        "chainCoupledExports": {},
        "integrityDigests": {},
        "crmExports": {},
        "crmEmployeeSnapshot": {},
    }

    connection = connect_sql(_connection_string())
    try:
        connection.set_session(readonly=True)
        cursor = connection.cursor()

        # Fail closed unless both estate schemas are present — a partial export
        # that silently misses the CRM estate is worse than no export.
        for schema in ("fabric", "crm"):
            cursor.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = ?",
                (schema,),
            )
            if not cursor.fetchone()[0]:
                fail(
                    f"[{schema}] schema absent on Azure SQL — refusing partial preservation"
                )

        for name in FULL_EXPORT_TABLES:
            found = resolve_table(cursor, name)
            if not found:
                document["fullExports"][name] = {"status": "ABSENT"}
                continue
            for qualified in found:
                rows = _read_table(cursor, qualified)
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
                rows = _read_table(cursor, qualified)
                document["integrityDigests"][qualified] = {
                    "rowCount": len(rows),
                    "rowsSha256": digest_rows(rows),
                }

        cursor.execute(
            "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA = ? AND TABLE_NAME NOT IN "
            "(SELECT [value] FROM OPENJSON(?)) ORDER BY TABLE_NAME",
            ("crm", json.dumps(list(CRM_INTERNAL_TABLES))),
        )
        crm_tables = [row[0] for row in cursor.fetchall()]
        for name in crm_tables:
            qualified = f'"crm"."{name}"'
            rows = _read_table(cursor, qualified)
            document["crmExports"][qualified] = {
                "rowCount": len(rows),
                "rowsSha256": digest_rows(rows),
                "rows": rows,
            }
        cursor.execute(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
            ("crm", CRM_EMPLOYEE_TABLE),
        )
        employee_columns = [row[0] for row in cursor.fetchall()]
        employee_export = document["crmExports"].get(
            f'"crm"."{CRM_EMPLOYEE_TABLE}"', {}
        )
        document["crmEmployeeSnapshot"] = {
            "table": CRM_EMPLOYEE_TABLE,
            "rowCount": employee_export.get("rowCount", 0),
            "columnCount": len(employee_columns),
            "columnsSha256": digest_rows(employee_columns),
            "columns": employee_columns,
        }

        # read-only export: the transaction is always rolled back, never committed.
        connection.rollback()
    except SystemExit:
        connection.rollback()
        raise
    finally:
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
        "crmEmployeeColumns": document["crmEmployeeSnapshot"].get("columnCount", 0),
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
