"""Fail-open persistence: a bad/unreachable backend degrades to in-memory,
never crash-loops the service."""

from __future__ import annotations

import importlib

import memory as memory_mod


def test_bad_redis_degrades_to_inmemory(monkeypatch):
    # Point at an unreachable Redis; MemoryFabric must NOT raise.
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:59998/0")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    importlib.reload(memory_mod)  # re-read db config
    fabric = memory_mod.MemoryFabric()
    assert "redis" in fabric.degraded()
    # session scope falls back to the in-memory backend and still works.
    assert fabric.backends()["session"] == "InMemoryBackend"
    fabric.put("session", "k", {"v": 1}, ttl=None, meta=None)
    assert fabric.get("session", "k") == {"v": 1}


def test_no_backends_configured_is_clean(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    importlib.reload(memory_mod)
    fabric = memory_mod.MemoryFabric()
    assert fabric.degraded() == []
    assert all(b == "InMemoryBackend" for b in fabric.backends().values())
