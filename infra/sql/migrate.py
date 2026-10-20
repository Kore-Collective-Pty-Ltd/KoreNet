"""Execute an explicitly selected SQL Server migration batch atomically.

The T-SQL files beside this runner are applied verbatim: statements are split
on ``GO`` batch separators and each file runs inside a single transaction.
Credentials come from an ODBC/ADO connection string via
``KORENET_SQL_CONNECTION_STRING``/``SQL_CONNECTION_STRING`` or ``--connection-string``.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from _sql_env import connect as sql_connect, to_pyodbc  # noqa: E402


@dataclass(frozen=True)
class Migration:
    name: str
    checksum: str
    content: str


_FORBIDDEN_BATCH = re.compile(
    r"(?im)^\s*(?:BEGIN\s+TRAN|COMMIT|ROLLBACK|BULK\s+INSERT)\b"
)


def load_migrations(directory: Path) -> list[Migration]:
    if not directory.is_dir():
        raise ValueError("Migration directory does not exist")
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        raw = path.read_bytes()
        content = raw.decode("utf-8-sig")
        batches = [
            batch.strip()
            for batch in re.split(r"(?im)^\s*GO\s*$", content)
            if batch.strip()
        ]
        if not batches:
            raise ValueError("Empty migration script")
        for batch in batches:
            if _FORBIDDEN_BATCH.search(batch):
                raise ValueError(
                    "The runner owns transactions; bulk-copy requires a separate data-import workflow"
                )
        migrations.append(
            Migration(path.name, hashlib.sha256(raw).hexdigest(), content)
        )
    if not migrations:
        raise ValueError("No migration scripts found")
    return migrations


def apply_migrations(
    migrations: list[Migration], connection_string: str, expected_database: str
) -> dict:
    if not migrations or not expected_database.strip():
        raise ValueError("Migrations and an expected database are required")
    applied, skipped = [], []
    connection = sql_connect(to_pyodbc(connection_string), autocommit=False, timeout=15)
    try:
        with connection:
            cursor = connection.cursor()
            cursor.execute("SELECT DB_NAME()")
            if cursor.fetchone()[0] != expected_database:
                raise ValueError(
                    "Connected database does not match the reviewed target"
                )
            cursor.execute("SET LOCK_TIMEOUT 15000")
            cursor.execute(
                "DECLARE @r int;"
                " EXEC @r = sp_getapplock @Resource = N'sql-migrations',"
                " @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 300000;"
                " SELECT @r"
            )
            if cursor.fetchone()[0] < 0:
                raise ValueError("Migration batch lock could not be acquired")
            cursor.execute(
                "IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'migrations')"
                " EXEC (N'CREATE SCHEMA migrations')"
            )
            cursor.execute("""
                IF OBJECT_ID(N'migrations.sql_migration_history', 'U') IS NULL
                CREATE TABLE migrations.sql_migration_history (
                    migration_name nvarchar(450) PRIMARY KEY,
                    checksum nvarchar(64) NOT NULL,
                    applied_at datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
                    applied_by nvarchar(128) NOT NULL DEFAULT suser_name()
                )
            """)
            for migration in migrations:
                cursor.execute(
                    "SELECT checksum FROM migrations.sql_migration_history WHERE migration_name = ?",
                    (migration.name,),
                )
                previous = cursor.fetchone()
                if previous:
                    if previous[0] != migration.checksum:
                        raise ValueError(
                            "An applied migration has a different checksum"
                        )
                    skipped.append(migration.name)
                    continue
                for batch in re.split(r"(?im)^\s*GO\s*$", migration.content):
                    if batch.strip():
                        cursor.execute(batch)
                cursor.execute(
                    """
                    INSERT INTO migrations.sql_migration_history (migration_name, checksum)
                    VALUES (?, ?)
                """,
                    (migration.name, migration.checksum),
                )
                applied.append(migration.name)
    finally:
        connection.close()
    return {
        "status": "BATCH_COMMITTED",
        "applied": applied,
        "skipped": skipped,
        "dataParityVerified": False,
        "scope": "Selected SQL Server scripts only; existing source-system history is not inferred.",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-p", "--migration-path", type=Path, required=True)
    parser.add_argument(
        "-c",
        "--connection-string",
        default=os.getenv("KORENET_SQL_CONNECTION_STRING")
        or os.getenv("SQL_CONNECTION_STRING", ""),
        help="ODBC/ADO SQL Server connection string; prefer env vars over inline credentials",
    )
    parser.add_argument("--expected-database", required=True)
    parser.add_argument("-d", "--dry-run", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    correlation_id = str(uuid4())
    try:
        migrations = load_migrations(args.migration_path)
        if args.dry_run:
            result = {
                "status": "PARSED_ONLY",
                "databaseAccessed": False,
                "dataParityVerified": False,
                "scripts": [
                    {"name": item.name, "sha256": item.checksum} for item in migrations
                ],
            }
        else:
            result = apply_migrations(
                migrations, args.connection_string, args.expected_database
            )
        result.update(
            eventType="migration.batch.result",
            source="korenet-sql-migrations",
            severity="LOW",
            correlationId=correlation_id,
            causationId=correlation_id,
            timestampUtc=datetime.now(timezone.utc).isoformat(),
        )
        print(json.dumps(result))
        return 0
    except Exception as error:
        print(
            json.dumps(
                {
                    "eventType": "migration.batch.failed",
                    "source": "korenet-sql-migrations",
                    "severity": "HIGH",
                    "correlationId": correlation_id,
                    "causationId": correlation_id,
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "errorType": type(error).__name__,
                    "sqlState": getattr(error, "sqlstate", None),
                    "status": "FAILED",
                    "dataParityVerified": False,
                }
            ),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
