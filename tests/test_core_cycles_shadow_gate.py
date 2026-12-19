"""Shadow-mode rehearsal tests for the sovereign stack core cycles.

These prove the mutating cycles measure instead of mutate unless writes are
explicitly enabled, so a rehearsal can never move settlement state.
"""

from __future__ import annotations

import asyncio
import sys
import types

import pytest

import korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator as orchestrator_module
from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    SovereignStackUnifiedOrchestrator,
)

# Placeholder ADO string: never dialled, every cycle connects via the patched
# ``asyncpg_connect`` (the pyodbc-backed SQL Server shim).
FAKE_SQL_DSN = "Server=tcp:fake.invalid,1433;Database=KoreNetTest"

# Cycles that issue UPDATE/INSERT statements against the canonical stores.
MUTATING_CYCLES = (
    "_cycle_uetr",
    "_cycle_account_unification",
    "_cycle_settlement_finalisation",
    "_cycle_reconciliation",
    "_cycle_ledger_truth",
    "_cycle_instrument_validation",
)


class RecordingConnection:
    """SQL-shim-like connection that records every statement it is given."""

    def __init__(self, count: int = 7) -> None:
        self.statements: list[str] = []
        self._count = count

    async def fetchval(self, sql: str, *args: object) -> int:
        self.statements.append(sql)
        return self._count

    async def fetch(self, sql: str, *args: object) -> list[object]:
        self.statements.append(sql)
        # instrument validation writes per row, so it needs one to iterate.
        if "ncd_issuances" in sql:
            return [{"id": 1, "isin": "US0378331005", "cusip": None, "cins": None}]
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


def _patch_connect(
    monkeypatch: pytest.MonkeyPatch, conn: RecordingConnection
) -> RecordingConnection:
    """Route the orchestrator's SQL shim to ``conn`` so no driver is dialled."""

    async def _connect(*_args: object, **_kwargs: object) -> RecordingConnection:
        return conn

    monkeypatch.setattr(orchestrator_module, "asyncpg_connect", _connect)
    return conn


@pytest.fixture
def fake_asyncpg(monkeypatch: pytest.MonkeyPatch) -> RecordingConnection:
    return _patch_connect(monkeypatch, RecordingConnection())


def _orchestrator(live: bool, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", FAKE_SQL_DSN)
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
    for key in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
        "SQL_SERVER",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "")
    orchestrator = SovereignStackUnifiedOrchestrator()

    result = asyncio.run(orchestrator._cycle_settlement_finalisation())

    assert result.status == "SKIPPED"


def test_uetr_cycle_uses_verified_lowercase_transactions_contract(
    fake_asyncpg: RecordingConnection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = _orchestrator(live=False, monkeypatch=monkeypatch)

    result = asyncio.run(orchestrator._cycle_uetr())

    sql = "\n".join(fake_asyncpg.statements)
    assert result.status == "SHADOW"
    assert "dbo.transactions" in sql
    assert "WHERE uetr IS NULL OR uetr = ''" in sql
    assert '"Transactions"' not in sql
    assert '"Uetr"' not in sql


def test_account_unification_uses_canonical_ledger_uniqueness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class CanonicalLedgerConnection(RecordingConnection):
        async def fetchval(self, sql: str, *args: object) -> int | bool:
            self.statements.append(sql)
            if "OBJECT_ID(N'dbo.Accounts') IS NOT NULL" in sql:
                return False
            if "OBJECT_ID(N'ledger.ledger_accounts') IS NOT NULL" in sql:
                return True
            if "GROUP BY account_id" in sql:
                return 0
            raise AssertionError(f"unexpected SQL: {sql}")

    connection = _patch_connect(monkeypatch, CanonicalLedgerConnection())
    orchestrator = _orchestrator(live=False, monkeypatch=monkeypatch)

    result = asyncio.run(orchestrator._cycle_account_unification())

    assert result.status == "SHADOW"
    assert result.items_processed == 0
    assert result.lick_signature
    assert result.errors == [
        "canonical ledger.ledger_accounts account_id uniqueness verified; "
        "no legacy external_id merge required"
    ]
    assert connection.mutating_statements == []


# --------------------------------------------------------------------------- #
#  Non-SQL writers: schema DDL and the remote ULL sync
# --------------------------------------------------------------------------- #
def test_migrations_applies_no_ddl_in_shadow_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rehearsal must not apply schema migrations."""
    applied: list[str] = []

    def _explode() -> dict[str, object]:
        applied.append("apply_settlement_status_column")
        return {"applied": ["settlement_status"], "status": "OK"}

    module = types.ModuleType(
        "korenet_infrastructure.migrations.apply_settlement_status_column"
    )
    module.run = _explode  # type: ignore[attr-defined]
    monkeypatch.setitem(
        sys.modules,
        "korenet_infrastructure.migrations.apply_settlement_status_column",
        module,
    )
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "")

    result = asyncio.run(SovereignStackUnifiedOrchestrator()._cycle_migrations())

    assert result.status == "SHADOW"
    assert applied == [], "shadow mode applied a migration"
    assert result.lick_signature


def test_migrations_does_apply_in_live_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Guard against the gate disabling migrations altogether."""
    applied: list[str] = []

    def _apply() -> dict[str, object]:
        applied.append("apply_settlement_status_column")
        return {"applied": ["settlement_status"], "status": "OK"}

    module = types.ModuleType(
        "korenet_infrastructure.migrations.apply_settlement_status_column"
    )
    module.run = _apply  # type: ignore[attr-defined]
    monkeypatch.setitem(
        sys.modules,
        "korenet_infrastructure.migrations.apply_settlement_status_column",
        module,
    )
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "true")

    result = asyncio.run(SovereignStackUnifiedOrchestrator()._cycle_migrations())

    assert result.status != "SHADOW"
    assert applied == ["apply_settlement_status_column"]


def test_uv_sync_issues_no_request_in_shadow_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rehearsal must not POST the ULL sync, which mutates remote state."""

    class _Exploding:
        def ClientSession(self, *_a: object, **_k: object) -> object:
            raise AssertionError("shadow mode opened an HTTP session")

    monkeypatch.setitem(sys.modules, "aiohttp", _Exploding())
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "")

    result = asyncio.run(SovereignStackUnifiedOrchestrator()._cycle_uv_sync())

    assert result.status == "SHADOW"
    assert result.lick_signature
    assert any("no request issued" in e for e in result.errors)


# --------------------------------------------------------------------------- #
#  Cycles that delegate to a mutating module
# --------------------------------------------------------------------------- #
DELEGATING_CYCLES = {
    "_cycle_topology": "TopologyHydrationOrchestrator.hydrate_all()",
    "_cycle_aiml": "AiMlPipelineOrchestrator.run_inference_cycle()",
    "_cycle_hydration": "AccountHydrationOrchestrator.hydrate()",
    "_cycle_ledger_merge": "GlobalLedgerSyncOrchestrator.run_sync_cycle()",
    "_cycle_rails": "RailDispatcher.repair_routing_tables()",
}


@pytest.mark.parametrize("cycle_name,operation", sorted(DELEGATING_CYCLES.items()))
def test_delegating_cycles_invoke_nothing_in_shadow_mode(
    cycle_name: str, operation: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """These delegate to modules that mutate, so a rehearsal must not call them.

    Any import of the downstream module fails the test, which is stricter than
    checking the call itself.
    """
    import builtins

    real_import = builtins.__import__
    forbidden = (
        "topology_hydration_orchestrator",
        "ai_ml_pipeline_orchestrator",
        "account_hydration_orchestrator",
        "global_ledger_sync_orchestrator",
        "rail_dispatcher",
    )

    def _guard(name: str, *args: object, **kwargs: object) -> object:
        if any(f in name for f in forbidden):
            raise AssertionError(f"shadow mode imported {name}")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", _guard)
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "")

    result = asyncio.run(getattr(SovereignStackUnifiedOrchestrator(), cycle_name)())

    assert result.status == "SHADOW"
    assert result.lick_signature
    assert any(operation in e for e in result.errors)


def test_every_cycle_is_gated() -> None:
    """No cycle may be added later without a shadow gate."""
    import inspect

    import korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator as mod

    ungated = []
    for name, fn in inspect.getmembers(
        SovereignStackUnifiedOrchestrator, inspect.isfunction
    ):
        if not name.startswith("_cycle_"):
            continue
        if "_live_effect" not in inspect.getsource(fn):
            ungated.append(name)

    assert ungated == [], f"cycles missing a shadow gate: {ungated}"
    assert mod  # module import is part of the assertion surface
