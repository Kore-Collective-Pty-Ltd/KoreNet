"""Durable GlobalPipelines state: Azure SQL authoritative, Redis cache-only."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import threading
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from korenet_infrastructure.persistence.sync_ledger_schema import (
    format_pyodbc_connstr,
    pyodbc_connect,
)
from korenet_infrastructure.services.redis_url import normalize_redis_url

logger = logging.getLogger(__name__)

# The shared Key Vault secret is also consumed by other services, so its
# Database= cannot be repointed for this service alone. This overrides only
# the database component of the parsed DSN; host, credentials and TLS are
# untouched.
_SQL_DATABASE_ENV = "GLOBALPIPELINES_SQL_DATABASE"
_SQL_DATABASE_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_$-]{0,127}$")


def _database_override() -> str | None:
    if os.environ.get("GLOBALPIPELINES_PG_DATABASE", "").strip():
        raise ValueError(
            "PostgreSQL database configuration is retired; use GLOBALPIPELINES_SQL_DATABASE"
        )
    value = os.environ.get(_SQL_DATABASE_ENV, "").strip()
    if not value:
        return None
    if not _SQL_DATABASE_RE.fullmatch(value):
        raise ValueError(
            f"{_SQL_DATABASE_ENV} is not a valid SQL Server database name"
        )
    return value


def _resolve_sql_dsn() -> str:
    """Resolve the Azure SQL connstring. PostgreSQL envs are not honoured —
    KoreNetProd (Azure SQL) is the only authority."""
    for key in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
    ):
        value = os.environ.get(key, "").strip()
        if value:
            return value
    return ""


_SCHEMA_SQL = """
IF SCHEMA_ID('globalpipelines') IS NULL
    EXEC('CREATE SCHEMA globalpipelines');
IF OBJECT_ID('globalpipelines.cycle_state', 'U') IS NULL
    CREATE TABLE globalpipelines.cycle_state (
        correlation_id NVARCHAR(64) NOT NULL
            CONSTRAINT pk_globalpipelines_cycle_state PRIMARY KEY,
        causation_id NVARCHAR(64) NOT NULL,
        cycle_number BIGINT NOT NULL,
        status_json NVARCHAR(MAX) NOT NULL,
        created_at DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET()
    );
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'ix_globalpipelines_cycle_state_created_at'
      AND object_id = OBJECT_ID('globalpipelines.cycle_state')
)
    CREATE INDEX ix_globalpipelines_cycle_state_created_at
        ON globalpipelines.cycle_state (created_at DESC);
"""

_INSERT_SQL = """
IF NOT EXISTS (
    SELECT 1 FROM globalpipelines.cycle_state WITH (UPDLOCK, HOLDLOCK)
    WHERE correlation_id = ?
)
    INSERT INTO globalpipelines.cycle_state
        (correlation_id, causation_id, cycle_number, status_json)
    VALUES (?, ?, ?, ?)
"""

_LATEST_SQL = """
SELECT TOP 1 status_json
FROM globalpipelines.cycle_state
ORDER BY created_at DESC
"""


@dataclass(frozen=True)
class StateStoreHealth:
    sql: bool
    redis: bool

    @property
    def ready(self) -> bool:
        return self.sql and self.redis


class AzureManagedPipelineStateStore:
    """Azure SQL source of truth with Azure Managed Redis read-through cache."""

    CACHE_KEY = "globalpipelines:cycle:latest:v1"

    def __init__(
        self,
        sql_dsn: str,
        redis_url: str,
        *,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self._sql_dsn = self._validate_sql(sql_dsn)
        self._redis_url = self._validate_redis(redis_url)
        if cache_ttl_seconds <= 0:
            raise ValueError("GLOBALPIPELINES_CACHE_TTL_SECONDS must be positive")
        self._cache_ttl_seconds = cache_ttl_seconds
        self._conn: Any = None
        self._lock = threading.Lock()
        self._redis: Any = None

    @staticmethod
    def _validate_sql(dsn: str) -> str:
        raw = (dsn or "").strip()
        if not raw:
            raise ValueError(
                "KORENET_SQL_CONNECTION_STRING is required "
                "(Azure SQL only; PostgreSQL is retired)"
            )
        if re.match(r"(?i)^postgres(?:ql)?(?:\+[^:/]+)?://", raw):
            raise ValueError("PostgreSQL connection URLs are not permitted; use Azure SQL")
        # format_pyodbc_connstr normalizes ADO/ODBC connstrings and rewires
        # retired PG hosts to the canonical Azure SQL server (fail-closed on
        # unparseable input).
        connstr = format_pyodbc_connstr(raw, database=_database_override())
        if ".database.windows.net" not in connstr.lower():
            raise ValueError("SQL persistence must use Azure SQL Database")
        return connstr

    @staticmethod
    def _validate_redis(redis_url: str) -> str:
        value = normalize_redis_url(redis_url)
        if not value:
            raise ValueError("KORENET_REDIS_URL is required")
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "rediss":
            raise ValueError("Azure Managed Redis must use TLS (rediss://)")
        if not (
            host.endswith(".redis.cache.windows.net")
            or host.endswith(".redis.azure.net")
        ):
            raise ValueError("Redis must use an Azure-managed Redis endpoint")
        return value

    def _connect(self) -> Any:
        dsn = self._sql_dsn
        if os.environ.get("AZURE_FEDERATED_TOKEN_FILE"):
            # Workload identity is projected into the pod — prefer Entra
            # token auth (SQL_COPT_SS_ACCESS_TOKEN via azure-identity) over
            # any embedded SPN credentials: drop UID/PWD/Authentication so
            # pyodbc_connect selects the token path.
            dsn = re.sub(
                r"(?i)\b(UID|User Id|PWD|Password|Authentication)\s*=[^;]*;?",
                "",
                dsn,
            ).rstrip(";")
        conn = pyodbc_connect(dsn)
        conn.autocommit = False
        return conn

    async def initialize(self) -> None:
        import redis.asyncio as redis

        conn = await asyncio.to_thread(self._connect)
        self._redis = redis.from_url(
            self._redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        try:
            await asyncio.to_thread(self._exec, conn, _SCHEMA_SQL)
            await self._redis.ping()
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            await self._redis.aclose()
            self._redis = None
            raise
        self._conn = conn

    def _exec(self, conn: Any, sql: str, *params: Any) -> None:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, *params)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

    def _query_scalar(self, conn: Any, sql: str) -> Any:
        cursor = conn.cursor()
        try:
            row = cursor.execute(sql).fetchone()
            return row[0] if row else None
        finally:
            cursor.close()

    def _read_sql_sync(self, sql: str) -> Any:
        with self._lock:
            conn = self._conn
            try:
                return self._query_scalar(conn, sql)
            except Exception as exc:
                disconnected = any(
                    re.match(r"^(?:08S01|08003|08006)(?:\b|$)", str(argument))
                    for argument in exc.args
                )
                if not disconnected:
                    raise
                replacement = self._connect()
                try:
                    value = self._query_scalar(replacement, sql)
                except Exception:
                    try:
                        replacement.close()
                    except Exception as close_error:
                        logger.error(
                            "GlobalPipelines replacement SQL close failed: %s",
                            type(close_error).__name__,
                        )
                    raise
                self._conn = replacement
                try:
                    conn.close()
                except Exception as close_error:
                    logger.error(
                        "GlobalPipelines disconnected SQL close failed: %s",
                        type(close_error).__name__,
                    )
                return value

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None
        conn = self._conn
        self._conn = None
        if conn is not None:
            try:
                await asyncio.to_thread(conn.close)
            except Exception:
                pass

    def _require_initialized(self) -> None:
        if self._conn is None or self._redis is None:
            raise RuntimeError("GlobalPipelines state store is not initialized")

    async def persist(self, snapshot: dict[str, Any]) -> None:
        self._require_initialized()
        correlation_id = str(snapshot.get("correlationId", ""))
        causation_id = str(snapshot.get("causationId", correlation_id))
        cycle_number = int(snapshot.get("cycle", 0))
        if not correlation_id or not causation_id or cycle_number <= 0:
            raise ValueError("snapshot requires correlationId, causationId, and cycle")
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))

        conn = self._conn
        await asyncio.to_thread(
            self._persist_sync, conn, correlation_id, causation_id,
            cycle_number, encoded,
        )
        await self._redis.set(
            self.CACHE_KEY,
            encoded,
            ex=self._cache_ttl_seconds,
        )

    def _persist_sync(
        self,
        conn: Any,
        correlation_id: str,
        causation_id: str,
        cycle_number: int,
        encoded: str,
    ) -> None:
        with self._lock:
            conn = self._conn
            self._exec(
                conn, _INSERT_SQL,
                correlation_id, correlation_id, causation_id,
                cycle_number, encoded,
            )

    async def latest(self) -> dict[str, Any] | None:
        self._require_initialized()
        try:
            cached = await self._redis.get(self.CACHE_KEY)
            if cached:
                return json.loads(cached)
        except Exception as exc:
            logger.warning("GlobalPipelines Redis cache read failed: %s", exc)

        value = await asyncio.to_thread(self._read_sql_sync, _LATEST_SQL)
        if value is None:
            return None
        snapshot = value if isinstance(value, dict) else json.loads(value)
        try:
            await self._redis.set(
                self.CACHE_KEY,
                json.dumps(snapshot, sort_keys=True, separators=(",", ":")),
                ex=self._cache_ttl_seconds,
            )
        except Exception as exc:
            logger.warning("GlobalPipelines Redis cache refresh failed: %s", exc)
        return snapshot

    async def health(self) -> StateStoreHealth:
        self._require_initialized()
        sql_ok = False
        redis_ok = False
        try:
            sql_ok = await asyncio.to_thread(self._read_sql_sync, "SELECT 1") == 1
        except Exception as exc:
            logger.error("GlobalPipelines SQL health failed: %s", exc)
        try:
            redis_ok = bool(await self._redis.ping())
        except Exception as exc:
            logger.error("GlobalPipelines Redis health failed: %s", exc)
        return StateStoreHealth(sql=sql_ok, redis=redis_ok)
