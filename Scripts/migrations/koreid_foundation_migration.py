# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Fixed-scope KoreID migration implementation for a reviewed executor adapter."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from uuid import UUID

RUNBOOK_ID = "RB-KOREID-FOUNDATION-MIGRATE-001"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
MIGRATIONS = (
    "20260910000100_KoreIdDurableEntanglements.sql",
    "20260910000200_KoreIdEntanglementOutbox.sql",
)


def validate_plan(parameters: dict, root: Path) -> tuple[dict, tuple[bytes, ...]]:
    required = {"tenantId", "expectedDatabase", "expectedHost", "migrationHashes", "executionIntentObject"}
    if not isinstance(parameters, dict) or not required <= parameters.keys() or parameters.keys() - required - {"execute"}:
        raise ValueError("Unexpected or missing migration parameters")
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be a boolean")
    if parameters["tenantId"] != TENANT_ID:
        raise ValueError("Unexpected migration tenant")
    host, database = parameters["expectedHost"], parameters["expectedDatabase"]
    if not isinstance(host, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.postgres\.database\.azure\.com", host):
        raise ValueError("An approved managed PostgreSQL host is required")
    if not isinstance(database, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", database):
        raise ValueError("An explicit database name is required")
    intent = parameters["executionIntentObject"]
    if not isinstance(intent, dict) or intent != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "MIGRATE_KOREID_FOUNDATION",
        "movesMoney": False,
        "financialExecution": False,
    } or intent.get("movesMoney") is not False or intent.get("financialExecution") is not False:
        raise ValueError("Migration intent mismatch")
    hashes = parameters["migrationHashes"]
    if not isinstance(hashes, dict) or set(hashes) != set(MIGRATIONS):
        raise ValueError("Both fixed migration hashes are required")
    scripts = []
    for name in MIGRATIONS:
        expected = hashes[name]
        if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
            raise ValueError("Invalid migration digest")
        script = (root / "Fabric.Data" / "Migrations" / name).read_bytes()
        if hashlib.sha256(script).hexdigest() != expected:
            raise ValueError(f"Migration digest mismatch: {name}")
        scripts.append(script)
    return dict(parameters, execute=parameters.get("execute", False)), tuple(scripts)


def migrate(
    parameters: dict,
    correlation_id: str,
    root: Path,
    *,
    connect: Callable,
    snapshot: Callable,
    authorize: Callable,
) -> dict:
    """Invoked only by an executor adapter; no standalone production CLI is exposed."""
    UUID(correlation_id)
    plan, scripts = validate_plan(parameters, root)
    receipt = {
        "runbookId": RUNBOOK_ID,
        "tenantId": TENANT_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "eventType": "koreid.foundation.migration",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "migrationHashes": plan["migrationHashes"],
        "database": plan["expectedDatabase"],
        "movesMoney": False,
        "executed": False,
    }
    if not plan["execute"]:
        return {**receipt, "status": "PLANNED"}
    if authorize(plan, correlation_id) is not True:
        raise PermissionError("Executor authorization or PNR preflight denied")
    with connect(plan["expectedHost"], plan["expectedDatabase"]) as connection:
        if connection.autocommit:
            raise ValueError("Migration requires a transaction")
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), pg_try_advisory_xact_lock(746920261001)")
            database, locked = cursor.fetchone()
            if database != plan["expectedDatabase"] or locked is not True:
                raise ValueError("Database identity mismatch or migration already running")
            cursor.execute("SET LOCAL lock_timeout = '10s'")
            cursor.execute("SET LOCAL statement_timeout = '120s'")
            snapshot_receipt = snapshot(plan, correlation_id)
            if not isinstance(snapshot_receipt, dict) or not all((
                snapshot_receipt.get("verified") is True,
                snapshot_receipt.get("database") == database,
                snapshot_receipt.get("host") == plan["expectedHost"],
                snapshot_receipt.get("correlationId") == correlation_id,
                isinstance(snapshot_receipt.get("sha256"), str),
                re.fullmatch(r"[a-f0-9]{64}", snapshot_receipt.get("sha256", "")),
                isinstance(snapshot_receipt.get("artifactUri"), str),
                bool(snapshot_receipt.get("artifactUri")),
            )):
                raise ValueError("A verified, identity-bound snapshot is required")
            if authorize(plan, correlation_id) is not True:
                raise PermissionError("Immediate pre-migration authorization denied")
            for script in scripts:
                cursor.execute(script.decode("utf-8-sig"))
            cursor.execute("""
                SELECT
                  to_regclass('koreid.entanglements') IS NOT NULL,
                  to_regclass('koreid.entanglement_audit') IS NOT NULL,
                  to_regclass('koreid.entanglement_outbox') IS NOT NULL,
                  (SELECT count(*) FROM pg_trigger
                   WHERE (tgrelid = 'koreid.entanglements'::regclass
                          AND tgname = 'koreid_entanglement_mutation_guard'
                          OR tgrelid = 'koreid.entanglement_audit'::regclass
                          AND tgname = 'koreid_entanglement_audit_guard')
                     AND tgenabled = 'O' AND NOT tgisinternal) = 2
                """)
            if tuple(cursor.fetchone()) != (True, True, True, True):
                raise ValueError("KoreID migration postconditions failed")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS koreid.foundation_migration_receipts (
                    correlation_id uuid PRIMARY KEY,
                    tenant_id uuid NOT NULL,
                    receipt jsonb NOT NULL,
                    created_at_utc timestamptz NOT NULL DEFAULT now()
                )
                """)
            result = {**receipt, "status": "COMPLETED_LOCAL", "executed": True, "snapshot": snapshot_receipt}
            cursor.execute(
                "INSERT INTO koreid.foundation_migration_receipts (correlation_id, tenant_id, receipt) VALUES (%s, %s, %s::jsonb)",
                (correlation_id, TENANT_ID, json.dumps(result, sort_keys=True)),
            )
    return result