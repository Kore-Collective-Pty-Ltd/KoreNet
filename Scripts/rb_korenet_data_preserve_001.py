#!/usr/bin/env python3
"""Preserve chain-coupled KoreNet data sources before any KoreChain reset.

RB-KORENET-DATA-PRESERVE-001 — read-only export of every Azure SQL
(KoreNetProd) record that references chain 7777, contract addresses,
transaction hashes, wallet pairings, or evidence anchors, plus integrity
digests of the high-volume vault/ledger tables. Emits a hash-addressed
evidence document under KORENET_EVIDENCE_DIR.

A KoreChain reset is a chain replacement: transaction hashes, block numbers and
contract addresses in the retiring history become unverifiable. This export is
the durable link between KoreNetProd records and that history, so it must run —
and its digest must be bound — before RB-KORECHAIN-GENESIS-RESET-001 proceeds.

Read-only against the database: SELECTs only. The `execute` parameter controls
whether the evidence document is written.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import sys as _sqle_sys
import pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_errors)  # noqa: E402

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

# The CRM estate is consolidated into the ``crm`` schema of KoreNetProd. Every
# crm-schema table exports in full except framework-internal migration
# bookkeeping. crm_payroll_employees carries the live employee field set; its
# column fingerprint is recorded so genesis can never proceed on a stale
# employee schema.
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


def connect_sql():
    return _sql_connect(_sql_connstr("KORENET_SQL_CONNECTION_STRING"))


def _col0(row):
    return next(iter(row.values())) if isinstance(row, dict) else row[0]


def resolve_table(cursor, name: str):
    cursor.execute(
        "SELECT table_schema FROM information_schema.tables "
        "WHERE table_name = %s AND table_schema NOT IN ('sys', 'INFORMATION_SCHEMA') "
        "ORDER BY table_schema",
        (name,),
    )
    schemas = [_col0(row) for row in cursor.fetchall()]
    return [f'[{schema}].[{name}]' for schema in schemas]


def marker_columns(cursor, qualified: str) -> list[str]:
    schema, table = qualified.strip('[]').split('].[')
    cursor.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = %s",
        (schema, table.strip('[]'),),
    )
    return [_col0(row) for row in cursor.fetchall() if _MARKER_COLUMN.search(_col0(row))]


def scan_table(cursor, qualified: str):
    markers = marker_columns(cursor, qualified)
    if not markers:
        return {"status": "NO_CHAIN_COLUMNS", "rows": []}
    predicates = " OR ".join(
        f"CAST([{col}] AS nvarchar(max)) LIKE '%7777%' "
        f"OR CAST([{col}] AS nvarchar(max)) LIKE '%korechain%' "
        f"OR CAST([{col}] AS nvarchar(max)) LIKE '%kore_chain%' "
        f"OR PATINDEX('%0x[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]%', "
        f"CAST([{col}] AS nvarchar(max))) > 0"
        for col in markers
    )
    cursor.execute(
        f"SELECT t.* FROM {qualified} t WHERE {predicates}"
    )
    rows = [dict(row) for row in cursor.fetchall()]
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

    if not _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING"):
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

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
            "Pre-reset preservation of every KoreNetProd (Azure SQL) record carrying "
            "KoreChain-coupled references, plus integrity digests of "
            "authoritative vault/ledger tables"
        ),
        "fullExports": {},
        "chainCoupledExports": {},
        "integrityDigests": {},
        "crmExports": {},
        "crmEmployeeSnapshot": {},
    }

    with connect_sql() as connection:
        connection.set_session(readonly=True)
        with connection.dict_cursor() as cursor:
            for name in FULL_EXPORT_TABLES:
                found = resolve_table(cursor, name)
                if not found:
                    document["fullExports"][name] = {"status": "ABSENT"}
                    continue
                for qualified in found:
                    cursor.execute(f"SELECT t.* FROM {qualified} t")
                    rows = [dict(row) for row in cursor.fetchall()]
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
                    cursor.execute(f"SELECT t.* FROM {qualified} t")
                    rows = [dict(row) for row in cursor.fetchall()]
                    document["integrityDigests"][qualified] = {
                        "rowCount": len(rows),
                        "rowsSha256": digest_rows(rows),
                    }

    # Retry the whole CRM export when a schema migrator deadlock-victims it
    # (SQL Server error 1205) — a short ALTER window eventually leaves a gap.
    crm_done = False
    for crm_attempt in range(1, 8):
        try:
            with connect_sql() as connection:
                with connection.dict_cursor() as cursor:
                    excluded = ",".join("?" for _ in CRM_INTERNAL_TABLES)
                    cursor.execute(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'crm' "
                        f"AND table_name NOT IN ({excluded}) ORDER BY table_name",
                        list(CRM_INTERNAL_TABLES),
                    )
                    crm_tables = [_col0(row) for row in cursor.fetchall()]
                    for name in crm_tables:
                        qualified = f'crm."{name}"'
                        cursor.execute(
                            f'SELECT t.* FROM [crm].[{name}] t'
                        )
                        rows = [dict(row) for row in cursor.fetchall()]
                        document["crmExports"][qualified] = {
                            "rowCount": len(rows),
                            "rowsSha256": digest_rows(rows),
                            "rows": rows,
                        }
                    cursor.execute(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = 'crm' AND table_name = %s "
                        "ORDER BY ordinal_position",
                        (CRM_EMPLOYEE_TABLE,),
                    )
                    employee_columns = [_col0(row) for row in cursor.fetchall()]
                    employee_export = document["crmExports"].get(
                        f'crm."{CRM_EMPLOYEE_TABLE}"', {}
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
        except sql_errors.Error as exc:
            if "1205" in str(exc) and crm_attempt < 7:
                import time as _time

                _time.sleep(min(2 ** crm_attempt, 30))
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
