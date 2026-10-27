"""Executor-only runtime for the fixed KoreID foundation migration."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID

import psycopg2
from psycopg2.extensions import parse_dsn

from koreid_foundation_migration import RUNBOOK_ID, migrate, validate_plan


CONNECTION_ENVIRONMENT = {
    "host": "PGHOST", "port": "PGPORT", "dbname": "PGDATABASE", "user": "PGUSER",
    "password": "PGPASSWORD", "sslmode": "PGSSLMODE", "sslrootcert": "PGSSLROOTCERT",
    "sslcert": "PGSSLCERT", "sslkey": "PGSSLKEY",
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


def connection_settings(dsn: str, host: str, database: str) -> dict:
    settings = parse_dsn(dsn)
    if settings.get("host") != host or settings.get("dbname") != database:
        raise ValueError("Configured database does not match the approved target")
    if settings.get("sslmode") != "verify-full":
        raise ValueError("KoreID migration requires hostname-verified PostgreSQL TLS")
    if any(key in settings for key in ("hostaddr", "service", "options", "passfile")):
        raise ValueError("Indirect database routing is not supported")
    if settings.keys() - CONNECTION_ENVIRONMENT.keys():
        raise ValueError("Unsupported database options cannot be preserved in snapshot creation")
    if not settings.get("user") or settings.get("port", "5432") != "5432":
        raise ValueError("Explicit database user and managed PostgreSQL port are required")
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
        print(json.dumps({"type": "authorize", "parameters": plan, "correlationId": correlation_id}), flush=True)
        response = json.loads(sys.stdin.readline())
        return isinstance(response, dict) and response == {"allowed": True} and response.get("allowed") is True

    def connect(self, host: str, database: str):
        dsn = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
        if not dsn:
            raise ValueError("Managed PostgreSQL configuration is required")
        self.settings = connection_settings(dsn, host, database)
        for key in tuple(os.environ):
            if key.startswith("PG"):
                del os.environ[key]
        self.connection = psycopg2.connect(**self.settings, connect_timeout=15)
        return self.connection

    def snapshot(self, plan: dict, correlation_id: str) -> dict:
        if self.connection is None:
            raise ValueError("Snapshot requires the locked migration connection")
        configured_root = os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "")
        if not configured_root:
            raise ValueError("Persistent executor evidence storage is required")
        root = Path(configured_root)
        if not root.is_absolute() or not root.is_dir() or root.is_symlink() or root.resolve() != root:
            raise ValueError("Evidence root must be an existing non-symlink absolute directory")
        directory = root / f"koreid-foundation-{UUID(correlation_id)}"
        directory.mkdir(mode=0o700)
        self.snapshot_directory = directory
        artifact = directory / "before.dump"
        descriptor = os.open(artifact, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(descriptor)
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT pg_export_snapshot(), EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'koreid')")
            snapshot_id, schema_exists = cursor.fetchone()
        command = ["pg_dump", "--format=custom", "--no-owner", "--no-privileges",
                   "--snapshot", snapshot_id, "--file", str(artifact)]
        if schema_exists:
            command.extend(["--schema", "koreid"])
        else:
            command.append("--schema-only")
        environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
        for key, value in self.settings.items():
            environment[CONNECTION_ENVIRONMENT[key]] = value
        environment["PGCONNECT_TIMEOUT"] = "15"
        try:
            dumped = subprocess.run(command, env=environment, capture_output=True, timeout=120, check=False)
            if dumped.returncode != 0 or artifact.stat().st_size == 0:
                raise RuntimeError("Database snapshot failed; raw diagnostics withheld")
            inspected = subprocess.run(["pg_restore", "--list", str(artifact)], env=environment,
                                       capture_output=True, timeout=30, check=False)
            if inspected.returncode != 0:
                raise RuntimeError("Snapshot archive validation failed")
            decoded = subprocess.run(["pg_restore", "--file", os.devnull, str(artifact)], env=environment,
                                     capture_output=True, timeout=120, check=False)
            if decoded.returncode != 0:
                raise RuntimeError("Snapshot archive could not be fully decoded")
            digest = sha256_file(artifact)
            if sha256_file(artifact) != digest:
                raise RuntimeError("Snapshot changed during verification")
            receipt = {"verified": True, "database": plan["expectedDatabase"], "host": plan["expectedHost"],
                       "correlationId": correlation_id, "sha256": digest, "artifactUri": artifact.as_uri(),
                       "schemaExisted": bool(schema_exists), "verification": "archive-readable-and-hash-checked"}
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
        if not isinstance(request, dict) or set(request) != {"parameters", "correlationId"}:
            raise ValueError("Invalid executor migration request")
        root = Path(__file__).resolve().parents[2]
        plan, _ = validate_plan(request["parameters"], root)
        runtime = MigrationRuntime(plan, request["correlationId"])
        result = migrate(plan, runtime.correlation_id, root, connect=runtime.connect,
                         snapshot=runtime.snapshot, authorize=runtime.authorize)
        print(json.dumps({"type": "result", "result": result}), flush=True)
        return 0
    except Exception as error:
        print(json.dumps({"type": "error", "runbookId": RUNBOOK_ID, "code": type(error).__name__,
                          "message": "KoreID migration failed; raw diagnostics withheld"}), flush=True)
        return 1
    finally:
        if runtime is not None:
            runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())