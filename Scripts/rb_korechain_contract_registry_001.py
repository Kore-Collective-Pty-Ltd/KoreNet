#!/usr/bin/env python3
"""Repoint contract/registry references in KoreNetProd after a KoreChain reset.

RB-KORECHAIN-CONTRACT-REGISTRY-001 — compare-and-swap updates to the registry
tables that bind records to on-chain artifacts (contract addresses, chain ids,
tx hashes). Each registration declares the match predicate, the new values and
the expected row count; a count mismatch aborts the whole transaction —
re-measure, never partially repoint.

Dry-run by default: reports what each registration would change. `execute`
applies all registrations in one transaction and emits a before/after evidence
document under KORENET_EVIDENCE_DIR.

Ported to Azure SQL in the PostgreSQL retirement (epic #7978): [fabric] schema,
'?' binding, binary-collation equality on character columns so repointing is
byte-exact, and UPDLOCK/HOLDLOCK row locks for the compare-and-swap. Legacy
"public" schema registrations resolve to [fabric].
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

DATABASE = "KoreNetProd"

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
_CHAR_TYPES = {"char", "varchar", "nchar", "nvarchar", "text", "ntext"}


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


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

    conn = _sql_env.connect(raw)
    conn.autocommit = False
    return conn


def _validate_registration(index: int, reg) -> dict:
    if not isinstance(reg, dict):
        fail(f"registrations[{index}] must be an object")
    table = reg.get("table")
    schema = reg.get("schema", "fabric")
    if schema == "public":
        # Legacy pg-era registrations naming the public schema resolve to the
        # Azure SQL fabric schema — the estate's tables migrated there.
        schema = "fabric"
    if (
        not isinstance(table, str)
        or table not in ALLOWED_TABLES
        or not _IDENTIFIER.fullmatch(schema)
    ):
        fail(f"registrations[{index}].table is not in the allowlist")
    allowed = ALLOWED_TABLES[table]["columns"]

    match = reg.get("match")
    updates = reg.get("set")
    if (
        not isinstance(match, dict)
        or not match
        or not isinstance(updates, dict)
        or not updates
    ):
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


def _table_columns(cursor, schema: str, table: str) -> dict:
    """Column name -> data type, read from the Azure SQL catalogue."""
    cursor.execute(
        "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?",
        (schema, table),
    )
    return {row[0]: str(row[1]).lower() for row in cursor.fetchall()}


def _where_clause(match: dict, types: dict) -> tuple[str, list]:
    parts = []
    for col in match:
        if types.get(col) in _CHAR_TYPES:
            parts.append(f"[{col}] COLLATE Latin1_General_100_BIN2 = ?")
        else:
            parts.append(f"[{col}] = ?")
    return " AND ".join(parts), list(match.values())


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

    connection = connect_sql(_connection_string())
    try:
        cursor = connection.cursor()
        for reg in regs:
            types = _table_columns(cursor, reg["schema"], reg["table"])
            missing = [
                col for col in list(reg["match"]) + list(reg["set"]) if col not in types
            ]
            if missing:
                fail(
                    f"{reg['qualified']}: columns absent on Azure SQL: "
                    f"{', '.join(sorted(set(missing)))} — refusing to repoint"
                )
            where, match_args = _where_clause(reg["match"], types)
            cursor.execute(
                f"SELECT * FROM {reg['qualified']} WHERE {where} WITH (UPDLOCK, HOLDLOCK)",
                match_args,
            )
            rows = cursor.fetchall()
            columns = [d[0] for d in cursor.description or []]
            before = [dict(zip(columns, row)) for row in rows]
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
                set_clause = ", ".join(f"[{col}] = ?" for col in reg["set"])
                cursor.execute(
                    f"UPDATE {reg['qualified']} SET {set_clause} WHERE {where}",
                    list(reg["set"].values()) + match_args,
                )
                if cursor.rowcount != reg["expectedRows"]:
                    fail(
                        f"{reg['qualified']}: update affected {cursor.rowcount} "
                        f"rows, expected {reg['expectedRows']} — rolling back"
                    )
                cursor.execute(
                    f"SELECT * FROM {reg['qualified']} WHERE {where}",
                    match_args,
                )
                after_rows = cursor.fetchall()
                columns = [d[0] for d in cursor.description or []]
                entry["after"] = [dict(zip(columns, row)) for row in after_rows]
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
        json.dumps(report, sort_keys=True, default=str, allow_nan=False).encode("utf-8")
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
