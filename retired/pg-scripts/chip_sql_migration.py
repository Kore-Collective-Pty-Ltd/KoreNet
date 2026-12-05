"""Scoped chip-event migration to SQL Server; PostgreSQL is a read-only source."""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.


from __future__ import annotations

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)

import hashlib
import json
import os
import re
import struct
from datetime import datetime
from pathlib import Path
from typing import Any

MIGRATIONS = (
    Path("services") / "koreone-chip" / "schema" / "V001__chip_events.sql",
    Path("services") / "koreone-chip" / "schema" / "V002__chip_event_deliveries.sql",
)
SOURCE_BINDING = "KORECHIP_MIGRATION_SOURCE_PG_DSN"
SOURCE_QUERY = """SELECT aggregate_id, version, event_id, event_type, correlation_id,
                         occurred_at, envelope::text
                  FROM public.chip_events ORDER BY aggregate_id COLLATE "C", version"""
TARGET_QUERY = """SELECT aggregate_id, version, event_id, event_type, correlation_id,
                         CONVERT(nvarchar(40), occurred_at, 127), envelope
                  FROM dbo.chip_events ORDER BY aggregate_id, version"""
INSERT_QUERY = """INSERT INTO dbo.chip_events
                  (aggregate_id, version, event_id, event_type, correlation_id, occurred_at, envelope)
                  VALUES (?, ?, ?, ?, ?, ?, ?)"""


class MigrationError(RuntimeError):
    pass


class CommitOutcomeUnknown(MigrationError):
    pass


def migration_hashes(root: Path) -> list[str]:
    return [
        hashlib.sha256((root / path).read_bytes()).hexdigest() for path in MIGRATIONS
    ]


def validate_artifacts(root: Path, hashes: list[str]) -> list[str]:
    if hashes != migration_hashes(root):
        raise MigrationError("Chip SQL migration artifact hashes differ from approval")
    scripts = [(root / path).read_text(encoding="utf-8-sig") for path in MIGRATIONS]
    for script in scripts:
        if re.search(
            r"\b(DROP|DELETE|UPDATE|TRUNCATE|MERGE|GRANT|REVOKE)\b", script, re.I
        ):
            raise MigrationError(
                "Chip migration contains an unapproved destructive or permission statement"
            )
    return scripts


def connect_sql(server: str, database: str):
    if not re.fullmatch(r"[a-z0-9-]+\.database\.windows\.net", server):
        raise MigrationError("An explicit Azure SQL Server hostname is required")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", database):
        raise MigrationError("An explicit SQL Server database is required")
    import pyodbc
    from azure.identity import DefaultAzureCredential

    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(
            "https://database.windows.net/.default"
        ).token.encode("utf-16-le")
        connection = pyodbc.connect(
            f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{server},1433;"
            f"Database={database};Encrypt=yes;TrustServerCertificate=no;",
            attrs_before={1256: struct.pack(f"<I{len(token)}s", len(token), token)},
            autocommit=True,
            timeout=30,
        )
        connection.timeout = 30
        return connection, credential
    except Exception:
        credential.close()
        raise


def read_postgres(host: str, database: str, max_events: int) -> list[tuple]:
    """The source transaction cannot issue DDL/DML or accept a different target."""
    import psycopg

    dsn = os.getenv(SOURCE_BINDING, "").strip()
    if not dsn:
        raise MigrationError(
            "The reviewed read-only PostgreSQL source binding is missing"
        )
    with psycopg.connect(dsn, sslmode="verify-full", connect_timeout=15) as connection:
        if connection.info.host != host or connection.info.dbname != database:
            raise MigrationError("PostgreSQL source identity differs from approval")
        with connection.transaction():
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            with connection.cursor() as cursor:
                cursor.execute(SOURCE_QUERY)
                rows = cursor.fetchmany(max_events + 1)
    if len(rows) > max_events:
        raise MigrationError("Chip source exceeds the approved event limit")
    validate_rows(rows)
    return [tuple(row) for row in rows]


def validate_rows(rows: list[tuple]) -> None:
    versions: dict[str, int] = {}
    event_ids: set[str] = set()
    for row in rows:
        if len(row) != 7:
            raise MigrationError("Chip source row has an unexpected shape")
        aggregate, version, event_id, event_type, correlation_id, occurred_at, raw = row
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or version != versions.get(aggregate, 0) + 1
        ):
            raise MigrationError(
                "Chip source contains duplicate versions or a stream gap"
            )
        if event_id in event_ids:
            raise MigrationError("Chip source contains duplicate event IDs")
        if not isinstance(raw, str):
            raise MigrationError(
                "Chip source must retain the original JSON envelope text"
            )
        try:
            envelope = json.loads(raw)
            for original_stamp in (envelope["occurredAt"], occurred_at):
                if not isinstance(original_stamp, str):
                    continue
                fraction = re.search(r"\.(\d+)", original_stamp)
                if fraction and any(digit != "0" for digit in fraction[1][6:]):
                    raise ValueError(
                        "Sub-microsecond target timestamp cannot be silently rounded"
                    )
            stamp = datetime.fromisoformat(envelope["occurredAt"])
            stored = (
                datetime.fromisoformat(occurred_at)
                if isinstance(occurred_at, str)
                else occurred_at
            )
        except (ValueError, KeyError, TypeError) as error:
            raise MigrationError(
                "Chip source has invalid JSON or timestamp evidence"
            ) from error
        if not isinstance(envelope, dict) or (
            envelope.get("aggregateId") != aggregate
            or envelope.get("eventId") != event_id
            or envelope.get("eventType") != event_type
            or envelope.get("correlationId") != correlation_id
        ):
            raise MigrationError(
                "Chip source columns disagree with the immutable envelope"
            )
        if (
            not isinstance(stored, datetime)
            or stamp.utcoffset() is None
            or stored.utcoffset() is None
            or stamp != stored
        ):
            raise MigrationError(
                "Chip source timestamp is missing a timezone or disagrees with its envelope"
            )
        if not all(
            isinstance(value, str) and value
            for value in (aggregate, event_id, event_type, correlation_id)
        ):
            raise MigrationError("Chip source identity fields are incomplete")
        versions[aggregate] = version
        event_ids.add(event_id)


def snapshot_hash(rows: list[tuple]) -> str:
    validate_rows(rows)
    document = [
        [
            *row[:5],
            row[5].isoformat() if isinstance(row[5], datetime) else row[5],
            row[6],
        ]
        for row in rows
    ]
    return hashlib.sha256(
        json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def assert_identity(connection: Any, server: str, database: str) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')), DB_NAME()"
        )
        actual_server, actual_database = cursor.fetchone()
        if (
            actual_server.lower() not in (server.lower(), server.split(".")[0].lower())
            or actual_database != database
        ):
            raise MigrationError("SQL Server target identity differs from approval")
    finally:
        cursor.close()


def read_target(connection: Any) -> list[tuple]:
    cursor = connection.cursor()
    try:
        cursor.execute(TARGET_QUERY)
        rows = [tuple(row) for row in cursor.fetchall()]
        validate_rows(rows)
        return rows
    finally:
        cursor.close()


def row_equal(source: tuple, target: tuple) -> bool:
    left_stamp = (
        datetime.fromisoformat(source[5]) if isinstance(source[5], str) else source[5]
    )
    right_stamp = (
        datetime.fromisoformat(target[5]) if isinstance(target[5], str) else target[5]
    )
    return (
        source[:5] == target[:5]
        and left_stamp == right_stamp
        and source[6] == target[6]
    )


def verify_import(source: list[tuple], target: list[tuple]) -> dict[str, int]:
    actual = {(row[0], row[1]): row for row in target}
    for row in source:
        observed = actual.get((row[0], row[1]))
        if observed is None or not row_equal(row, observed):
            raise MigrationError(
                "SQL target is missing or differs from an original chip event"
            )
    return {
        "sourceEvents": len(source),
        "verifiedEvents": len(source),
        "targetEvents": len(target),
    }


def apply_schema(connection: Any, scripts: list[str]) -> None:
    cursor = connection.cursor()
    try:
        for script in scripts:
            cursor.execute(script)
            while cursor.nextset():
                pass
        cursor.execute(
            "SELECT TOP (0) event_id, topic, published_at FROM dbo.chip_event_deliveries"
        )
    finally:
        cursor.close()


def verify_schema(connection: Any) -> None:
    expected = {
        "chip_event_deliveries": [
            ("event_id", "nvarchar", 256, False, "Latin1_General_100_BIN2"),
            ("topic", "nvarchar", 512, False, "Latin1_General_100_BIN2"),
            ("published_at", "datetimeoffset", 10, False, None),
        ],
    }
    cursor = connection.cursor()
    try:
        cursor.execute(
            """SELECT c.name, TYPE_NAME(c.user_type_id), c.max_length, c.is_nullable, c.collation_name
               FROM sys.columns c WHERE c.object_id = OBJECT_ID(N'dbo.chip_event_deliveries')
               ORDER BY c.column_id"""
        )
        if [tuple(row) for row in cursor.fetchall()] != expected[
            "chip_event_deliveries"
        ]:
            raise MigrationError(
                "Delivery receipt schema differs from the approved migration"
            )
        cursor.execute(
            """SELECT pc.name, rc.name FROM sys.foreign_key_columns f
               JOIN sys.columns pc ON pc.object_id = f.parent_object_id AND pc.column_id = f.parent_column_id
               JOIN sys.columns rc ON rc.object_id = f.referenced_object_id AND rc.column_id = f.referenced_column_id
               JOIN sys.foreign_keys k ON k.object_id = f.constraint_object_id
               WHERE f.parent_object_id = OBJECT_ID(N'dbo.chip_event_deliveries')
                 AND f.referenced_object_id = OBJECT_ID(N'dbo.chip_events')
                 AND k.is_disabled = 0 AND k.is_not_trusted = 0"""
        )
        if [tuple(row) for row in cursor.fetchall()] != [("event_id", "event_id")]:
            raise MigrationError(
                "Delivery receipt source-event foreign key is missing or invalid"
            )
        cursor.execute(
            """SELECT c.name FROM sys.indexes i
               JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
               JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
               WHERE i.object_id = OBJECT_ID(N'dbo.chip_event_deliveries') AND i.is_primary_key = 1
               ORDER BY ic.key_ordinal"""
        )
        if [row[0] for row in cursor.fetchall()] != ["event_id", "topic"]:
            raise MigrationError(
                "Delivery receipt composite identity is missing or invalid"
            )
    finally:
        cursor.close()


def import_rows(connection: Any, rows: list[tuple]) -> dict[str, int]:
    """Append only; never round, reserialize, update or delete an existing event."""
    validate_rows(rows)
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE; BEGIN TRANSACTION"
        )
        cursor.execute(
            TARGET_QUERY.replace(
                "FROM dbo.chip_events", "FROM dbo.chip_events WITH (UPDLOCK, HOLDLOCK)"
            )
        )
        existing = [tuple(row) for row in cursor.fetchall()]
        validate_rows(existing)
        by_version = {(row[0], row[1]): row for row in existing}
        by_id = {row[2]: row for row in existing}
        inserted = 0
        for row in rows:
            previous = by_version.get((row[0], row[1])) or by_id.get(row[2])
            if previous is not None:
                if not row_equal(row, previous):
                    raise MigrationError(
                        "Existing SQL chip event conflicts with its original source"
                    )
                continue
            stamp = row[5].isoformat() if isinstance(row[5], datetime) else row[5]
            cursor.execute(INSERT_QUERY, (*row[:5], stamp, row[6]))
            inserted += 1
        cursor.execute(TARGET_QUERY)
        verification = verify_import(rows, [tuple(row) for row in cursor.fetchall()])
        try:
            cursor.execute("COMMIT TRANSACTION")
        except Exception as error:
            raise CommitOutcomeUnknown(
                "Chip import commit outcome is unknown; reconcile before any retry"
            ) from error
        return {**verification, "insertedEvents": inserted}
    except CommitOutcomeUnknown:
        raise
    except Exception:
        cursor.execute("IF XACT_STATE() <> 0 ROLLBACK TRANSACTION")
        raise
    finally:
        cursor.close()
