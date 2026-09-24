"""Durable GlobalPipelines state: Azure PostgreSQL authoritative, Redis cache-only."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from korenet_infrastructure.persistence.sync_ledger_schema import normalize_pg_dsn
from korenet_infrastructure.services.redis_url import normalize_redis_url

logger = logging.getLogger(__name__)

# The shared Key Vault secret is also consumed by the .NET services, so its
# Database= cannot be repointed for this service alone. This overrides only the
# database component of the parsed DSN; host, credentials and TLS are untouched.
_PG_DATABASE_ENV = "GLOBALPIPELINES_PG_DATABASE"
_PG_DATABASE_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_$-]{0,62}$")


def _database_override() -> str | None:
    value = os.environ.get(_PG_DATABASE_ENV, "").strip()
    if not value:
        return None
    if not _PG_DATABASE_RE.fullmatch(value):
        raise ValueError(f"{_PG_DATABASE_ENV} is not a valid PostgreSQL database name")
    return value


_SCHEMA_SQL = """
CREATE SCHEMA IF NOT EXISTS globalpipelines;
CREATE TABLE IF NOT EXISTS globalpipelines.cycle_state (
    correlation_id uuid PRIMARY KEY,
    causation_id uuid NOT NULL,
    cycle_number bigint NOT NULL,
    status_json jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_globalpipelines_cycle_state_created_at
    ON globalpipelines.cycle_state (created_at DESC);
"""

_INSERT_SQL = """
INSERT INTO globalpipelines.cycle_state
    (correlation_id, causation_id, cycle_number, status_json)
VALUES ($1::uuid, $2::uuid, $3, $4::jsonb)
ON CONFLICT (correlation_id) DO NOTHING
"""

_LATEST_SQL = """
SELECT status_json
FROM globalpipelines.cycle_state
ORDER BY created_at DESC
LIMIT 1
"""


@dataclass(frozen=True)
class StateStoreHealth:
    postgres: bool
    redis: bool

    @property
    def ready(self) -> bool:
        return self.postgres and self.redis


class AzureManagedPipelineStateStore:
    """PostgreSQL source of truth with Azure Managed Redis read-through cache."""

    CACHE_KEY = "globalpipelines:cycle:latest:v1"

    def __init__(
        self,
        postgres_dsn: str,
        redis_url: str,
        *,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self._postgres_dsn = self._validate_postgres(postgres_dsn)
        self._redis_url = self._validate_redis(redis_url)
        if cache_ttl_seconds <= 0:
            raise ValueError("GLOBALPIPELINES_CACHE_TTL_SECONDS must be positive")
        self._cache_ttl_seconds = cache_ttl_seconds
        self._pool: Any = None
        self._redis: Any = None

    @staticmethod
    def _validate_postgres(dsn: str) -> str:
        raw = (dsn or "").strip()
        if not raw:
            raise ValueError("KORENET_PG_CONNECTION_STRING is required")
        if ".postgres.database.azure.com" not in raw.lower():
            raise ValueError("PostgreSQL must use Azure Database for PostgreSQL")
        # The shared Key Vault secret is ADO.NET keyword form (Server=...;User Id=...);
        # asyncpg only accepts a postgresql:// URI DSN.
        value = normalize_pg_dsn(raw, database=_database_override())
        lowered = value.lower()
        if ".postgres.database.azure.com" not in lowered:
            raise ValueError("PostgreSQL must use Azure Database for PostgreSQL")
        if "sslmode=disable" in lowered or "ssl mode=disable" in lowered:
            raise ValueError("Azure PostgreSQL TLS cannot be disabled")
        return value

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
        import asyncpg
        import redis.asyncio as redis

        self._pool = await asyncpg.create_pool(
            self._postgres_dsn,
            min_size=1,
            max_size=5,
            command_timeout=15,
        )
        self._redis = redis.from_url(
            self._redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        try:
            async with self._pool.acquire() as connection:
                await connection.execute(_SCHEMA_SQL)
            await self._redis.ping()
        except Exception:
            await self.close()
            raise

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    def _require_initialized(self) -> None:
        if self._pool is None or self._redis is None:
            raise RuntimeError("GlobalPipelines state store is not initialized")

    async def persist(self, snapshot: dict[str, Any]) -> None:
        self._require_initialized()
        correlation_id = str(snapshot.get("correlationId", ""))
        causation_id = str(snapshot.get("causationId", correlation_id))
        cycle_number = int(snapshot.get("cycle", 0))
        if not correlation_id or not causation_id or cycle_number <= 0:
            raise ValueError("snapshot requires correlationId, causationId, and cycle")
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))

        async with self._pool.acquire() as connection:
            async with connection.transaction():
                await connection.execute(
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

        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(_LATEST_SQL)
        if row is None:
            return None
        value = row["status_json"]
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
        postgres_ok = False
        redis_ok = False
        try:
            async with self._pool.acquire() as connection:
                postgres_ok = await connection.fetchval("SELECT 1") == 1
        except Exception as exc:
            logger.error("GlobalPipelines PostgreSQL health failed: %s", exc)
        try:
            redis_ok = bool(await self._redis.ping())
        except Exception as exc:
            logger.error("GlobalPipelines Redis health failed: %s", exc)
        return StateStoreHealth(postgres=postgres_ok, redis=redis_ok)
