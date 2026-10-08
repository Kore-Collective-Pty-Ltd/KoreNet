"""
KoreNet Azure SQL persistence layer — auth plane.

Provides the same persistence contract as ``KoreNetPGDatabase`` for the
``auth`` module (``get_database(module="auth")``): ``auth.auth_users``,
``auth.auth_tokens`` and ``auth.auth_events`` on
``korenet-sql-san-prod.database.windows.net / KoreNetProd``.

Authentication is Entra-only on the target server, so connections use a
Managed Identity / Workload Identity access token fetched via
``azure.identity.DefaultAzureCredential`` and handed to pyodbc through
``SQL_COPT_SS_ACCESS_TOKEN`` (1256). Connection strings that carry
``User Id``/``Password`` still work for local tooling.

Connection string resolution mirrors the PG layer:
``KORENET_SQL_CONNECTION_STRING`` -> ``AZURE_SQL_CONNECTION_STRING`` ->
``SQL_CONNECTION_STRING``.

Fail-closed contract: a configured connection string with a missing driver
raises rather than silently degrading to the volatile dev store.
"""

import json
import logging
import os
import struct
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List

from korenet_infrastructure.persistence.pg_database import (
    DB_AUTH,
    _get_mem_store,
    _is_production,
    _parse_connection_string,
    _volatile_store_allowed,
)

logger = logging.getLogger("KoreNet.AzureSQL")

_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
_SQL_CONNECT_TIMEOUT = 15
_SQL_TOKEN_REFRESH_MARGIN_SECONDS = 300


def _bootstrap_sql_connection_env() -> str:
    raw = (
        os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
        or os.environ.get("AZURE_SQL_CONNECTION_STRING", "").strip()
        or os.environ.get("SQL_CONNECTION_STRING", "").strip()
    )
    if raw:
        os.environ["KORENET_SQL_CONNECTION_STRING"] = raw
    return raw


SQL_CONNECTION_STRING = _bootstrap_sql_connection_env()

SQL_DATABASE = os.environ.get("KORENET_SQL_DATABASE", "KoreNetProd")
SQL_SCHEMA = os.environ.get("KORENET_SQL_AUTH_SCHEMA", "auth")


def _pyodbc_available() -> bool:
    try:
        import pyodbc  # noqa: F401

        return True
    except ImportError:
        return False


def _identity_available() -> bool:
    try:
        import azure.identity  # noqa: F401

        return True
    except ImportError:
        return False


class _SqlTokenProvider:
    """Caches Entra access tokens for the database resource."""

    def __init__(self) -> None:
        self._credential = None
        self._token_struct: bytes = b""
        self._expires_on: float = 0.0

    def token_struct(self) -> bytes:
        now = time.time()
        if self._token_struct and now < self._expires_on - _SQL_TOKEN_REFRESH_MARGIN_SECONDS:
            return self._token_struct
        if self._credential is None:
            from azure.identity import DefaultAzureCredential

            # On workload-identity pods, ambient AZURE_CLIENT_ID/SECRET pairs
            # injected via envFrom can point at managed identities that cannot
            # use client secrets — EnvironmentCredential then hard-fails and
            # halts the chain before WorkloadIdentityCredential is reached.
            kwargs = (
                {"exclude_environment_credential": True}
                if os.environ.get("AZURE_FEDERATION_TOKEN_FILE")
                else {}
            )
            self._credential = DefaultAzureCredential(**kwargs)
        token = self._credential.get_token(_SQL_TOKEN_SCOPE)
        raw = token.token.encode("utf-16-le")
        self._token_struct = struct.pack(f"<I{len(raw)}s", len(raw), raw)
        self._expires_on = float(token.expires_on)
        return self._token_struct


class KoreNetSqlDatabase:
    """
    Azure SQL persistence for the auth plane.

    Implements the six-method surface ``KoreNetAuth`` uses
    (``get_auth_users`` / ``save_auth_user`` / ``get_auth_tokens`` /
    ``save_auth_token`` / ``revoke_auth_token`` / ``save_auth_event``) plus
    the same volatile fallback as ``KoreNetPGDatabase`` when no connection
    string is configured.
    """

    def __init__(self, connection_string: str = "", database: str = "") -> None:
        self._connection_string = connection_string or SQL_CONNECTION_STRING or ""
        self._database = database or SQL_DATABASE
        self._schema = SQL_SCHEMA
        if self._connection_string and not _pyodbc_available():
            raise RuntimeError(
                "KoreNetSqlDatabase: connection string is configured but pyodbc is not "
                "installed — refusing to fall back to volatile store in a configured "
                "environment (fail-closed). Install pyodbc + msodbcsql18 to restore "
                "connectivity."
            )
        self._params = _parse_connection_string(self._connection_string) if self._connection_string else {}
        self._sql_available = _pyodbc_available() and bool(self._connection_string)
        self._mem = _get_mem_store(DB_AUTH)
        self._token_provider = _SqlTokenProvider()

        if self._sql_available:
            if not _identity_available() and not self._has_sql_auth():
                raise RuntimeError(
                    "KoreNetSqlDatabase: connection string has no SQL credentials and "
                    "azure-identity is not installed — cannot authenticate to "
                    "Entra-only Azure SQL (fail-closed)."
                )
            skip_boot = os.environ.get("KORENET_SKIP_SQL_SCHEMA_ON_BOOT", "").lower() in (
                "1",
                "true",
                "yes",
            )
            if not skip_boot:
                self._initialize_sql_schema()
            logger.info(
                "KoreNetSqlDatabase initialized (Azure SQL) -- db=%s schema=%s",
                self._database,
                self._schema,
            )
        else:
            if _is_production() and not _volatile_store_allowed():
                raise RuntimeError(
                    "KoreNetSqlDatabase: production requires KORENET_SQL_CONNECTION_STRING "
                    "(volatile in-memory store is dev-only). Set KORENET_DEV_VOLATILE=1 "
                    "only for explicit local development."
                )
            logger.info(
                "KoreNetSqlDatabase: no connection string configured -- using volatile dev store",
            )

    @property
    def is_sql(self) -> bool:
        return self._sql_available

    @property
    def is_pg(self) -> bool:
        return self._sql_available

    @property
    def backend(self) -> str:
        return "azure_sql" if self._sql_available else "dev_volatile"

    def _has_sql_auth(self) -> bool:
        return bool(self._params.get("user id") or self._params.get("uid")) and bool(
            self._params.get("password") or self._params.get("pwd")
        )

    def _odbc_string(self) -> str:
        p = self._params
        server = p.get("server", "")
        if server and not server.startswith("tcp:"):
            server = f"tcp:{server}"
        driver = os.environ.get("KORENET_SQL_ODBC_DRIVER", "ODBC Driver 18 for SQL Server")
        parts = [
            f"DRIVER={{{driver}}}",
            f"Server={server}",
            f"Database={self._database}",
            "Encrypt=yes",
            "TrustServerCertificate=no",
            f"Connection Timeout={_SQL_CONNECT_TIMEOUT}",
        ]
        if self._has_sql_auth():
            parts.append(f"UID={p.get('user id') or p.get('uid')}")
            parts.append(f"PWD={p.get('password') or p.get('pwd')}")
        return ";".join(parts)

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        import pyodbc

        attrs: Dict[int, bytes] = {}
        if not self._has_sql_auth():
            attrs[_SQL_COPT_SS_ACCESS_TOKEN] = self._token_provider.token_struct()
        conn = pyodbc.connect(self._odbc_string(), attrs_before=attrs or None)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize_sql_schema(self) -> None:
        """Idempotent schema guard — tolerates missing DDL rights when the
        tables already exist (the common case post-migration)."""
        statements = [
            f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{self._schema}') EXEC(N'CREATE SCHEMA [{self._schema}] AUTHORIZATION [dbo]')",
            f"""IF OBJECT_ID(N'{self._schema}.auth_users', N'U') IS NULL CREATE TABLE {self._schema}.auth_users (
                user_id NVARCHAR(128) NOT NULL PRIMARY KEY,
                username NVARCHAR(256) NULL,
                role NVARCHAR(64) NULL,
                is_active BIT NULL,
                created_at NVARCHAR(64) NOT NULL,
                data NVARCHAR(MAX) NULL)""",
            f"""IF OBJECT_ID(N'{self._schema}.auth_tokens', N'U') IS NULL CREATE TABLE {self._schema}.auth_tokens (
                token_id NVARCHAR(128) NOT NULL PRIMARY KEY,
                user_id NVARCHAR(128) NOT NULL,
                token_type NVARCHAR(32) NULL,
                issued_at NVARCHAR(64) NOT NULL,
                expires_at NVARCHAR(64) NULL,
                revoked BIT NULL)""",
            f"""IF OBJECT_ID(N'{self._schema}.auth_events', N'U') IS NULL CREATE TABLE {self._schema}.auth_events (
                event_id NVARCHAR(128) NOT NULL PRIMARY KEY,
                event_type NVARCHAR(128) NULL,
                user_id NVARCHAR(128) NULL,
                username NVARCHAR(256) NULL,
                [timestamp] NVARCHAR(64) NOT NULL,
                data NVARCHAR(MAX) NULL)""",
        ]
        with self._connect() as conn:
            cur = conn.cursor()
            for stmt in statements:
                try:
                    cur.execute(stmt)
                except Exception as exc:
                    logger.debug("auth schema guard statement skipped: %s", exc)

    # --- auth persistence (same contract as KoreNetPGDatabase) ---

    def save_auth_user(self, user_id: str, user_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"""IF EXISTS (SELECT 1 FROM {self._schema}.auth_users WHERE user_id = ?)
                        UPDATE {self._schema}.auth_users
                           SET role = ?, is_active = ?, data = ?
                         WHERE user_id = ?
                    ELSE
                        INSERT INTO {self._schema}.auth_users (user_id, username, role, is_active, created_at, data)
                        VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        user_id,
                        user_data.get("role", "VIEWER"),
                        bool(user_data.get("is_active", True)),
                        json.dumps(user_data, default=str),
                        user_id,
                        user_id,
                        user_data.get("username", ""),
                        user_data.get("role", "VIEWER"),
                        bool(user_data.get("is_active", True)),
                        ts,
                        json.dumps(user_data, default=str),
                    ),
                )
        else:
            self._mem.auth_users[user_id] = {
                "user_id": user_id,
                "created_at": ts,
                **user_data,
            }
        return user_id

    def get_auth_users(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"SELECT TOP (?) * FROM {self._schema}.auth_users ORDER BY created_at DESC",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.auth_users.values())[:limit]

    def save_auth_token(self, token_id: str, token_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"""IF EXISTS (SELECT 1 FROM {self._schema}.auth_tokens WHERE token_id = ?)
                        UPDATE {self._schema}.auth_tokens SET revoked = ? WHERE token_id = ?
                    ELSE
                        INSERT INTO {self._schema}.auth_tokens (token_id, user_id, token_type, issued_at, expires_at, revoked)
                        VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        token_id,
                        bool(token_data.get("revoked", False)),
                        token_id,
                        token_id,
                        token_data.get("user_id", ""),
                        token_data.get("token_type", "refresh"),
                        ts,
                        token_data.get("expires_at", ""),
                        bool(token_data.get("revoked", False)),
                    ),
                )
        else:
            self._mem.auth_tokens[token_id] = {
                "token_id": token_id,
                "issued_at": ts,
                **token_data,
            }
        return token_id

    def get_auth_tokens(self, limit: int = 10000) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"SELECT TOP (?) token_id, user_id, token_type, issued_at, expires_at, revoked "
                    f"FROM {self._schema}.auth_tokens",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.auth_tokens.values())[:limit]

    def revoke_auth_token(self, token_id: str) -> None:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"UPDATE {self._schema}.auth_tokens SET revoked = 1 WHERE token_id = ?",
                    (token_id,),
                )
        else:
            rec = self._mem.auth_tokens.get(token_id)
            if rec is not None:
                rec["revoked"] = True

    def save_auth_event(self, event_data: Dict[str, Any]) -> str:
        event_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"INSERT INTO {self._schema}.auth_events (event_id, event_type, user_id, username, [timestamp], data) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        event_id,
                        event_data.get("event_type", ""),
                        event_data.get("user_id", ""),
                        event_data.get("username", ""),
                        ts,
                        json.dumps(event_data, default=str),
                    ),
                )
        else:
            self._mem.auth_events.append(
                {"event_id": event_id, "timestamp": ts, **event_data}
            )
        return event_id
