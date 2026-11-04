"""SQL Server-only schema preparation for the KoreOne Chip deployment."""

from __future__ import annotations

import hashlib
import re
import struct
from pathlib import Path
from typing import Any

SERVER = "korenet-sql-san-prod.database.windows.net"
DATABASE = "KoreNetProd"
ARTIFACTS = (
    Path("services") / "koreone-chip" / "schema" / "V001__chip_events.sql",
    Path("services") / "koreone-chip" / "schema" / "V002__chip_event_deliveries.sql",
)
EXPECTED_COLUMNS = {
    "chip_events": [
        ("aggregate_id", "nvarchar", 256, False, 0),
        ("version", "int", 4, False, 0),
        ("event_id", "nvarchar", 256, False, 0),
        ("event_type", "nvarchar", 512, False, 0),
        ("correlation_id", "nvarchar", 512, False, 0),
        ("occurred_at", "datetimeoffset", 10, False, 7),
        ("envelope", "nvarchar", -1, False, 0),
    ],
    "chip_event_deliveries": [
        ("event_id", "nvarchar", 256, False, 0),
        ("topic", "nvarchar", 512, False, 0),
        ("published_at", "datetimeoffset", 10, False, 7),
    ],
}


class SqlPreparationError(RuntimeError):
    pass


def artifact_hashes(root: Path) -> list[str]:
    return [
        hashlib.sha256((root / name).read_bytes()).hexdigest() for name in ARTIFACTS
    ]


def approved_scripts(root: Path, expected: object) -> list[str]:
    if expected != artifact_hashes(root):
        raise SqlPreparationError(
            "SQL schema artifacts differ from the approved hashes"
        )
    scripts = [(root / name).read_text(encoding="utf-8-sig") for name in ARTIFACTS]
    if any(
        re.search(r"\b(DROP|DELETE|UPDATE|TRUNCATE|MERGE|GRANT|REVOKE)\b", script, re.I)
        for script in scripts
    ):
        raise SqlPreparationError(
            "Only the additive chip SQL schema artifacts are allowed"
        )
    return scripts


def connect():
    import pyodbc
    from azure.identity import DefaultAzureCredential

    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(
            "https://database.windows.net/.default"
        ).token.encode("utf-16-le")
        connection = pyodbc.connect(
            "Driver={ODBC Driver 18 for SQL Server};"
            f"Server=tcp:{SERVER},1433;Database={DATABASE};"
            "Encrypt=yes;TrustServerCertificate=no;",
            attrs_before={1256: struct.pack(f"<I{len(token)}s", len(token), token)},
            autocommit=True,
            timeout=30,
        )
        connection.timeout = 30
        return connection, credential
    except Exception:
        credential.close()
        raise


def inspect(connection: Any) -> dict:
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT CONVERT(nvarchar(128),SERVERPROPERTY('ServerName')),DB_NAME(),"
            "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION'),"
            "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CREATE TABLE'),"
            "HAS_PERMS_BY_NAME(N'dbo','SCHEMA','ALTER')"
        )
        server, database, visible, create_table, alter_schema = cursor.fetchone()
        if server.lower() not in (SERVER, SERVER.split(".")[0]) or database != DATABASE:
            raise SqlPreparationError(
                "SQL target identity differs from the fixed deployment target"
            )
        if visible != 1:
            raise SqlPreparationError(
                "SQL metadata visibility is required; hidden objects are not absent objects"
            )
        missing = []
        for table, expected in EXPECTED_COLUMNS.items():
            cursor.execute(
                """SELECT c.name,TYPE_NAME(c.user_type_id),c.max_length,c.is_nullable,c.scale,c.collation_name
                   FROM sys.columns c WHERE c.object_id=OBJECT_ID(?) ORDER BY c.column_id""",
                (f"dbo.{table}",),
            )
            columns = [tuple(row) for row in cursor.fetchall()]
            actual = [row[:5] for row in columns]
            if not actual:
                missing.append(table)
            elif actual != expected:
                raise SqlPreparationError(
                    "An existing chip SQL table differs from the approved column contract"
                )
            identity_columns = (
                {"aggregate_id", "event_id"}
                if table == "chip_events"
                else {"event_id", "topic"}
            )
            if any(
                row[0] in identity_columns and row[5] != "Latin1_General_100_BIN2"
                for row in columns
            ):
                raise SqlPreparationError(
                    "Chip SQL identity collation would alter case-sensitive identities"
                )
        if missing and (create_table != 1 or alter_schema != 1):
            raise SqlPreparationError(
                "The execution identity lacks the approved additive schema permissions"
            )
        return {"server": server, "database": database, "missingTables": missing}
    finally:
        cursor.close()


def verify_keys(connection: Any) -> None:
    cursor = connection.cursor()
    try:
        for table, expected in (
            ("dbo.chip_events", ["aggregate_id", "version"]),
            ("dbo.chip_event_deliveries", ["event_id", "topic"]),
        ):
            cursor.execute(
                """SELECT c.name FROM sys.indexes i
                   JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
                   JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
                   WHERE i.object_id=OBJECT_ID(?) AND i.is_primary_key=1 AND i.is_disabled=0
                   ORDER BY ic.key_ordinal""",
                (table,),
            )
            if [row[0] for row in cursor.fetchall()] != expected:
                raise SqlPreparationError("Chip SQL primary key verification failed")
        cursor.execute(
            """SELECT pc.name,rc.name FROM sys.foreign_key_columns f
               JOIN sys.columns pc ON pc.object_id=f.parent_object_id AND pc.column_id=f.parent_column_id
               JOIN sys.columns rc ON rc.object_id=f.referenced_object_id AND rc.column_id=f.referenced_column_id
               JOIN sys.foreign_keys k ON k.object_id=f.constraint_object_id
               WHERE f.parent_object_id=OBJECT_ID(N'dbo.chip_event_deliveries')
                 AND f.referenced_object_id=OBJECT_ID(N'dbo.chip_events')
                 AND k.is_disabled=0 AND k.is_not_trusted=0"""
        )
        if [tuple(row) for row in cursor.fetchall()] != [("event_id", "event_id")]:
            raise SqlPreparationError(
                "Chip delivery receipt foreign key verification failed"
            )
        cursor.execute(
            """SELECT i.index_id,c.name,ic.key_ordinal FROM sys.indexes i
               JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
               JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
               WHERE i.object_id=OBJECT_ID(N'dbo.chip_events') AND i.is_unique=1
                 AND i.is_disabled=0 AND i.has_filter=0 AND ic.key_ordinal>0
               ORDER BY i.index_id,ic.key_ordinal"""
        )
        unique_keys: dict[int, list[str]] = {}
        for index_id, name, _ in cursor.fetchall():
            unique_keys.setdefault(index_id, []).append(name)
        if ["event_id"] not in unique_keys.values():
            raise SqlPreparationError(
                "Chip event IDs lack an enabled, unfiltered unique key"
            )
    finally:
        cursor.close()


def prepare(connection: Any, scripts: list[str], *, execute: bool) -> dict:
    before = inspect(connection)
    if not before["missingTables"]:
        verify_keys(connection)
    if before["missingTables"] and execute:
        cursor = connection.cursor()
        try:
            for script in scripts:
                cursor.execute(script)
                while cursor.nextset():
                    pass
        finally:
            cursor.close()
    after = inspect(connection) if execute else before
    if not after["missingTables"]:
        verify_keys(connection)
    if execute and after["missingTables"]:
        raise SqlPreparationError(
            "Chip SQL schema remains incomplete after additive preparation"
        )
    return {**after, "applied": execute, "tablesRequested": before["missingTables"]}


def event_count(connection: Any) -> int:
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT COUNT_BIG(*) FROM dbo.chip_events")
        value = cursor.fetchone()[0]
        if type(value) is not int or value < 0:
            raise SqlPreparationError(
                "SQL chip event count is unavailable or malformed"
            )
        return value
    finally:
        cursor.close()
