"""The bank ledger-sync cycle must report an unfed pipeline, not a healthy consumer.

fnb-ledger-sync sat at Ready 1/1 with zero messages while sibling subscriptions on
the same topic held a backlog, and nothing reported it. These tests pin that an
idle-because-unfed pipeline surfaces as STALLED, and that the cycle never consumes
or settles a message while looking.
"""

from __future__ import annotations

import asyncio
import sys
import types

import pytest

from korenet_infrastructure.orchestration import globalpipelines_orchestrator as gp
from korenet_infrastructure.orchestration.globalpipelines_orchestrator import (
    GlobalPipelinesOrchestrator,
)


def _run(coro):
    return asyncio.run(coro)


class _Props:
    def __init__(self, active: int, dead: int) -> None:
        self.active_message_count = active
        self.dead_letter_message_count = dead


class _FakeAdmin:
    """Records every call so the test can prove nothing was consumed."""

    calls: list[tuple[str, str]] = []

    def __init__(self, fqdn, credential) -> None:
        self._counts = _FakeAdmin.counts

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get_subscription_runtime_properties(self, topic, subscription):
        _FakeAdmin.calls.append((topic, subscription))
        active, dead = self._counts
        return _Props(active, dead)


class _FakeCredential:
    def __init__(self, *a, **kw) -> None:
        pass

    async def close(self) -> None:
        return None


@pytest.fixture
def _fake_bus(monkeypatch):
    """Install fake azure.identity.aio + azure.servicebus.aio.management modules."""
    identity = types.ModuleType("azure.identity.aio")
    identity.DefaultAzureCredential = _FakeCredential
    management = types.ModuleType("azure.servicebus.aio.management")
    management.ServiceBusAdministrationClient = _FakeAdmin

    monkeypatch.setitem(sys.modules, "azure.identity.aio", identity)
    monkeypatch.setitem(sys.modules, "azure.servicebus.aio.management", management)
    _FakeAdmin.calls = []
    yield


def _orchestrator(monkeypatch, fqdn: str = "korenet-servicebus.servicebus.windows.net"):
    orch = GlobalPipelinesOrchestrator()
    monkeypatch.setattr(orch._core, "_sb_fqdn", fqdn, raising=False)
    return orch


def test_ledger_sync_cycle_is_part_of_the_extended_batch(monkeypatch, _fake_bus):
    _FakeAdmin.counts = (0, 0)
    orch = _orchestrator(monkeypatch)
    results = _run(orch.run_extended_cycle_once())
    domains = {r.domain for r in results}
    assert "bank_ledger_sync" in domains, (
        "ledger sync must be a reported pipeline; an unmonitored consumer is how "
        "fnb-ledger-sync stayed silently unfed"
    )
    entry = next(r for r in results if r.domain == "bank_ledger_sync")
    assert entry.lick_signature
    assert entry.finished_at


def test_unfed_subscription_reports_stalled_not_ok(monkeypatch, _fake_bus):
    _FakeAdmin.counts = (0, 0)
    orch = _orchestrator(monkeypatch)
    result = _run(orch._cycle_bank_ledger_sync())
    assert result.status == "STALLED"
    joined = " ".join(result.errors)
    assert "fnb-ledger-sync" in joined
    assert "LedgerTransactionCanonicalized" in joined


def test_flowing_subscription_reports_ok(monkeypatch, _fake_bus):
    _FakeAdmin.counts = (7, 0)
    orch = _orchestrator(monkeypatch)
    result = _run(orch._cycle_bank_ledger_sync())
    assert result.status == "OK"


def test_dead_lettered_events_warn_for_operator_triage(monkeypatch, _fake_bus):
    _FakeAdmin.counts = (0, 3)
    orch = _orchestrator(monkeypatch)
    result = _run(orch._cycle_bank_ledger_sync())
    assert result.status == "WARN"
    assert "dead-lettered" in " ".join(result.errors)


def test_cycle_never_consumes_or_settles_a_message(monkeypatch, _fake_bus):
    _FakeAdmin.counts = (5, 0)
    orch = _orchestrator(monkeypatch)
    _run(orch._cycle_bank_ledger_sync())
    # Reading runtime properties is the only broker interaction permitted; a
    # receive here would steal events from the worker that must process them.
    assert _FakeAdmin.calls == [(gp.LEDGER_SYNC_TOPIC, "fnb-ledger-sync")]


def test_missing_service_bus_is_skipped_not_ok(monkeypatch, _fake_bus):
    _FakeAdmin.counts = (0, 0)
    orch = _orchestrator(monkeypatch, fqdn="")
    result = _run(orch._cycle_bank_ledger_sync())
    assert result.status == "SKIPPED"
    assert result.lick_signature
