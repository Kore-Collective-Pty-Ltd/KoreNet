"""Durable GlobalPipelines state: Azure SQL authoritative, Redis cache-only."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from korenet_infrastructure.persistence.sync_ledger_schema import (
    KORENET_SQL_HOST,
    normalize_sql_connection_string,
    parse_sql_connect_kwargs,
    sql_connect,
)
from korenet_infrastructure.services.redis_url import normalize_redis_url

logger = logging.getLogger(__name__)

_SCHEMA_SQL = """
IF SCHEMA_ID(N'globalpipelines') IS NULL
    EXEC(N'CREATE SCHEMA globalpipelines');
IF OBJECT_ID(N'globalpipelines.cycle_state', N'U') IS NULL
BEGIN
    CREATE TABLE globalpipelines.cycle_state (
        correlation_id uniqueidentifier NOT NULL
            CONSTRAINT pk_globalpipelines_cycle_state PRIMARY KEY,
        causation_id uniqueidentifier NOT NULL,
        cycle_number bigint NOT NULL,
        status_json nvarchar(max) NOT NULL
            CONSTRAINT ck_globalpipelines_cycle_state_json CHECK (ISJSON(status_json) = 1),
        created_at datetime2(7) NOT NULL
            CONSTRAINT df_globalpipelines_cycle_state_created_at DEFAULT SYSUTCDATETIME()
    );
END;
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'ix_globalpipelines_cycle_state_created_at'
      AND object_id = OBJECT_ID(N'globalpipelines.cycle_state')
)
    CREATE INDEX ix_globalpipelines_cycle_state_created_at
        ON globalpipelines.cycle_state (created_at DESC);
"""

_INSERT_SQL = """
MERGE globalpipelines.cycle_state WITH (HOLDLOCK) AS target
USING (SELECT CAST($1 AS uniqueidentifier) AS correlation_id) AS source
   ON target.correlation_id = source.correlation_id
WHEN NOT MATCHED THEN
    INSERT (correlation_id, causation_id, cycle_number, status_json)
    VALUES (source.correlation_id, CAST($2 AS uniqueidentifier), $3, $4);
"""

_LATEST_SQL = """
SELECT TOP (1) status_json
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
        sql_connection_string: str,
        redis_url: str,
        *,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self._sql_connection_string = self._validate_sql(sql_connection_string)
        self._redis_url = self._validate_redis(redis_url)
        if cache_ttl_seconds <= 0:
            raise ValueError("GLOBALPIPELINES_CACHE_TTL_SECONDS must be positive")
        self._cache_ttl_seconds = cache_ttl_seconds
        self._connection: Any = None
        self._redis: Any = None

    @staticmethod
    def _validate_sql(connection_string: str) -> str:
        raw = (connection_string or "").strip()
        if not raw:
            raise ValueError("KORENET_SQL_CONNECTION_STRING is required")
        parsed = parse_sql_connect_kwargs(raw)
        host = parsed.get("host", "").lower()
        if host != KORENET_SQL_HOST.lower() and not host.endswith(
            ".database.windows.net"
        ):
            raise ValueError("GlobalPipelines SQL must use Azure SQL")
        if (parsed.get("encrypt") or "yes").lower() in {
            "no",
            "false",
            "disable",
        }:
            raise ValueError("Azure SQL encryption cannot be disabled")
        return normalize_sql_connection_string(raw)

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

    async def initialize(self) -> None:
        import redis.asyncio as redis

        self._connection = await sql_connect(self._sql_connection_string)
        self._redis = redis.from_url(
            self._redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        try:
            await self._connection.execute(_SCHEMA_SQL)
            await self._redis.ping()
        except Exception:
            await self.close()
            raise

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None
        if self._connection is not None:
            await self._connection.close()
            self._connection = None

    def _require_initialized(self) -> None:
        if self._connection is None or self._redis is None:
            raise RuntimeError("GlobalPipelines state store is not initialized")

    async def persist(self, snapshot: dict[str, Any]) -> None:
        self._require_initialized()
        correlation_id = str(snapshot.get("correlationId", ""))
        causation_id = str(snapshot.get("causationId", correlation_id))
        cycle_number = int(snapshot.get("cycle", 0))
        if not correlation_id or not causation_id or cycle_number <= 0:
            raise ValueError("snapshot requires correlationId, causationId, and cycle")
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))

        async with self._connection.transaction():
            await self._connection.execute(
                _INSERT_SQL,
                correlation_id,
                causation_id,
                cycle_number,
                encoded,
            )
        await self._redis.set(
            self.CACHE_KEY,
            encoded,
            ex=self._cache_ttl_seconds,
        )

    async def latest(self) -> dict[str, Any] | None:
        self._require_initialized()
        try:
            cached = await self._redis.get(self.CACHE_KEY)
            if cached:
                return json.loads(cached)
        except Exception as exc:
            logger.warning("GlobalPipelines Redis cache read failed: %s", exc)

        rows = await self._connection.fetch(_LATEST_SQL)
        if not rows:
            return None
        value = rows[0]["status_json"]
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
            sql_ok = await self._connection.fetchval("SELECT 1") == 1
        except Exception as exc:
            logger.error("GlobalPipelines Azure SQL health failed: %s", exc)
        try:
            redis_ok = bool(await self._redis.ping())
        except Exception as exc:
            logger.error("GlobalPipelines Redis health failed: %s", exc)
        return StateStoreHealth(sql=sql_ok, redis=redis_ok)
