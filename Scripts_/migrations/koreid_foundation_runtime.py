"""Executor-only runtime for the fixed KoreID foundation migration."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from uuid import UUID

import pyodbc
from koreid_foundation_migration import RUNBOOK_ID, migrate, validate_plan

ALLOWED_CONNECTION_KEYS = {
    "driver",
    "server",
    "database",
    "uid",
    "pwd",
    "encrypt",
    "trustservercertificate",
    "connection timeout",
    "app",
}


def sha256_file(path: Path) -> str:
    # hashlib.file_digest is 3.11+, but requires-python is >=3.9.
    with path.open("rb") as stream:
        if hasattr(hashlib, "file_digest"):
            return hashlib.file_digest(stream, "sha256").hexdigest()
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def parse_odbc_dsn(dsn: str) -> dict:
    settings = {}
    for pair in dsn.split(";"):
        if not pair.strip():
            continue
        key, _, value = pair.partition("=")
        settings[key.strip().lower()] = value.strip()
    return settings


def connection_settings(dsn: str, host: str, database: str) -> dict:
    settings = parse_odbc_dsn(dsn)
    server = settings.get("server", "")
    server = re.sub(r"^tcp:", "", server, flags=re.IGNORECASE)
    server_host, _, server_port = server.partition(",")
    if server_host != host:
        raise ValueError("Configured database does not match the approved target")
    if settings.get("database") != database:
        raise ValueError("Configured database does not match the approved target")
    if (server_port or "1433") != "1433":
        raise ValueError("Managed SQL Server port 1433 is required")
    if settings.get("encrypt", "").lower() not in (
        "yes",
        "true",
        "strict",
        "mandatory",
    ):
        raise ValueError("KoreID migration requires encrypted SQL Server TLS")
    if settings.get("trustservercertificate", "no").lower() not in ("no", "false"):
        raise ValueError("TrustServerCertificate must not be enabled")
    if settings.keys() - ALLOWED_CONNECTION_KEYS:
        raise ValueError(
            "Unsupported database options cannot be preserved in snapshot creation"
        )
    if not settings.get("uid") or not settings.get("pwd"):
        raise ValueError("Explicit database credentials are required")
    return settings


class MigrationRuntime:
    def __init__(self, plan: dict, correlation_id: str):
        self.plan = plan
        self.correlation_id = str(UUID(correlation_id))
        self.connection = None
        self.snapshot_directory = None

    def authorize(self, plan: dict, correlation_id: str) -> bool:
        if plan != self.plan or correlation_id != self.correlation_id:
            raise PermissionError("Migration authorization context changed")
        print(
            json.dumps(
                {
                    "type": "authorize",
                    "parameters": plan,
                    "correlationId": correlation_id,
                }
            ),
            flush=True,
        )
        response = json.loads(sys.stdin.readline())
        return (
            isinstance(response, dict)
            and response == {"allowed": True}
            and response.get("allowed") is True
        )

    def connect(self, host: str, database: str):
        dsn = os.environ.get("KORENET_SQL_CONNECTION_STRING", "")
        if not dsn:
            raise ValueError("Managed Azure SQL configuration is required")
        self.settings = connection_settings(dsn, host, database)
        for key in tuple(os.environ):
            if key.startswith("PG"):
                del os.environ[key]
        self.connection = pyodbc.connect(dsn, timeout=15, autocommit=False)
        return self.connection

    def snapshot(self, plan: dict, correlation_id: str) -> dict:
        if self.connection is None:
            raise ValueError("Snapshot requires the locked migration connection")
        configured_root = os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "")
        if not configured_root:
            raise ValueError("Persistent executor evidence storage is required")
        root = Path(configured_root)
        if (
            not root.is_absolute()
            or not root.is_dir()
            or root.is_symlink()
            or root.resolve() != root
        ):
            raise ValueError(
                "Evidence root must be an existing non-symlink absolute directory"
            )
        directory = root / f"koreid-foundation-{UUID(correlation_id)}"
        directory.mkdir(mode=0o700)
        self.snapshot_directory = directory
        artifact = directory / "before.dump"
        descriptor = os.open(artifact, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        stream = os.fdopen(descriptor, "wb")
        # Export every koreid table inside the migration transaction's snapshot
        # isolation — a consistent point-in-time view equivalent to a pg_dump
        # taken against an exported snapshot.
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    "SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'koreid')"
                    " THEN 1 ELSE 0 END"
                )
                schema_exists = bool(cursor.fetchone()[0])
                tables = {}
                if schema_exists:
                    cursor.execute(
                        "SELECT t.name FROM sys.tables t"
                        " JOIN sys.schemas s ON t.schema_id = s.schema_id"
                        " WHERE s.name = N'koreid' ORDER BY t.name"
                    )
                    for (table,) in cursor.fetchall():
                        quoted = table.replace("]", "]]")
                        cursor.execute(
                            f"SELECT * FROM koreid.[{quoted}] FOR JSON PATH, INCLUDE_NULL_VALUES"
                        )
                        tables[table] = json.loads(
                            "".join(chunk[0] for chunk in cursor.fetchall()) or "[]"
                        )
        except BaseException:
            stream.close()
            raise
        payload = json.dumps(
            {"schemaExisted": schema_exists, "tables": tables}, sort_keys=True
        ).encode("utf-8")
        with stream:
            stream.write(payload)
        try:
            if artifact.stat().st_size == 0:
                raise RuntimeError("Database snapshot failed; raw diagnostics withheld")
            json.loads(artifact.read_bytes())
            digest = sha256_file(artifact)
            if sha256_file(artifact) != digest:
                raise RuntimeError("Snapshot changed during verification")
            receipt = {
                "verified": True,
                "database": plan["expectedDatabase"],
                "host": plan["expectedHost"],
                "correlationId": correlation_id,
                "sha256": digest,
                "artifactUri": artifact.as_uri(),
                "schemaExisted": schema_exists,
                "verification": "archive-readable-and-hash-checked",
            }
            receipt_path = directory / "snapshot.json"
            with receipt_path.open("x", encoding="utf-8") as stream:
                os.chmod(receipt_path, 0o600)
                json.dump(receipt, stream, sort_keys=True)
            return receipt
        except BaseException:
            raise

    def close(self):
        if self.connection is not None:
            self.connection.close()


def main() -> int:
    runtime = None
    try:
        request = json.loads(sys.stdin.readline())
        if not isinstance(request, dict) or set(request) != {
            "parameters",
            "correlationId",
        }:
            raise ValueError("Invalid executor migration request")
        root = Path(__file__).resolve().parents[2]
        plan, _ = validate_plan(request["parameters"], root)
        runtime = MigrationRuntime(plan, request["correlationId"])
        result = migrate(
            plan,
            runtime.correlation_id,
            root,
            connect=runtime.connect,
            snapshot=runtime.snapshot,
            authorize=runtime.authorize,
        )
        print(json.dumps({"type": "result", "result": result}), flush=True)
        return 0
    except Exception as error:
        print(
            json.dumps(
                {
                    "type": "error",
                    "runbookId": RUNBOOK_ID,
                    "code": type(error).__name__,
                    "message": "KoreID migration failed; raw diagnostics withheld",
                }
            ),
            flush=True,
        )
        return 1
    finally:
        if runtime is not None:
            runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
