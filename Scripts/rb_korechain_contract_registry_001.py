#!/usr/bin/env python3
"""Repoint Azure SQL contract/registry references after a KoreChain reset.

RB-KORECHAIN-CONTRACT-REGISTRY-001 — compare-and-swap updates to the registry
tables that bind records to on-chain artifacts (contract addresses, chain ids,
tx hashes). Each registration declares the match predicate, the new values and
the expected row count; a count mismatch aborts the whole transaction —
re-measure, never partially repoint.

Dry-run by default: reports what each registration would change. `execute`
applies all registrations in one transaction and emits a before/after evidence
document under KORENET_EVIDENCE_DIR.

Persistence: Azure SQL (KoreNetProd) through Scripts/_sql_env.py. PostgreSQL is
retired (epic #7978); every allowlisted registry table lives in the [fabric]
schema (db/azure-sql/010_consolidated.sql).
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

RUNBOOK_ID = "RB-KORECHAIN-CONTRACT-REGISTRY-001"
REQUESTED_ACTION = "REPOINT_CONTRACT_REGISTRY"
DISABLE_ENV = "RUNBOOK_DISABLE_KORECHAIN_CONTRACT_REGISTRY"

# Only these tables may be repointed by this runbook, and only via these
# columns. Anything outside the allowlist is rejected before SQL is built.
ALLOWED_TABLES = {
    "instrument_registry": {
        "columns": {
            "smart_contract_address",
            "chain_id",
            "deploy_tx_hash",
            "deploy_block_number",
            "status",
        }
    },
    "bond_records": {
        "columns": {
            "smart_contract_address",
            "chain_id",
            "deploy_tx_hash",
            "deploy_block_number",
            "status",
        }
    },
    "bond_issuances": {
        "columns": {
            "smart_contract_address",
            "chain_id",
            "deploy_tx_hash",
            "deploy_block_number",
            "status",
        }
    },
    "kore_asset_full": {
        "columns": {
            "contract_address",
            "chain_id",
            "deploy_tx_hash",
            "deploy_block_number",
            "status",
        }
    },
    "kore_network_full": {
        "columns": {"chain_id", "contract_address", "rpc_url", "status"}
    },
    "crypto_wallets": {
        "columns": {"chain_id", "wallet_address", "contract_address", "status"}
    },
}
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Azure SQL (PostgreSQL is retired). The database is pinned so a connection
# string that names any other catalogue cannot silently redirect the write.
DATABASE = "KoreNetProd"
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
# Every allowlisted table lives in [fabric] on Azure SQL. The approved
# parameter schema still defaults to the legacy PostgreSQL "public" schema,
# which is the same table set, so it resolves to [fabric].
SQL_SCHEMA = "fabric"
_LEGACY_SCHEMA_ALIASES = {"public": SQL_SCHEMA}
# PostgreSQL text equality is case- and padding-exact; the Azure SQL default
# collation is case-insensitive. A binary collation keeps the compare-and-swap
# match predicate exactly as strict as it was.
_BIN = "COLLATE Latin1_General_100_BIN2"
_TEXT_TYPES = {"char", "nchar", "varchar", "nvarchar", "text", "ntext"}


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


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
    """Open a transactional (autocommit off) Azure SQL connection."""
    from _sql_env import connect

    return connect(raw, autocommit=False, timeout=30, database=DATABASE)


def _column_types(cursor, reg: dict) -> dict:
    cursor.execute(
        "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?",
        (reg["schema"], reg["table"]),
    )
    return {row[0]: str(row[1]).lower() for row in cursor.fetchall()}


def _predicate(column: str, types: dict) -> str:
    if types.get(column) in _TEXT_TYPES:
        return f"[{column}] {_BIN} = ?"
    return f"[{column}] = ?"


def _rows(cursor) -> list:
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _validate_registration(index: int, reg) -> dict:
    if not isinstance(reg, dict):
        fail(f"registrations[{index}] must be an object")
    table = reg.get("table")
    schema = reg.get("schema", "public")
    if isinstance(schema, str):
        schema = _LEGACY_SCHEMA_ALIASES.get(schema, schema)
    if (
        not isinstance(table, str)
        or table not in ALLOWED_TABLES
        or not isinstance(schema, str)
        or not _IDENTIFIER.fullmatch(schema)
    ):
        fail(f"registrations[{index}].table is not in the allowlist")
    allowed = ALLOWED_TABLES[table]["columns"]

    match = reg.get("match")
    updates = reg.get("set")
    if not isinstance(match, dict) or not match or not isinstance(updates, dict) or not updates:
        fail(f"registrations[{index}] requires nonempty match and set objects")
    for column in list(match) + list(updates):
        if not isinstance(column, str) or not _IDENTIFIER.fullmatch(column):
            fail(f"registrations[{index}] has an invalid column identifier")
        if column not in allowed:
            fail(f"column {column!r} is not repointable on {table}")
    expected = reg.get("expectedRows")
    if not isinstance(expected, int) or expected < 0:
        fail(f"registrations[{index}].expectedRows must be a non-negative integer")
    return {
        "schema": schema,
        "table": table,
        "qualified": f"[{schema}].[{table}]",
        "match": match,
        "set": updates,
        "expectedRows": expected,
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

    registrations = parameters.get("registrations")
    if not isinstance(registrations, list) or not registrations:
        fail("registrations must be a nonempty list")
    regs = [_validate_registration(i, r) for i, r in enumerate(registrations)]

    raw_connection = _connection_string()

    execute = parameters.get("execute") is True
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )
    report = {
        "runbookId": RUNBOOK_ID,
        "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
        "capturedAt": datetime.now(timezone.utc).isoformat(),
        "registrations": [],
    }

    connection = connect_sql(raw_connection)
    try:
        with closing(connection.cursor()) as cursor:
            for reg in regs:
                types = _column_types(cursor, reg)
                absent = sorted(
                    col for col in list(reg["match"]) + list(reg["set"])
                    if col not in types
                )
                if absent:
                    fail(
                        f"{reg['qualified']}: column(s) {absent} do not exist on "
                        "Azure SQL — re-measure before approving"
                    )
                where = " AND ".join(
                    _predicate(col, types) for col in reg["match"]
                )
                # UPDLOCK + HOLDLOCK is the T-SQL equivalent of FOR UPDATE: the
                # matched rows (and the key range) stay locked until commit.
                cursor.execute(
                    f'SELECT * FROM {reg["qualified"]} WITH (UPDLOCK, HOLDLOCK) '
                    f"WHERE {where}",
                    list(reg["match"].values()),
                )
                before = _rows(cursor)
                entry = {
                    "table": reg["qualified"],
                    "expectedRows": reg["expectedRows"],
                    "matchedRows": len(before),
                    "set": reg["set"],
                    "before": before,
                }
                if len(before) != reg["expectedRows"]:
                    fail(
                        f"{reg['qualified']}: expected {reg['expectedRows']} rows, "
                        f"found {len(before)} — re-measure before approving"
                    )
                if execute:
                    set_clause = ", ".join(
                        f"[{col}] = ?" for col in reg["set"]
                    )
                    cursor.execute(
                        f'UPDATE {reg["qualified"]} SET {set_clause} WHERE {where}',
                        list(reg["set"].values()) + list(reg["match"].values()),
                    )
                    if cursor.rowcount != reg["expectedRows"]:
                        fail(
                            f"{reg['qualified']}: update affected {cursor.rowcount} "
                            f"rows, expected {reg['expectedRows']} — rolling back"
                        )
                    cursor.execute(
                        f'SELECT * FROM {reg["qualified"]} WHERE {where}',
                        list(reg["match"].values()),
                    )
                    entry["after"] = _rows(cursor)
                report["registrations"].append(entry)
        if execute:
            connection.commit()
        else:
            connection.rollback()
    except SystemExit:
        connection.rollback()
        raise
    finally:
        connection.close()

    digest = hashlib.sha256(
        json.dumps(report, sort_keys=True, default=str, allow_nan=False).encode(
            "utf-8"
        )
    ).hexdigest()
    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": report["correlationId"],
        "reportSha256": digest,
        "registrations": len(regs),
        "mode": "EXECUTED" if execute else "DRY_RUN",
    }
    if execute:
        target_dir = Path(evidence_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"korechain-contract-registry-{digest[:16]}.json"
        target.write_text(
            json.dumps(report, sort_keys=True, default=str, allow_nan=False, indent=2),
            encoding="utf-8",
        )
        summary["evidenceFile"] = str(target)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
