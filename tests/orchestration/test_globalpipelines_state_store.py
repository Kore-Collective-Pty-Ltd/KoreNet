"""Unit tests for Azure SQL authoritative state with Redis cache."""

from __future__ import annotations

import asyncio
import json

import pytest

from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore,
)


def _run(coro):
    return asyncio.run(coro)


SQL_DSN = (
    "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
    "Database=KoreNetProd;User Id=svc;Password=p@ssw0rd;Encrypt=yes"
)
REDIS_URL = "rediss://:pass@cache.redis.cache.windows.net:6380/0"


class _Cursor:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, *params):
        self._conn.executed.append((sql, params))
        return self

    def fetchone(self):
        return self._conn.row

    def close(self):
        pass


class _Conn:
    def __init__(self, events: list[str], row=None) -> None:
        self.events = events
        self.row = row
        self.executed: list[tuple[str, tuple]] = []
        self.closed = False

    def cursor(self):
        return _Cursor(self)

    def commit(self):
        self.events.append("sql")

    def rollback(self):
        self.events.append("rollback")

    def close(self):
        self.closed = True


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
    return AzureManagedPipelineStateStore(SQL_DSN, REDIS_URL)


def test_rejects_non_azure_or_insecure_managed_endpoints():
    with pytest.raises(ValueError, match="Azure SQL Database"):
        AzureManagedPipelineStateStore(
            "Server=tcp:db.example.com,1433;Database=KoreNetProd;"
            "User Id=u;Password=p;Encrypt=yes",
            REDIS_URL,
        )
    with pytest.raises(ValueError, match="must use TLS"):
        AzureManagedPipelineStateStore(
            SQL_DSN,
            "redis://:pass@cache.redis.cache.windows.net:6379/0",
        )
    with pytest.raises(ValueError, match="KORENET_SQL_CONNECTION_STRING"):
        AzureManagedPipelineStateStore("", REDIS_URL)


def test_persist_commits_sql_before_updating_redis():
    events: list[str] = []
    store = _store(events)
    store._conn = _Conn(events)
    store._redis = _Redis(events)
    snapshot = {
        "correlationId": "00000000-0000-0000-0000-000000000001",
        "causationId": "00000000-0000-0000-0000-000000000001",
        "cycle": 1,
    }

    _run(store.persist(snapshot))

    assert events == ["sql", "redis"]
    assert json.loads(store._redis.cached) == snapshot


def test_latest_uses_cache_when_available():
    events: list[str] = []
    snapshot = {"cycle": 2}
    store = _store(events)
    store._conn = _Conn(events, row=(json.dumps({"cycle": 99}),))
    store._redis = _Redis(events, cached=json.dumps(snapshot))

    assert _run(store.latest()) == snapshot
    assert events == []


def test_latest_falls_back_to_sql_and_refreshes_cache():
    events: list[str] = []
    snapshot = {"cycle": 3}
    store = _store(events)
    store._conn = _Conn(events, row=(json.dumps(snapshot),))
    store._redis = _Redis(events, fail_get=True)

    assert _run(store.latest()) == snapshot
    assert events == ["redis"]
    assert json.loads(store._redis.cached) == snapshot


def test_health_requires_both_managed_stores():
    events: list[str] = []
    store = _store(events)
    store._conn = _Conn(events, row=(1,))
    store._redis = _Redis(events)

    health = _run(store.health())

    assert health.sql is True
    assert health.redis is True
    assert health.ready is True


def test_health_replaces_a_dead_sql_connection_without_writing(monkeypatch):
    events: list[str] = []
    store = _store(events)

    class Disconnected(_Conn):
        def cursor(self):
            raise ConnectionError("08S01", "Synthetic communication link failure")

    broken = Disconnected(events)
    replacement = _Conn(events, row=(1,))
    store._conn = broken
    store._redis = _Redis(events)
    connections = []

    def connect():
        connections.append(replacement)
        return replacement

    monkeypatch.setattr(store, "_connect", connect)
    health = _run(store.health())

    assert health.ready is True
    assert connections == [replacement]
    assert broken.closed is True
    assert replacement.closed is False
    assert store._conn is replacement
    assert [sql for sql, _ in replacement.executed] == ["SELECT 1"]
    assert events == []


def test_health_does_not_reconnect_an_authorization_failure(monkeypatch):
    events: list[str] = []
    store = _store(events)

    class Denied(_Conn):
        def cursor(self):
            raise RuntimeError("28000", "Synthetic authentication failure")

    store._conn = Denied(events)
    store._redis = _Redis(events)
    monkeypatch.setattr(store, "_connect", lambda: pytest.fail("must not retry authorization"))

    health = _run(store.health())

    assert health.sql is False
    assert health.redis is True


def test_persist_never_replays_an_uncertain_sql_write(monkeypatch):
    events: list[str] = []
    store = _store(events)

    class Uncertain(_Conn):
        def commit(self):
            events.append("commit-attempt")
            raise ConnectionError("08S01", "Synthetic lost commit response")

    connection = Uncertain(events)
    store._conn = connection
    store._redis = _Redis(events)
    monkeypatch.setattr(store, "_connect", lambda: pytest.fail("must not replay a write"))

    with pytest.raises(ConnectionError):
        _run(store.persist({"correlationId": "uncertain-cycle", "cycle": 1}))

    assert len(connection.executed) == 1
    assert events == ["commit-attempt", "rollback"]
    assert store._redis.cached is None
