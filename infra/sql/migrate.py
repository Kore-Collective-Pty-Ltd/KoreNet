"""Execute an explicitly selected PostgreSQL migration batch atomically.

The original T-SQL files beside this runner are retained source artifacts, not
automatically translated migrations. Supply a reviewed PostgreSQL directory.
Use libpq service configuration or environment variables for credentials.
"""

import argparse
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import psycopg2
from pglast import ast, parse_sql


@dataclass(frozen=True)
class Migration:
    name: str
    checksum: str
    content: str


def load_migrations(directory: Path) -> list[Migration]:
    if not directory.is_dir():
        raise ValueError("Migration directory does not exist")
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        raw = path.read_bytes()
        content = raw.decode("utf-8-sig")
        statements = parse_sql(content)
        if not statements:
            raise ValueError("Empty migration script")
        if any(
            isinstance(statement.stmt, (ast.TransactionStmt, ast.CopyStmt))
            for statement in statements
        ):
            raise ValueError(
                "The runner owns transactions; COPY requires a separate data-import workflow"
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
    connection = psycopg2.connect(
        connection_string,
        application_name="korenet-postgres-migrations",
        connect_timeout=15,
    )
    try:
        with connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database()")
                if cursor.fetchone()[0] != expected_database:
                    raise ValueError(
                        "Connected database does not match the reviewed target"
                    )
                cursor.execute("SET LOCAL lock_timeout = '15s'")
                cursor.execute("SET LOCAL statement_timeout = '300s'")
                cursor.execute("SELECT pg_advisory_xact_lock(777777)")
                cursor.execute("CREATE SCHEMA IF NOT EXISTS migrations")
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS migrations.postgres_migration_history (
                        migration_name text PRIMARY KEY,
                        checksum varchar(64) NOT NULL,
                        applied_at timestamptz NOT NULL DEFAULT clock_timestamp(),
                        applied_by text NOT NULL DEFAULT current_user
                    )
                """
                )
                for migration in migrations:
                    cursor.execute(
                        "SELECT checksum FROM migrations.postgres_migration_history WHERE migration_name = %s",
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
                    cursor.execute(migration.content)
                    cursor.execute(
                        """
                        INSERT INTO migrations.postgres_migration_history (migration_name, checksum)
                        VALUES (%s, %s)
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
        "scope": "Selected PostgreSQL scripts only; existing source-system history is not inferred.",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-p", "--migration-path", type=Path, required=True)
    parser.add_argument(
        "-c",
        "--connection-string",
        default=os.getenv("KORENET_PG_MIGRATION_DSN", ""),
        help="libpq DSN; prefer PGSERVICE or KORENET_PG_MIGRATION_DSN instead of inline credentials",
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
            source="korenet-postgres-migrations",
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
                    "source": "korenet-postgres-migrations",
                    "severity": "HIGH",
                    "correlationId": correlation_id,
                    "causationId": correlation_id,
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "errorType": type(error).__name__,
                    "sqlState": getattr(error, "pgcode", None),
                    "status": "FAILED",
                    "dataParityVerified": False,
                }
            ),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
