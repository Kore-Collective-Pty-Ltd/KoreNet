#!/usr/bin/env python3
"""Preserve chain-coupled KoreNet data sources before any KoreChain reset.

RB-KORENET-DATA-PRESERVE-001 — read-only export of every Postgres record that
references chain 7777, contract addresses, transaction hashes, wallet pairings,
or evidence anchors, plus integrity digests of the high-volume vault/ledger
tables. Emits a hash-addressed evidence document under KORENET_EVIDENCE_DIR.

A KoreChain reset is a chain replacement: transaction hashes, block numbers and
contract addresses in the retiring history become unverifiable. This export is
the durable link between Postgres records and that history, so it must run —
and its digest must be bound — before RB-KORECHAIN-GENESIS-RESET-001 proceeds.

Read-only against the database: SELECTs inside a read-only transaction. The
`execute` parameter controls whether the evidence document is written.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
import psycopg2.extras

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

# korenet_crm is a SEPARATE database (same server). The whole CRM estate is
# in scope for preservation - every public table exports in full except
# framework-internal migration bookkeeping. crm_payroll_employees carries the
# live employee field set; its column fingerprint is recorded so genesis can
# never proceed on a stale employee schema.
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
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode(
        "utf-8"
    )


def digest_rows(rows) -> str:
    return hashlib.sha256(canonical(rows)).hexdigest()


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    values = {}
    for item in raw.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip().lower().replace(" ", "")] = value.strip()
    params = {
        "host": values.get("host") or values.get("server"),
        "port": values.get("port", "5432"),
        "dbname": values.get("database"),
        "user": values.get("username") or values.get("userid") or values.get("user"),
        "password": values.get("password"),
        "sslmode": "require",
    }
    parsed = {key: value for key, value in params.items() if value}
    if not all(parsed.get(key) for key in ("host", "dbname", "user")):
        fail("connection string is missing host, database, or user")
    return psycopg2.connect(**parsed)


def _col0(row):
    return next(iter(row.values())) if isinstance(row, dict) else row[0]


def resolve_table(cursor, name: str):
    cursor.execute(
        "SELECT table_schema FROM information_schema.tables "
        "WHERE table_name = %s AND table_schema NOT IN ('pg_catalog', 'information_schema') "
        "ORDER BY table_schema",
        (name,),
    )
    schemas = [_col0(row) for row in cursor.fetchall()]
    return [f'"{schema}"."{name}"' for schema in schemas]


def marker_columns(cursor, qualified: str) -> list[str]:
    schema, table = qualified.strip('"').split('"."')
    cursor.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = %s",
        (schema, table.strip('"'),),
    )
    return [_col0(row) for row in cursor.fetchall() if _MARKER_COLUMN.search(_col0(row))]


def scan_table(cursor, qualified: str):
    markers = marker_columns(cursor, qualified)
    if not markers:
        return {"status": "NO_CHAIN_COLUMNS", "rows": []}
    predicates = " OR ".join(
        f"CAST(\"{col}\" AS text) ~* '(7777|korechain|0x[0-9a-f]{{6,}})'"
        for col in markers
    )
    cursor.execute(
        f"SELECT row_to_json(t) FROM {qualified} t WHERE {predicates}"
    )
    rows = [_col0(row) for row in cursor.fetchall()]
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

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")
    crm_connection = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "").strip()
    if not crm_connection:
        fail("KORENET_CRM_PG_CONNECTION_STRING is not configured - korenet_crm estate must be preserved too")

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
            "Pre-reset preservation of every Postgres record carrying "
            "KoreChain-coupled references, plus integrity digests of "
            "authoritative vault/ledger tables"
        ),
        "fullExports": {},
        "chainCoupledExports": {},
        "integrityDigests": {},
        "crmExports": {},
        "crmEmployeeSnapshot": {},
    }

    with connect_postgres(raw_connection) as connection:
        connection.set_session(readonly=True)
        with connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            for name in FULL_EXPORT_TABLES:
                found = resolve_table(cursor, name)
                if not found:
                    document["fullExports"][name] = {"status": "ABSENT"}
                    continue
                for qualified in found:
                    cursor.execute(f"SELECT row_to_json(t) FROM {qualified} t")
                    rows = [_col0(row) for row in cursor.fetchall()]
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
                    cursor.execute(f"SELECT row_to_json(t) FROM {qualified} t")
                    rows = [_col0(row) for row in cursor.fetchall()]
                    document["integrityDigests"][qualified] = {
                        "rowCount": len(rows),
                        "rowsSha256": digest_rows(rows),
                    }

    # A live migrator periodically takes AccessExclusiveLock on crm_* tables;
    # the single readonly txn deadlocks against it. Retry the whole CRM export
    # (pgcode 40P01) — a short ALTER window eventually leaves a gap.
    crm_done = False
    for crm_attempt in range(1, 60):
        try:
            with connect_postgres(crm_connection) as connection:
                connection.set_session(readonly=True)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public' "
                        "AND table_name <> ALL(%s) ORDER BY table_name",
                        (list(CRM_INTERNAL_TABLES),),
                    )
                    crm_tables = [_col0(row) for row in cursor.fetchall()]
                    for name in crm_tables:
                        qualified = f'korenet_crm.public."{name}"'
                        cursor.execute(
                            f'SELECT row_to_json(t) FROM public."{name}" t'
                        )
                        rows = [_col0(row) for row in cursor.fetchall()]
                        document["crmExports"][qualified] = {
                            "rowCount": len(rows),
                            "rowsSha256": digest_rows(rows),
                            "rows": rows,
                        }
                    cursor.execute(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = %s "
                        "ORDER BY ordinal_position",
                        (CRM_EMPLOYEE_TABLE,),
                    )
                    employee_columns = [_col0(row) for row in cursor.fetchall()]
                    employee_export = document["crmExports"].get(
                        f'korenet_crm.public."{CRM_EMPLOYEE_TABLE}"', {}
                    )
                    document["crmEmployeeSnapshot"] = {
                        "table": CRM_EMPLOYEE_TABLE,
                        "rowCount": employee_export.get("rowCount", 0),
                        "columnCount": len(employee_columns),
                        "columnsSha256": digest_rows(employee_columns),
                        "columns": employee_columns,
                    }
            crm_done = True
            break
        except psycopg2.Error as exc:
            if getattr(exc, "pgcode", None) == "40P01" and crm_attempt < 7:
                import time as _time

                _time.sleep(min(2 ** min(crm_attempt,4), 15))
                continue
            raise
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
