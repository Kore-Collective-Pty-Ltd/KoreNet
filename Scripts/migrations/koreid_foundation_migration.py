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
    "20260910000100_KoreIdDurableEntanglements.mssql.sql",
    "20260910000200_KoreIdEntanglementOutbox.mssql.sql",
)


def validate_plan(parameters: dict, root: Path) -> tuple[dict, tuple[bytes, ...]]:
    required = {
        "tenantId",
        "expectedDatabase",
        "expectedHost",
        "migrationHashes",
        "executionIntentObject",
    }
    if (
        not isinstance(parameters, dict)
        or not required <= parameters.keys()
        or parameters.keys() - required - {"execute"}
    ):
        raise ValueError("Unexpected or missing migration parameters")
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be a boolean")
    if parameters["tenantId"] != TENANT_ID:
        raise ValueError("Unexpected migration tenant")
    host, database = parameters["expectedHost"], parameters["expectedDatabase"]
    if not isinstance(host, str) or not re.fullmatch(
        r"[a-z0-9][a-z0-9-]*\.database\.windows\.net", host
    ):
        raise ValueError("An approved Azure SQL host is required")
    if not isinstance(database, str) or not re.fullmatch(
        r"[A-Za-z][A-Za-z0-9_]{0,62}", database
    ):
        raise ValueError("An explicit database name is required")
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or intent
        != {
            "runbookId": RUNBOOK_ID,
            "requestedAction": "MIGRATE_KOREID_FOUNDATION",
            "movesMoney": False,
            "financialExecution": False,
        }
        or intent.get("movesMoney") is not False
        or intent.get("financialExecution") is not False
    ):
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
            cursor.execute("SELECT DB_NAME()")
            database = cursor.fetchone()[0]
            cursor.execute(
                "DECLARE @r int;"
                " EXEC @r = sp_getapplock @Resource = N'koreid-foundation-migration',"
                " @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 0;"
                " SELECT @r"
            )
            locked = cursor.fetchone()[0]
            if database != plan["expectedDatabase"] or locked < 0:
                raise ValueError(
                    "Database identity mismatch or migration already running"
                )
            cursor.execute("SET LOCK_TIMEOUT 10000")
            cursor.execute("SET TRANSACTION ISOLATION LEVEL SNAPSHOT")
            snapshot_receipt = snapshot(plan, correlation_id)
            if not isinstance(snapshot_receipt, dict) or not all(
                (
                    snapshot_receipt.get("verified") is True,
                    snapshot_receipt.get("database") == database,
                    snapshot_receipt.get("host") == plan["expectedHost"],
                    snapshot_receipt.get("correlationId") == correlation_id,
                    isinstance(snapshot_receipt.get("sha256"), str),
                    re.fullmatch(r"[a-f0-9]{64}", snapshot_receipt.get("sha256", "")),
                    isinstance(snapshot_receipt.get("artifactUri"), str),
                    bool(snapshot_receipt.get("artifactUri")),
                )
            ):
                raise ValueError("A verified, identity-bound snapshot is required")
            if authorize(plan, correlation_id) is not True:
                raise PermissionError("Immediate pre-migration authorization denied")
            for script in scripts:
                for batch in re.split(r"(?im)^\s*GO\s*$", script.decode("utf-8-sig")):
                    if batch.strip():
                        cursor.execute(batch)
            cursor.execute(
                """
                SELECT
                  CASE WHEN OBJECT_ID(N'koreid.entanglements', 'U') IS NOT NULL THEN 1 ELSE 0 END,
                  CASE WHEN OBJECT_ID(N'koreid.entanglement_audit', 'U') IS NOT NULL THEN 1 ELSE 0 END,
                  CASE WHEN OBJECT_ID(N'koreid.entanglement_outbox', 'U') IS NOT NULL THEN 1 ELSE 0 END,
                  CASE WHEN (SELECT count(*) FROM sys.triggers t
                     JOIN sys.objects o ON t.parent_id = o.object_id
                     JOIN sys.schemas s ON o.schema_id = s.schema_id
                   WHERE s.name = 'koreid'
                     AND ((o.name = 'entanglements' AND t.name = 'koreid_entanglement_mutation_guard')
                          OR (o.name = 'entanglement_audit' AND t.name = 'koreid_entanglement_audit_guard'))
                     AND t.is_disabled = 0 AND t.parent_class = 1) = 2 THEN 1 ELSE 0 END
                """
            )
            if tuple(cursor.fetchone()) != (1, 1, 1, 1):
                raise ValueError("KoreID migration postconditions failed")
            cursor.execute(
                """
                IF OBJECT_ID(N'koreid.foundation_migration_receipts', 'U') IS NULL
                CREATE TABLE koreid.foundation_migration_receipts (
                    correlation_id uniqueidentifier PRIMARY KEY,
                    tenant_id uniqueidentifier NOT NULL,
                    receipt nvarchar(max) NOT NULL CHECK (ISJSON(receipt) = 1),
                    created_at_utc datetime2 NOT NULL DEFAULT sysutcdatetime()
                )
                """
            )
            result = {
                **receipt,
                "status": "COMPLETED",
                "executed": True,
                "snapshot": snapshot_receipt,
            }
            cursor.execute(
                "INSERT INTO koreid.foundation_migration_receipts (correlation_id, tenant_id, receipt) VALUES (?, ?, ?)",
                (correlation_id, TENANT_ID, json.dumps(result, sort_keys=True)),
            )
    return result
