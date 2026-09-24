#!/usr/bin/env python3
"""Governed additive PostgreSQL LedgerGraph schema deployment."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-LEDGERGRAPH-POSTGRES-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MIGRATION_PATH = Path("db/migrations/2026_02_21_ledger_graph_materialization.sql")
REQUIRED_SOURCE_COLUMNS = {
    "ledger_accounts": {
        "account_id",
        "account_type",
        "account_name",
        "currency",
        "balance_cents",
        "available_balance_cents",
        "pending_balance_cents",
        "status",
        "created_at",
        "updated_at",
    },
    "ledger_entries": {
        "entry_id",
        "account_id",
        "entry_type",
        "amount_cents",
        "currency",
        "balance_after_cents",
        "transaction_id",
        "created_at",
    },
}
EXPECTED_VIEWS = {
    "v_nodes_account",
    "v_nodes_tx",
    "v_nodes_posting",
    "v_edges_tx_posting",
    "v_edges_posting_account",
}
EXCLUDED_VIEW_TOKENS = {
    "owner_id",
    "vault_id",
    "kore_id",
    "description",
    "reference_id",
    "metadata",
}


class ValidationError(ValueError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "ledgergraph.postgres.migration",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "submitsBankInstructions": False,
                **extra,
            },
            indent=2,
        )
    )


def migration_hash(root: Path) -> str:
    return hashlib.sha256((root / MIGRATION_PATH).read_bytes()).hexdigest()


def validate_parameters(params: object, root: Path) -> tuple[bool, bool, str]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")
    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise ValidationError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID or intent.get("movesMoney") is not False:
        raise ValidationError(
            "executionIntentObject does not match the non-financial runbook"
        )
    expected_hash = migration_hash(root)
    if params.get("migrationSha256") != expected_hash:
        raise ValidationError("migrationSha256 does not match the packaged migration")
    expect_absent = params.get("expectSchemaAbsent")
    if expect_absent is not True:
        raise ValidationError(
            "expectSchemaAbsent must be true for this reviewed deployment"
        )
    return params.get("execute") is True, expect_absent, expected_hash


def _connection_string() -> str:
    value = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not value:
        raise ValidationError("KORENET_PG_CONNECTION_STRING is not configured")
    return value


def _connect(connection_string: str):
    import psycopg2

    return psycopg2.connect(
        connection_string,
        connect_timeout=15,
        application_name="korenet-ledgergraph-postgres-runbook",
    )


def _schema_exists(connection: Any) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = %s)",
            ("korenet_graph",),
        )
        return bool(cursor.fetchone()[0])


def _source_columns(connection: Any, table: str) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT column_name FROM information_schema.columns
               WHERE table_schema = %s AND table_name = %s""",
            ("ledger", table),
        )
        return {str(row[0]) for row in cursor.fetchall()}


def preflight(connection: Any, expect_absent: bool) -> dict[str, object]:
    schema_existed = _schema_exists(connection)
    if expect_absent and schema_existed:
        raise ValidationError(
            "korenet_graph already exists; refusing an unreviewed overwrite"
        )
    source_evidence: dict[str, list[str]] = {}
    for table, required in REQUIRED_SOURCE_COLUMNS.items():
        missing = sorted(required - _source_columns(connection, table))
        if missing:
            raise ValidationError(
                f"ledger.{table} is missing required columns: {missing}"
            )
        source_evidence[table] = sorted(required)
    return {"schemaExisted": schema_existed, "sourceColumns": source_evidence}


def verify(connection: Any) -> dict[str, object]:
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT table_name, view_definition FROM information_schema.views
               WHERE table_schema = %s ORDER BY table_name""",
            ("korenet_graph",),
        )
        definitions = {str(row[0]): str(row[1]) for row in cursor.fetchall()}
        missing = sorted(EXPECTED_VIEWS - set(definitions))
        if missing:
            raise RuntimeError(f"LedgerGraph views are missing: {missing}")
        definitions_text = "\n".join(definitions.values()).lower()
        leaked = sorted(
            token for token in EXCLUDED_VIEW_TOKENS if token in definitions_text
        )
        if leaked:
            raise RuntimeError(
                f"LedgerGraph views reference excluded source fields: {leaked}"
            )
        cursor.execute("""
            SELECT table_name, count(*)::bigint
            FROM (
                SELECT 'v_nodes_account'::text AS table_name FROM korenet_graph.v_nodes_account
                UNION ALL SELECT 'v_nodes_tx' FROM korenet_graph.v_nodes_tx
                UNION ALL SELECT 'v_nodes_posting' FROM korenet_graph.v_nodes_posting
                UNION ALL SELECT 'v_edges_tx_posting' FROM korenet_graph.v_edges_tx_posting
                UNION ALL SELECT 'v_edges_posting_account' FROM korenet_graph.v_edges_posting_account
            ) AS graph_rows
            GROUP BY table_name ORDER BY table_name
        """)
        non_empty_counts = {str(row[0]): int(row[1]) for row in cursor.fetchall()}
    return {
        "views": sorted(definitions),
        "nonEmptyViewCounts": non_empty_counts,
        "excludedFieldsReferenced": [],
    }


def execute(
    root: Path, expect_absent: bool
) -> tuple[dict[str, object], dict[str, object]]:
    connection = _connect(_connection_string())
    preflight_evidence: dict[str, object] | None = None
    committed = False
    try:
        preflight_evidence = preflight(connection, expect_absent)
        with connection.cursor() as cursor:
            cursor.execute((root / MIGRATION_PATH).read_text(encoding="utf-8"))
        connection.commit()
        committed = True
        return preflight_evidence, verify(connection)
    except Exception:
        connection.rollback()
        if committed and preflight_evidence and not preflight_evidence["schemaExisted"]:
            with connection.cursor() as cursor:
                cursor.execute("DROP SCHEMA IF EXISTS korenet_graph CASCADE")
            connection.commit()
        raise
    finally:
        connection.close()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    root = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        should_execute, expect_absent, expected_hash = validate_parameters(params, root)
    except (json.JSONDecodeError, OSError, ValidationError) as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 4
    if not should_execute:
        emit(
            "COMPLETED",
            correlation_id,
            "LedgerGraph PostgreSQL migration dry-run completed",
            mode="DRY_RUN",
            migrationSha256=expected_hash,
            expectedViews=sorted(EXPECTED_VIEWS),
        )
        return 0
    try:
        preflight_evidence, verification = execute(root, expect_absent)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "LedgerGraph migration failed and rollback was attempted",
            error=str(exc)[:2000],
        )
        return 5
    emit(
        "COMPLETED",
        correlation_id,
        "LedgerGraph PostgreSQL schema and views verified",
        mode="EXECUTE",
        migrationSha256=expected_hash,
        preflight=preflight_evidence,
        verification=verification,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
