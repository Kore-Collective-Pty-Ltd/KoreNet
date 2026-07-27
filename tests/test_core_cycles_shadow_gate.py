"""Shadow-mode rehearsal tests for the sovereign stack core cycles.

These prove the mutating cycles measure instead of mutate unless writes are
explicitly enabled, so a rehearsal can never move settlement state.
"""

from __future__ import annotations

import asyncio
import sys
import types

import pytest

from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    SovereignStackUnifiedOrchestrator,
)

# Cycles that issue UPDATE/INSERT statements against the canonical stores.
MUTATING_CYCLES = (
    "_cycle_uetr",
    "_cycle_account_unification",
    "_cycle_settlement_finalisation",
    "_cycle_reconciliation",
    "_cycle_ledger_truth",
)


class RecordingConnection:
    """asyncpg-like connection that records every statement it is given."""

    def __init__(self, count: int = 7) -> None:
        self.statements: list[str] = []
        self._count = count

    async def fetchval(self, sql: str, *args: object) -> int:
        self.statements.append(sql)
        return self._count

    async def fetch(self, sql: str, *args: object) -> list[object]:
        self.statements.append(sql)
        return []

    async def execute(self, sql: str, *args: object) -> str:
        self.statements.append(sql)
        return "UPDATE 0"

    async def close(self) -> None:
        return None

    @property
    def mutating_statements(self) -> list[str]:
        out = []
        for s in self.statements:
            head = s.strip().upper()
            if "UPDATE " in head or "INSERT INTO" in head or "DELETE FROM" in head:
                out.append(s)
        return out


@pytest.fixture
def fake_asyncpg(monkeypatch: pytest.MonkeyPatch) -> RecordingConnection:
    conn = RecordingConnection()

    async def _connect(*_args: object, **_kwargs: object) -> RecordingConnection:
        return conn

    module = types.ModuleType("asyncpg")
    module.connect = _connect  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "asyncpg", module)
    return conn


def _orchestrator(live: bool, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgres://fake/db")
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "true" if live else "")
    return SovereignStackUnifiedOrchestrator()


# --------------------------------------------------------------------------- #
#  Fail-closed flag
# --------------------------------------------------------------------------- #
def test_live_effect_defaults_to_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", raising=False)
    assert SovereignStackUnifiedOrchestrator().live_effect is False


@pytest.mark.parametrize("value", ["TRUE", "True", "1", "yes", " true", ""])
def test_only_literal_true_enables_writes(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A typo or truthy-looking value must not arm the writer loop."""
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", value)
    assert SovereignStackUnifiedOrchestrator().live_effect is False


# --------------------------------------------------------------------------- #
#  Shadow rehearsal
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("cycle_name", MUTATING_CYCLES)
def test_shadow_mode_issues_no_mutating_statement(
    cycle_name: str,
    fake_asyncpg: RecordingConnection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The core rehearsal must never write to the canonical stores."""
    orchestrator = _orchestrator(live=False, monkeypatch=monkeypatch)

    result = asyncio.run(getattr(orchestrator, cycle_name)())

    assert result.status == "SHADOW"
    assert fake_asyncpg.mutating_statements == []


@pytest.mark.parametrize("cycle_name", MUTATING_CYCLES)
def test_shadow_result_reports_would_be_count_and_is_sealed(
    cycle_name: str,
    fake_asyncpg: RecordingConnection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rehearsal is evidence: it must be counted and LICK-sealed."""
    orchestrator = _orchestrator(live=False, monkeypatch=monkeypatch)

    result = asyncio.run(getattr(orchestrator, cycle_name)())

    assert result.items_processed == 7
    assert result.lick_signature
    assert any("no write performed" in e for e in result.errors)


@pytest.mark.parametrize("cycle_name", MUTATING_CYCLES)
def test_live_mode_does_issue_mutating_statements(
    cycle_name: str,
    fake_asyncpg: RecordingConnection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Guard against the gate silently disabling the cycle altogether."""
    orchestrator = _orchestrator(live=True, monkeypatch=monkeypatch)

    result = asyncio.run(getattr(orchestrator, cycle_name)())

    assert result.status != "SHADOW"
    assert fake_asyncpg.mutating_statements, "live mode issued no write"


def test_shadow_mode_skips_cleanly_without_a_dsn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No database configured must SKIP, never silently claim success."""
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "")
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "")
    orchestrator = SovereignStackUnifiedOrchestrator()

    result = asyncio.run(orchestrator._cycle_settlement_finalisation())

    assert result.status == "SKIPPED"
