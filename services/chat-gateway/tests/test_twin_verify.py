"""Tests for digital-twin verification against the PRIME instance registry.

Ensures a client-supplied twinInstanceId is only treated as "registered" when
PRIME actually knows it, "not-registered" when PRIME is reachable but has no
such instance, and "unknown" (fail-open) when PRIME cannot be reached — so the
persona never falsely claims to be a registered twin.
"""
from __future__ import annotations

import asyncio
import sys
import time
import types
from pathlib import Path

_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.agents import AgentRegistry, AgentTwin  # noqa: E402
from app.config import Settings  # noqa: E402


def _run(coro):
    return asyncio.run(coro)


def _registry() -> AgentRegistry:
    return AgentRegistry(Settings())


def test_no_twin_requested() -> None:
    reg = _registry()
    status, twin = _run(reg.verify_twin(None, "benjii-prime", ""))
    assert status == "none" and twin is None


def test_registered_and_not_registered_from_cache() -> None:
    reg = _registry()
    # Seed a fresh, PRIME-reachable cache so no HTTP round-trip occurs.
    reg._twin_cache = {"benjii-prime": [AgentTwin(instanceId="inst-123", status="registered")]}
    reg._twin_cache_ts = time.monotonic()
    reg._prime_reachable = True

    status, twin = _run(reg.verify_twin(None, "benjii-prime", "inst-123"))
    assert status == "registered" and twin is not None and twin.instanceId == "inst-123"

    status2, twin2 = _run(reg.verify_twin(None, "benjii-prime", "ghost-999"))
    assert status2 == "not-registered" and twin2 is None


def test_unknown_when_prime_never_reached(monkeypatch) -> None:
    reg = _registry()

    async def _fake_fetch(_client):
        reg._prime_reachable = False
        return {}

    monkeypatch.setattr(reg, "fetch_twins", _fake_fetch)
    status, twin = _run(reg.verify_twin(None, "benjii-prime", "inst-123"))
    assert status == "unknown" and twin is None
