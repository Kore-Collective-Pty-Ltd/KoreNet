#!/usr/bin/env python3
"""KoreAcademy persistent learner-progress + credential store.

This module provides a single durable home for KoreAcademy learner state
(enrollments, exam attempts and issued credentials) that the Flask portal in
``app.py`` keeps only in volatile in-memory dicts today.

Design goals (see AGENTS.md):

* **Zero required configuration to import.** Importing this module never reads
  required env, never connects to anything and never raises. A process can
  ``import store`` with no database driver installed and no env set.
* **MSSQL in production.** The SQL connection selects ``MssqlLearnerStore``.
  Production without SQL and legacy-only configuration fail closed. SQL
  operation failures never switch to volatile state.
* **No secrets / no extra PII.** Only the learner email already present in the
  ``app.py`` credential records is persisted; nothing else.

Credential semantics mirror ``app.py._issue_credential`` exactly: credentials
are idempotent per ``(email, course_id)`` and the best (highest) score wins,
with ties resolved in favour of the newest record.

Public symbols:

* ``get_store() -> LearnerStore`` -- module-level singleton selected by env.
* ``LearnerStore`` -- the thread-safe in-memory implementation.
* ``SqlLearnerStore`` -- pyodbc/SQL Server learner store (legacy direct path;
  the production factory selects ``mssql_store.MssqlLearnerStore``).
* ``PostgresLearnerStore`` -- deprecated alias for ``SqlLearnerStore``.
"""

from __future__ import annotations

import os
import re
import struct
import threading
import time
from typing import Any, Dict, List, Optional

# Structured, correlation-aware logging is best-effort. The portal must keep
# working even if the observability module is unavailable, so the import is
# guarded and every log call routes through ``_log_*`` helpers that never raise.
try:  # pragma: no cover - exercised only when observability is present
    from korenet_observability import KoreSovereignLogger

    _LOGGER: Optional["KoreSovereignLogger"] = KoreSovereignLogger("koreacademy-store")
except Exception:  # pragma: no cover - degrade silently
    _LOGGER = None

__all__ = ["get_store", "LearnerStore", "SqlLearnerStore", "PostgresLearnerStore"]

_SQL_SCHEMA = "koreacademy"
_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256  # SQL_COPT_SS_ACCESS_TOKEN

# Canonical credential record column order (matches app.py record keys).
_CREDENTIAL_COLUMNS = (
    "course_id",
    "title",
    "track_name",
    "credential",
    "credential_id",
    "score",
    "issued",
    "lick",
    "email",
)


def _log_warning(
    message: str, operation: str, correlation_id: Optional[str] = None, **ctx: Any
) -> None:
    if _LOGGER is None:
        return
    try:
        _LOGGER.warning(
            message, operation=operation, correlationId=correlation_id, **ctx
        )
    except Exception:
        pass


def _log_info(
    message: str, operation: str, correlation_id: Optional[str] = None, **ctx: Any
) -> None:
    if _LOGGER is None:
        return
    try:
        _LOGGER.info(message, operation=operation, correlationId=correlation_id, **ctx)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# In-memory implementation (thread-safe)                                       #
# --------------------------------------------------------------------------- #
class LearnerStore:
    """Thread-safe in-memory learner-progress + credential store.

    Mirrors the data the Flask portal keeps in module-level dicts, but behind a
    stable API so the persistence backend can be swapped without touching the
    portal. All mutating operations take a single re-entrant-free ``Lock``.
    """

    backend = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # email -> { course_id: record }
        self._credentials: Dict[str, Dict[str, Dict[str, Any]]] = {}
        # email -> set(course_id)
        self._enrollments: Dict[str, set] = {}
        # email -> set(course_id) that has at least one passing attempt
        self._passed: Dict[str, set] = {}
        # email -> attempt count
        self._attempts: Dict[str, int] = {}
        # every email ever seen on any write path
        self._learners: set = set()

    # -- writes ------------------------------------------------------------- #
    def record_enrollment(
        self, email: str, course_id: str, *, correlation_id: Optional[str] = None
    ) -> None:
        with self._lock:
            self._learners.add(email)
            self._enrollments.setdefault(email, set()).add(course_id)

    def record_attempt(
        self,
        email: str,
        course_id: str,
        score: int,
        passed: bool,
        *,
        correlation_id: Optional[str] = None,
    ) -> None:
        with self._lock:
            self._learners.add(email)
            self._attempts[email] = self._attempts.get(email, 0) + 1
            if passed:
                self._passed.setdefault(email, set()).add(course_id)

    def save_credential(self, email: str, record: Dict[str, Any]) -> Dict[str, Any]:
        """Persist a credential idempotently, keeping the best score.

        Ties favour the newest record, matching ``app.py._issue_credential``.
        Returns the record that is now authoritative for ``(email, course_id)``.
        """
        course_id = record["course_id"]
        score = int(record.get("score", 0) or 0)
        stored = dict(record)
        with self._lock:
            self._learners.add(email)
            user_creds = self._credentials.setdefault(email, {})
            existing = user_creds.get(course_id)
            if not existing or score >= int(existing.get("score", 0) or 0):
                user_creds[course_id] = stored
                return dict(stored)
            return dict(existing)

    # -- reads -------------------------------------------------------------- #
    def get_credentials(self, email: str) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {
                cid: dict(rec) for cid, rec in self._credentials.get(email, {}).items()
            }

    def all_credentials(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                dict(rec)
                for creds in self._credentials.values()
                for rec in creds.values()
            ]

    def progress(self, email: str) -> Dict[str, int]:
        with self._lock:
            return {
                "enrolled": len(self._enrollments.get(email, set())),
                "passed": len(self._passed.get(email, set())),
                "attempts": self._attempts.get(email, 0),
                "credentials": len(self._credentials.get(email, {})),
            }

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "learners": len(self._learners),
                "credentials_issued": sum(len(c) for c in self._credentials.values()),
                "attempts": sum(self._attempts.values()),
                "backend": self.backend,
            }

    def health(self) -> Dict[str, str]:
        return {"status": "ok", "backend": self.backend}


# --------------------------------------------------------------------------- #
# SQL Server implementation (pyodbc)                                           #
# --------------------------------------------------------------------------- #
def _load_sql_driver():
    """Return ``(name, module)`` for the importable pyodbc driver.

    Lazy: nothing is imported until this is called, so the module imports
    cleanly with no driver installed. Returns ``(None, None)`` when pyodbc is
    unavailable.
    """
    try:
        import pyodbc  # type: ignore  # noqa: F401

        return "pyodbc", pyodbc
    except Exception:
        return None, None


_ADO_TO_ODBC_KEYS = {
    "server": "SERVER",
    "data source": "SERVER",
    "host": "SERVER",
    "addr": "SERVER",
    "address": "SERVER",
    "network address": "SERVER",
    "database": "DATABASE",
    "initial catalog": "DATABASE",
    "user id": "UID",
    "uid": "UID",
    "user": "UID",
    "username": "UID",
    "password": "PWD",
    "pwd": "PWD",
    "authentication": "Authentication",
    "encrypt": "Encrypt",
    "trustservercertificate": "TrustServerCertificate",
    "trust server certificate": "TrustServerCertificate",
    "connection timeout": "Connection Timeout",
    "driver": "DRIVER",
}

_ADO_AUTH_TO_ODBC = {
    "activedirectoryserviceprincipal": "ActiveDirectoryServicePrincipal",
    "activedirectorypassword": "ActiveDirectoryPassword",
    "activedirectoryinteractive": "ActiveDirectoryInteractive",
    "activedirectorymsi": "ActiveDirectoryMsi",
    "activedirectorymanagedidentity": "ActiveDirectoryMsi",
    "activedirectoryintegrated": "ActiveDirectoryIntegrated",
    "activedirectorydefault": "ActiveDirectoryDefault",
    "activedirectorymsiclientid": "ActiveDirectoryMsi",
    "sqlpassword": "SqlPassword",
}


def _to_odbc_connstr(conninfo: str) -> str:
    """Translate an ADO-style SQL connstring into a pyodbc ODBC connstr."""
    raw = (conninfo or "").strip()
    if re.search(r"(?:^|;)\s*driver\s*=", raw, re.IGNORECASE):
        return raw  # already ODBC-shaped
    parts = [f"DRIVER={{{os.environ.get('KORENET_SQL_ODBC_DRIVER', 'ODBC Driver 18 for SQL Server')}}}"]
    for seg in raw.split(";"):
        seg = seg.strip()
        if not seg or "=" not in seg:
            continue
        key, _, value = seg.partition("=")
        key_l = key.strip().lower()
        value = value.strip()
        if key_l == "authentication":
            mapped = _ADO_AUTH_TO_ODBC.get(re.sub(r"[\s_-]+", "", value.lower()))
            if mapped:
                parts.append(f"Authentication={mapped}")
            continue
        odbc_key = _ADO_TO_ODBC_KEYS.get(key_l)
        if odbc_key:
            parts.append(f"{odbc_key}={value}")
    if not any(p.lower().startswith("encrypt=") for p in parts):
        parts.append("Encrypt=yes")
    return ";".join(parts)


def _needs_entra_token(conninfo: str) -> bool:
    """Token auth when no SQL credentials / auth mode are supplied."""
    low = conninfo.lower()
    if re.search(r"(?:^|;)\s*(pwd|password)\s*=", low):
        return False
    if re.search(r"(?:^|;)\s*(uid|user id|user|username)\s*=", low):
        return False
    return not re.search(
        r"(?:^|;)\s*(authentication|trusted_connection)\s*=", low
    ) or "default" in low


_TOKEN_CACHE: Dict[str, Any] = {"token": None, "expires_on": 0}
_TOKEN_LOCK = threading.Lock()


def _entra_token_attrs() -> Dict[int, bytes]:
    with _TOKEN_LOCK:
        if (
            _TOKEN_CACHE["token"] is None
            or time.time() > _TOKEN_CACHE["expires_on"] - 300
        ):
            from azure.identity import DefaultAzureCredential

            access = DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            ).get_token(_SQL_TOKEN_SCOPE)
            _TOKEN_CACHE["token"] = access.token
            _TOKEN_CACHE["expires_on"] = access.expires_on
        token = _TOKEN_CACHE["token"]
    raw = token.encode("utf-16-le")
    return {_SQL_COPT_SS_ACCESS_TOKEN: struct.pack(f"<I{len(raw)}s", len(raw), raw)}


_SCHEMA_DDL = (
    (
        f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{_SQL_SCHEMA}') "
        f"EXEC(N'CREATE SCHEMA {_SQL_SCHEMA}')"
    ),
    f"""
    IF OBJECT_ID(N'{_SQL_SCHEMA}.learners', N'U') IS NULL
    CREATE TABLE {_SQL_SCHEMA}.learners (
        email      NVARCHAR(256) NOT NULL PRIMARY KEY NONCLUSTERED,
        first_seen DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    )
    """,
    f"""
    IF OBJECT_ID(N'{_SQL_SCHEMA}.enrollments', N'U') IS NULL
    CREATE TABLE {_SQL_SCHEMA}.enrollments (
        email       NVARCHAR(256) NOT NULL,
        course_id   NVARCHAR(256) NOT NULL,
        enrolled_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        PRIMARY KEY NONCLUSTERED (email, course_id)
    )
    """,
    f"""
    IF OBJECT_ID(N'{_SQL_SCHEMA}.attempts', N'U') IS NULL
    CREATE TABLE {_SQL_SCHEMA}.attempts (
        id           BIGINT IDENTITY(1,1) PRIMARY KEY,
        email        NVARCHAR(256) NOT NULL,
        course_id    NVARCHAR(256) NOT NULL,
        score        INT NOT NULL,
        passed       BIT NOT NULL,
        attempted_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    )
    """,
    f"""
    IF OBJECT_ID(N'{_SQL_SCHEMA}.credentials', N'U') IS NULL
    CREATE TABLE {_SQL_SCHEMA}.credentials (
        email         NVARCHAR(256) NOT NULL,
        course_id     NVARCHAR(256) NOT NULL,
        title         NVARCHAR(512),
        track_name    NVARCHAR(256),
        credential    NVARCHAR(256),
        credential_id NVARCHAR(256),
        score         INT NOT NULL DEFAULT 0,
        issued        NVARCHAR(64),
        lick          NVARCHAR(512),
        PRIMARY KEY NONCLUSTERED (email, course_id)
    )
    """,
)


class SqlLearnerStore(LearnerStore):
    """SQL Server-backed learner store (pyodbc).

    Subclasses :class:`LearnerStore` so that any backend error at runtime can
    transparently degrade to the in-memory parent implementation (the portal
    must never break because the database hiccups). The schema is created
    lazily and idempotently at construction; if that fails the constructor
    raises and :func:`get_store` falls back to in-memory.
    """

    backend = "mssql"

    def __init__(self, conninfo: str) -> None:
        super().__init__()
        self._dsn = _to_odbc_connstr(conninfo)
        self._entra = _needs_entra_token(conninfo)
        self._driver_name, self._driver = _load_sql_driver()
        if self._driver is None:
            raise RuntimeError("pyodbc is not available")
        self._degraded = False
        self._init_schema()

    # -- connection plumbing ------------------------------------------------ #
    def _connect(self):
        kwargs: Dict[str, Any] = {"autocommit": False}
        if self._entra:
            kwargs["attrs_before"] = _entra_token_attrs()
        return self._driver.connect(self._dsn, **kwargs)

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                for ddl in _SCHEMA_DDL:
                    cur.execute(ddl)
            conn.commit()
        finally:
            conn.close()

    def _degrade(
        self, operation: str, exc: Exception, correlation_id: Optional[str]
    ) -> None:
        """Mark the store degraded and log a structured warning (once-noisy)."""
        self._degraded = True
        _log_warning(
            f"KoreAcademy store SQL operation failed; serving from in-memory fallback: {exc}",
            operation=operation,
            correlation_id=correlation_id,
            backend=self.backend,
            driver=self._driver_name,
            error_type=type(exc).__name__,
        )

    # -- writes ------------------------------------------------------------- #
    def record_enrollment(
        self, email: str, course_id: str, *, correlation_id: Optional[str] = None
    ) -> None:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {_SQL_SCHEMA}.learners (email) SELECT ? "
                        f"WHERE NOT EXISTS (SELECT 1 FROM {_SQL_SCHEMA}.learners "
                        "WITH (UPDLOCK,HOLDLOCK) WHERE email = ?)",
                        (email, email),
                    )
                    cur.execute(
                        f"INSERT INTO {_SQL_SCHEMA}.enrollments (email, course_id) "
                        "SELECT ?, ? WHERE NOT EXISTS "
                        f"(SELECT 1 FROM {_SQL_SCHEMA}.enrollments WITH (UPDLOCK,HOLDLOCK) "
                        "WHERE email = ? AND course_id = ?)",
                        (email, course_id, email, course_id),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            self._degrade("record_enrollment", exc, correlation_id)
            super().record_enrollment(email, course_id, correlation_id=correlation_id)

    def record_attempt(
        self,
        email: str,
        course_id: str,
        score: int,
        passed: bool,
        *,
        correlation_id: Optional[str] = None,
    ) -> None:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {_SQL_SCHEMA}.learners (email) SELECT ? "
                        f"WHERE NOT EXISTS (SELECT 1 FROM {_SQL_SCHEMA}.learners "
                        "WITH (UPDLOCK,HOLDLOCK) WHERE email = ?)",
                        (email, email),
                    )
                    cur.execute(
                        f"INSERT INTO {_SQL_SCHEMA}.attempts (email, course_id, score, passed) "
                        "VALUES (?, ?, ?, ?)",
                        (email, course_id, int(score), bool(passed)),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            self._degrade("record_attempt", exc, correlation_id)
            super().record_attempt(
                email, course_id, score, passed, correlation_id=correlation_id
            )

    def save_credential(self, email: str, record: Dict[str, Any]) -> Dict[str, Any]:
        course_id = record["course_id"]
        score = int(record.get("score", 0) or 0)
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {_SQL_SCHEMA}.learners (email) SELECT ? "
                        f"WHERE NOT EXISTS (SELECT 1 FROM {_SQL_SCHEMA}.learners "
                        "WITH (UPDLOCK,HOLDLOCK) WHERE email = ?)",
                        (email, email),
                    )
                    # Idempotent upsert keeping the best score; ties favour the
                    # incoming record (>=) to mirror app.py._issue_credential.
                    cur.execute(
                        f"""
                        MERGE {_SQL_SCHEMA}.credentials WITH (HOLDLOCK) AS target
                        USING (SELECT ? AS email, ? AS course_id) AS source
                           ON target.email = source.email
                          AND target.course_id = source.course_id
                        WHEN MATCHED AND ? >= target.score THEN UPDATE SET
                            title         = ?,
                            track_name    = ?,
                            credential    = ?,
                            credential_id = ?,
                            score         = ?,
                            issued        = ?,
                            lick          = ?
                        WHEN NOT MATCHED THEN INSERT
                            (email, course_id, title, track_name, credential,
                             credential_id, score, issued, lick)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            email,
                            course_id,
                            score,
                            record.get("title"),
                            record.get("track_name"),
                            record.get("credential"),
                            record.get("credential_id"),
                            score,
                            record.get("issued"),
                            record.get("lick"),
                            email,
                            course_id,
                            record.get("title"),
                            record.get("track_name"),
                            record.get("credential"),
                            record.get("credential_id"),
                            score,
                            record.get("issued"),
                            record.get("lick"),
                        ),
                    )
                    cur.execute(
                        f"SELECT {', '.join(_CREDENTIAL_COLUMNS)} "
                        f"FROM {_SQL_SCHEMA}.credentials WHERE email = ? AND course_id = ?",
                        (email, course_id),
                    )
                    row = cur.fetchone()
                conn.commit()
            finally:
                conn.close()
            if row is not None:
                return self._row_to_record(row)
            return dict(record)
        except Exception as exc:
            self._degrade("save_credential", exc, correlation_id=None)
            return super().save_credential(email, record)

    # -- reads -------------------------------------------------------------- #
    def get_credentials(self, email: str) -> Dict[str, Dict[str, Any]]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT {', '.join(_CREDENTIAL_COLUMNS)} "
                        f"FROM {_SQL_SCHEMA}.credentials WHERE email = ?",
                        (email,),
                    )
                    rows = cur.fetchall()
            finally:
                conn.close()
            return {row[0]: self._row_to_record(row) for row in rows}
        except Exception as exc:
            self._degrade("get_credentials", exc, correlation_id=None)
            return super().get_credentials(email)

    def all_credentials(self) -> List[Dict[str, Any]]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT {', '.join(_CREDENTIAL_COLUMNS)} "
                        f"FROM {_SQL_SCHEMA}.credentials"
                    )
                    rows = cur.fetchall()
            finally:
                conn.close()
            return [self._row_to_record(row) for row in rows]
        except Exception as exc:
            self._degrade("all_credentials", exc, correlation_id=None)
            return super().all_credentials()

    def progress(self, email: str) -> Dict[str, int]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT count(*) FROM {_SQL_SCHEMA}.enrollments WHERE email = ?",
                        (email,),
                    )
                    enrolled = int(cur.fetchone()[0])
                    cur.execute(
                        f"SELECT count(DISTINCT course_id) FROM {_SQL_SCHEMA}.attempts "
                        "WHERE email = ? AND passed = 1",
                        (email,),
                    )
                    passed = int(cur.fetchone()[0])
                    cur.execute(
                        f"SELECT count(*) FROM {_SQL_SCHEMA}.attempts WHERE email = ?",
                        (email,),
                    )
                    attempts = int(cur.fetchone()[0])
                    cur.execute(
                        f"SELECT count(*) FROM {_SQL_SCHEMA}.credentials WHERE email = ?",
                        (email,),
                    )
                    credentials = int(cur.fetchone()[0])
            finally:
                conn.close()
            return {
                "enrolled": enrolled,
                "passed": passed,
                "attempts": attempts,
                "credentials": credentials,
            }
        except Exception as exc:
            self._degrade("progress", exc, correlation_id=None)
            return super().progress(email)

    def stats(self) -> Dict[str, Any]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(f"SELECT count(*) FROM {_SQL_SCHEMA}.learners")
                    learners = int(cur.fetchone()[0])
                    cur.execute(f"SELECT count(*) FROM {_SQL_SCHEMA}.credentials")
                    credentials_issued = int(cur.fetchone()[0])
                    cur.execute(f"SELECT count(*) FROM {_SQL_SCHEMA}.attempts")
                    attempts = int(cur.fetchone()[0])
            finally:
                conn.close()
            return {
                "learners": learners,
                "credentials_issued": credentials_issued,
                "attempts": attempts,
                "backend": self.backend,
            }
        except Exception as exc:
            self._degrade("stats", exc, correlation_id=None)
            return super().stats()

    def health(self) -> Dict[str, str]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
            finally:
                conn.close()
            return {"status": "ok", "backend": self.backend}
        except Exception as exc:
            self._degrade("health", exc, correlation_id=None)
            return {"status": "degraded", "backend": self.backend}

    @staticmethod
    def _row_to_record(row) -> Dict[str, Any]:
        return {col: row[idx] for idx, col in enumerate(_CREDENTIAL_COLUMNS)}


# Deprecated alias — the store is SQL Server-backed now, not PostgreSQL.
PostgresLearnerStore = SqlLearnerStore


# --------------------------------------------------------------------------- #
# Singleton selection                                                          #
# --------------------------------------------------------------------------- #
_STORE_LOCK = threading.Lock()
_STORE: Optional[LearnerStore] = None


def _sql_connection_from_env() -> Optional[str]:
    """Resolve the SQL connection string using the repo-wide precedence chain."""
    for key in (
        "KOREACADEMY_SQL_CONNECTION_STRING",
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
    ):
        value = os.environ.get(key)
        if value and value.strip():
            return value.strip()
    server = os.environ.get("SQL_SERVER", "").strip()
    if server:
        database = os.environ.get("SQL_DATABASE", "").strip() or "KoreNetProd"
        host = server if server.lower().startswith("tcp:") else f"tcp:{server}"
        if "," not in host:
            host = f"{host},1433"
        return f"Server={host};Database={database};Encrypt=yes"
    return None


def _looks_like_postgres(value: str) -> bool:
    v = value.strip().lower()
    return ("postgres" in v or ".postgres.database.azure.com" in v
            or v.startswith("host=") or ":5432" in v or "port=5432" in v)


def _build_store() -> LearnerStore:
    legacy = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if legacy and _looks_like_postgres(legacy):
        raise RuntimeError("legacy PostgreSQL connection configuration is not supported")
    provider = os.environ.get("KOREACADEMY_DB_PROVIDER",
                              os.environ.get("KORENET_DB_PROVIDER", "mssql")).strip().lower()
    if provider not in ("mssql", "sqlserver", "azuresql"):
        raise RuntimeError("KoreAcademy production persistence requires MSSQL")
    connection = _sql_connection_from_env()
    if connection:
        from mssql_store import MssqlLearnerStore

        return MssqlLearnerStore(connection)
    # Fail-closed guard: production and in-cluster deployments must never fall
    # back to volatile memory when MSSQL persistence is not configured.
    if (os.environ.get("KUBERNETES_SERVICE_HOST")
            or os.environ.get("KORENET_ENVIRONMENT", "").lower() == "production"):
        raise RuntimeError("MSSQL connection not configured; production cannot use volatile or legacy storage")
    return LearnerStore()


def get_store() -> LearnerStore:
    """Return the process-wide learner store singleton.

    MSSQL is selected when its ODBC connection is configured. Production and
    legacy-only configurations fail closed without MSSQL. In-memory storage is
    reserved for unconfigured local development.
    """
    global _STORE
    if _STORE is None:
        with _STORE_LOCK:
            if _STORE is None:
                _STORE = _build_store()
    return _STORE
