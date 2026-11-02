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

# infra/sql/migrate.py -> repo root (parents[2]) holds Scripts/_sql_env.py.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Scripts"))
from _sql_env import connect as sql_connect  # noqa: E402
from _sql_env import to_pyodbc  # noqa: E402


@dataclass(frozen=True)
class Migration:
    name: str
    checksum: str
    content: str


# Transaction control is refused at a line start or after a statement terminator, so
# a one-line ``BEGIN TRANSACTION; ...; COMMIT;`` cannot commit independently.
_FORBIDDEN_BATCH = re.compile(
    r"(?im)(?:^|;)\s*(?:BEGIN\s+(?:DISTRIBUTED\s+)?TRAN(?:SACTION)?|COMMIT|ROLLBACK"
    r"|BULK\s+INSERT)\b"
)

# First keyword a T-SQL batch may open with. Anything else (prose, another dialect's
# command, a truncated file) is rejected before any connection is attempted.
_STATEMENT_KEYWORDS = frozenset(
    {
        "ALTER",
        "BEGIN",
        "CREATE",
        "DECLARE",
        "DELETE",
        "DENY",
        "DISABLE",
        "DROP",
        "ENABLE",
        "EXEC",
        "EXECUTE",
        "GRANT",
        "IF",
        "INSERT",
        "MERGE",
        "PRINT",
        "RAISERROR",
        "RETURN",
        "REVOKE",
        "SELECT",
        "SET",
        "THROW",
        "TRUNCATE",
        "UPDATE",
        "USE",
        "WAITFOR",
        "WHILE",
        "WITH",
    }
)


class ParseError(ValueError):
    """A batch is not lexically well-formed T-SQL. Messages never carry script text."""


def check_batch(batch: str) -> bool:
    """Structural T-SQL check for the offline dry run.

    Returns ``True`` when the batch contains a statement and ``False`` when it holds
    only comments, whitespace or statement terminators.

    Verifies that string literals, quoted and bracketed identifiers and block comments
    terminate, parentheses balance, and the batch opens with a T-SQL statement keyword.
    It is deliberately not a full grammar: SQL Server validates complete syntax when the
    batch is applied, and a partial grammar would reject valid production T-SQL.
    """
    depth = 0
    first_word = None
    i, n = 0, len(batch)
    while i < n:
        ch = batch[i]
        nxt = batch[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            end = batch.find("\n", i)
            i = n if end < 0 else end + 1
            continue
        if ch == "/" and nxt == "*":
            nesting, i = 1, i + 2
            while i < n and nesting:
                if batch.startswith("/*", i):
                    nesting, i = nesting + 1, i + 2
                elif batch.startswith("*/", i):
                    nesting, i = nesting - 1, i + 2
                else:
                    i += 1
            if nesting:
                raise ParseError("Unterminated block comment")
            continue
        if ch in "'\"[":
            close = "]" if ch == "[" else ch
            i += 1
            while True:
                if i >= n:
                    raise ParseError("Unterminated string literal or quoted identifier")
                if batch[i] == close:
                    if i + 1 < n and batch[i + 1] == close:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            if first_word is None:
                first_word = ""
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ParseError("Unbalanced parentheses")
        elif first_word is None and (ch.isalpha() or ch in "_@#"):
            start = i
            while i < n and (batch[i].isalnum() or batch[i] in "_@#$"):
                i += 1
            first_word = batch[start:i]
            continue
        elif first_word is None and not ch.isspace() and ch != ";":
            first_word = ""
        i += 1
    if depth != 0:
        raise ParseError("Unbalanced parentheses")
    if first_word is None:
        return False
    if first_word.upper() not in _STATEMENT_KEYWORDS:
        raise ParseError("Batch does not begin with a T-SQL statement")
    return True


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
        has_statement = False
        for batch in batches:
            if _FORBIDDEN_BATCH.search(batch):
                raise ValueError(
                    "The runner owns transactions; bulk-copy requires a separate data-import workflow"
                )
            has_statement = check_batch(batch) or has_statement
        if not has_statement:
            raise ValueError("Empty migration script")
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
            cursor.execute(
                """
                IF OBJECT_ID(N'migrations.sql_migration_history', 'U') IS NULL
                CREATE TABLE migrations.sql_migration_history (
                    migration_name nvarchar(450) PRIMARY KEY,
                    checksum nvarchar(64) NOT NULL,
                    applied_at datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
                    applied_by nvarchar(128) NOT NULL DEFAULT suser_name()
                )
            """
            )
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
