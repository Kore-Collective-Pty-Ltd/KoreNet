"""Unit tests for Azure PostgreSQL authoritative state with Redis cache."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

import pytest

from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore,
)


def _run(coro):
    return asyncio.run(coro)


class _Transaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class _Connection:
    def __init__(self, events: list[str], latest: dict | None = None) -> None:
        self.events = events
        self.latest = latest

    def transaction(self):
        return _Transaction()

    async def execute(self, _sql, *_args):
        self.events.append("postgres")
        return "INSERT 0 1"

    async def fetchrow(self, _sql):
        return None if self.latest is None else {"status_json": self.latest}

    async def fetchval(self, _sql):
        return 1


class _Pool:
    def __init__(self, connection: _Connection) -> None:
        self.connection = connection

    @asynccontextmanager
    async def acquire(self):
        yield self.connection


class _Redis:
    def __init__(
        self,
        events: list[str],
        cached: str | None = None,
        fail_get: bool = False,
    ) -> None:
        self.events = events
        self.cached = cached
        self.fail_get = fail_get

    async def set(self, _key, value, *, ex):
        assert ex == 300
        self.events.append("redis")
        self.cached = value

    async def get(self, _key):
        if self.fail_get:
            raise ConnectionError("cache unavailable")
        return self.cached

    async def ping(self):
        return True


def _store(events: list[str]) -> AzureManagedPipelineStateStore:
    return AzureManagedPipelineStateStore(
        "postgresql://user:pass@server.postgres.database.azure.com/db?sslmode=require",
        "rediss://:pass@cache.redis.cache.windows.net:6380/0",
    )


def test_rejects_non_azure_or_insecure_managed_endpoints():
    with pytest.raises(ValueError, match="Azure Database for PostgreSQL"):
        AzureManagedPipelineStateStore(
            "postgresql://user:pass@localhost/db",
            "rediss://:pass@cache.redis.cache.windows.net:6380/0",
        )
    with pytest.raises(ValueError, match="must use TLS"):
        AzureManagedPipelineStateStore(
            "postgresql://user:pass@server.postgres.database.azure.com/db?sslmode=require",
            "redis://:pass@cache.redis.cache.windows.net:6379/0",
        )


def test_persist_commits_postgres_before_updating_redis():
    events: list[str] = []
    store = _store(events)
    store._pool = _Pool(_Connection(events))
    store._redis = _Redis(events)
    snapshot = {
        "correlationId": "00000000-0000-0000-0000-000000000001",
        "causationId": "00000000-0000-0000-0000-000000000001",
        "cycle": 1,
    }

    _run(store.persist(snapshot))

    assert events == ["postgres", "redis"]
    assert json.loads(store._redis.cached) == snapshot


def test_latest_uses_cache_when_available():
    events: list[str] = []
    snapshot = {"cycle": 2}
    store = _store(events)
    store._pool = _Pool(_Connection(events, latest={"cycle": 99}))
    store._redis = _Redis(events, cached=json.dumps(snapshot))

    assert _run(store.latest()) == snapshot
    assert events == []


def test_latest_falls_back_to_postgres_and_refreshes_cache():
    events: list[str] = []
    snapshot = {"cycle": 3}
    store = _store(events)
    store._pool = _Pool(_Connection(events, latest=snapshot))
    store._redis = _Redis(events, fail_get=True)

    assert _run(store.latest()) == snapshot
    assert events == ["redis"]
    assert json.loads(store._redis.cached) == snapshot


def test_health_requires_both_managed_stores():
    events: list[str] = []
    store = _store(events)
    store._pool = _Pool(_Connection(events))
    store._redis = _Redis(events)

    health = _run(store.health())

    assert health.postgres is True
    assert health.redis is True
    assert health.ready is True
