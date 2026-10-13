#!/usr/bin/env python3
"""Repoint Postgres contract/registry references after a KoreChain reset.

RB-KORECHAIN-CONTRACT-REGISTRY-001 — compare-and-swap updates to the registry
tables that bind records to on-chain artifacts (contract addresses, chain ids,
tx hashes). Each registration declares the match predicate, the new values and
the expected row count; a count mismatch aborts the whole transaction —
re-measure, never partially repoint.

Dry-run by default: reports what each registration would change. `execute`
applies all registrations in one transaction and emits a before/after evidence
document under KORENET_EVIDENCE_DIR.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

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
        },
        # matchOnly columns may appear in match predicates but never in set.
        # Needed to select rows whose smart_contract_address is NULL (e.g. the
        # CRM-sourced TOKEN-* certificate records) — equality on NULL never
        # matches, so an address predicate cannot reach them.
        "matchOnly": {"instrument_id"},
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


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return _sql_connect(raw)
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
    return _sql_connect(**parsed)


def _validate_registration(index: int, reg) -> dict:
    if not isinstance(reg, dict):
        fail(f"registrations[{index}] must be an object")
    table = reg.get("table")
    schema = reg.get("schema", "public")
    if (
        not isinstance(table, str)
        or table not in ALLOWED_TABLES
        or not _IDENTIFIER.fullmatch(schema)
    ):
        fail(f"registrations[{index}].table is not in the allowlist")
    allowed = ALLOWED_TABLES[table]["columns"]
    match_allowed = allowed | ALLOWED_TABLES[table].get("matchOnly", frozenset())

    match = reg.get("match")
    updates = reg.get("set")
    if (
        not isinstance(match, dict)
        or not match
        or not isinstance(updates, dict)
        or not updates
    ):
        fail(f"registrations[{index}] requires nonempty match and set objects")
    for column in match:
        if not isinstance(column, str) or not _IDENTIFIER.fullmatch(column):
            fail(f"registrations[{index}] has an invalid column identifier")
        if column not in match_allowed:
            fail(f"column {column!r} is not matchable on {table}")
    for column in updates:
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
        "qualified": f'"{schema}"."{table}"',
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

    raw_connection = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not raw_connection:
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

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

    connection = connect_postgres(raw_connection)
    connection.autocommit = False
    try:
        with connection.dict_cursor() as cursor:
            for reg in regs:
                where = " AND ".join(f'"{col}" = %s' for col in reg["match"])
                cursor.execute(
                    f'SELECT * FROM {reg["qualified"]} WHERE {where} FOR UPDATE',
                    list(reg["match"].values()),
                )
                before = [dict(row) for row in cursor.fetchall()]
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
                    set_clause = ", ".join(f'"{col}" = %s' for col in reg["set"])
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
                    entry["after"] = [dict(row) for row in cursor.fetchall()]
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
