"""Offline tests for the canonical payments population/backfill (no live DB).

Exercises build_population_plan (READ-ONLY plan) and PopulationExecutor
(dry-run by default; actual inserts guarded and idempotent) with an in-memory
fake reader and a fake async SQL connection (``_AsyncSqlConn`` surface).
"""

import asyncio
from decimal import Decimal

import pytest

from korenet_infrastructure.reconciliation.payments_convergence import (
    PaymentRecord,
    Store,
)
from korenet_infrastructure.reconciliation.payments_population import (
    SOURCE_PRECEDENCE,
    CanonicalRow,
    PopulationExecutor,
    PopulationResult,
    build_population_plan,
)


class FakeReader:
    """In-memory read-only store reader for tests."""

    def __init__(self, data: dict[Store, list[PaymentRecord]]):
        self._data = data

    def records(self, store: Store):
        return self._data.get(store, [])


def _rec(uetr, store, amount=None, currency="USD", status="PENDING"):
    return PaymentRecord(
        uetr=uetr,
        store=store,
        status=status,
        amount=(Decimal(amount) if amount is not None else None),
        currency=currency,
        payment_id=f"PAY-{uetr[:6]}",
        kore_id=f"KORE-{uetr[:6]}",
        settlement_reference=f"REF-{uetr[:6]}",
        corridor_code="US-ZA",
    )


class FakeConnection:
    """Fake async SQL connection recording calls; simulates the NOT EXISTS claim."""

    def __init__(self, existing_uetrs: set[str] | None = None):
        self._existing = set(existing_uetrs or set())
        self.calls: list[tuple] = []

    def transaction(self):
        return _FakeTxn()

    async def execute(self, sql: str, *args):
        self.calls.append((sql, args))
        if "payment_uetr_registry" in sql:
            uetr = args[0]
            if uetr in self._existing:
                return "UPDATE 0"  # claim lost — uetr already registered
            self._existing.add(uetr)
            return "UPDATE 1"
        return "UPDATE 1"


class _FakeTxn:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


U_CANON = "11111111111111111111111111111111AAAA"
U_MISS_SET = "22222222222222222222222222222222BBBB"
U_MISS_FIN = "33333333333333333333333333333333CCCC"


def test_plan_skips_uetrs_already_canonical():
    data = {
        Store.CORE: [_rec(U_CANON, Store.CORE, "100.00")],
        Store.SETTLEMENT: [_rec(U_CANON, Store.SETTLEMENT, "100.00")],
    }
    plan = build_population_plan(FakeReader(data))
    assert plan == []  # already in canonical -> nothing to insert


def test_plan_includes_missing_uetrs():
    data = {
        Store.CORE: [_rec(U_CANON, Store.CORE, "100.00")],
        Store.SETTLEMENT: [_rec(U_MISS_SET, Store.SETTLEMENT, "50.00")],
        Store.FINALITY: [_rec(U_MISS_FIN, Store.FINALITY, "75.00")],
    }
    plan = build_population_plan(FakeReader(data))
    uetrs = {row.uetr for row in plan}
    assert uetrs == {U_MISS_SET, U_MISS_FIN}
    assert all(isinstance(r, CanonicalRow) for r in plan)


def test_plan_respects_source_precedence():
    # Same UETR missing from canonical but present in SETTLEMENT and SA.
    # SETTLEMENT has higher precedence and must win.
    u = "44444444444444444444444444444444DDDD"
    data = {
        Store.SA: [_rec(u, Store.SA, "9.99")],
        Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "50.00")],
    }
    plan = build_population_plan(FakeReader(data))
    assert len(plan) == 1
    assert plan[0].source_store == Store.SETTLEMENT
    assert SOURCE_PRECEDENCE.index(Store.SETTLEMENT) < SOURCE_PRECEDENCE.index(Store.SA)


def test_canonical_row_sync_status_provenance():
    row = CanonicalRow(
        uetr=U_MISS_SET,
        status="PENDING",
        amount=Decimal("50.00"),
        currency="USD",
        payment_id="PAY-1",
        kore_id="KORE-1",
        settlement_reference="REF-1",
        corridor_code="US-ZA",
        source_store=Store.SETTLEMENT,
    )
    assert row.sync_status == "BACKFILL:dbo.settlement_transactions"


def test_missing_status_defaults_to_unknown_not_fabricated():
    u = "55555555555555555555555555555555EEEE"
    data = {Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "1.00", status=None)]}
    plan = build_population_plan(FakeReader(data))
    assert len(plan) == 1
    assert plan[0].status == "UNKNOWN"  # never a fabricated live state


def test_execute_dry_run_writes_nothing():
    data = {Store.SETTLEMENT: [_rec(U_MISS_SET, Store.SETTLEMENT, "50.00")]}
    plan = build_population_plan(FakeReader(data))
    conn = FakeConnection()
    executor = PopulationExecutor(conn)
    result = asyncio.run(executor.execute(plan, dry_run=True))
    assert isinstance(result, PopulationResult)
    assert result.dry_run is True
    assert result.planned == 1
    assert result.inserted == 0
    assert conn.calls == []  # NO write performed in dry-run


def test_population_plan_rejects_invalid_amount():
    data = {Store.SETTLEMENT: [_rec(U_MISS_SET, Store.SETTLEMENT, "50.00001")]}

    with pytest.raises(ValueError, match="scale 4"):
        build_population_plan(FakeReader(data))


def test_population_plan_rejects_non_decimal_amount():
    invalid = PaymentRecord(
        uetr=U_MISS_SET,
        store=Store.SETTLEMENT,
        amount="50.00",  # type: ignore[arg-type] - exercises runtime boundary
    )

    with pytest.raises(ValueError, match="PAYMENT_AMOUNT_INVALID") as rejected:
        build_population_plan(FakeReader({Store.SETTLEMENT: [invalid]}))

    metadata = rejected.value.metadata
    assert metadata["correlationId"]
    assert metadata["causationId"]
    assert metadata["severity"] == "HIGH"
    assert metadata["timestamp"]
    assert metadata["component"] == "payments-population"
    assert metadata["errorCode"] == "PAYMENT_AMOUNT_INVALID"


def test_execute_live_inserts_missing_only():
    data = {
        Store.SETTLEMENT: [_rec(U_MISS_SET, Store.SETTLEMENT, "50.00")],
        Store.FINALITY: [_rec(U_MISS_FIN, Store.FINALITY, "75.00")],
    }
    plan = build_population_plan(FakeReader(data))
    conn = FakeConnection()
    executor = PopulationExecutor(conn)
    result = asyncio.run(executor.execute(plan, dry_run=False))
    assert result.dry_run is False
    assert result.planned == 2
    assert result.inserted == 2
    assert len(conn.calls) == 4  # claim + insert per row


def test_execute_is_idempotent_via_db_claim():
    data = {Store.SETTLEMENT: [_rec(U_MISS_SET, Store.SETTLEMENT, "50.00")]}
    plan = build_population_plan(FakeReader(data))
    # First run claims; second run loses the registry primary-key conflict (0 rows).
    conn = FakeConnection()
    executor = PopulationExecutor(conn)
    first = asyncio.run(executor.execute(plan, dry_run=False))
    second = asyncio.run(executor.execute(plan, dry_run=False))
    assert first.inserted == 1
    assert second.inserted == 0


def test_executor_sql_uses_atomic_db_enforced_uetr_claim():
    data = {Store.SETTLEMENT: [_rec(U_MISS_SET, Store.SETTLEMENT, "50.00")]}
    conn = FakeConnection()

    asyncio.run(
        PopulationExecutor(conn).execute(
            build_population_plan(FakeReader(data)), dry_run=False
        )
    )

    sql = conn.calls[0][0]
    assert "payment_uetr_registry" in sql
    assert "WHERE NOT EXISTS" in sql
    assert "UPDLOCK" in sql and "HOLDLOCK" in sql


def test_execute_rejects_over_scale_amount_before_sql():
    row = CanonicalRow(
        uetr=U_MISS_SET,
        status="PENDING",
        amount=Decimal("50.00001"),
        currency="USD",
        payment_id="PAY-1",
        kore_id="KORE-1",
        settlement_reference="REF-1",
        corridor_code="US-ZA",
        source_store=Store.SETTLEMENT,
    )
    conn = FakeConnection()

    with pytest.raises(ValueError, match="scale 4"):
        asyncio.run(PopulationExecutor(conn).execute([row], dry_run=False))

    assert conn.calls == []


@pytest.mark.parametrize(
    "amount",
    [Decimal("NaN"), Decimal("Infinity"), Decimal("1E+2"), Decimal("1.00001")],
)
def test_execute_rejects_non_exact_amounts_before_sql(amount):
    row = CanonicalRow(
        uetr=U_MISS_SET,
        status="PENDING",
        amount=amount,
        currency="USD",
        payment_id="PAY-1",
        kore_id="KORE-1",
        settlement_reference="REF-1",
        corridor_code="US-ZA",
        source_store=Store.SETTLEMENT,
    )
    conn = FakeConnection()

    with pytest.raises(ValueError):
        asyncio.run(PopulationExecutor(conn).execute([row], dry_run=False))

    assert conn.calls == []


def test_migration_enforces_exact_amount_checks_for_new_writes():
    migration = (
        __import__("pathlib")
        .Path(
            "retired/pg-deploy-db-migrations/20260720_payments_convergence_backfill.sql"
        )
        .read_text(encoding="utf-8")
    )

    assert "chk_transactions_amount_finite_exact" in migration
    assert "ALTER COLUMN amount TYPE NUMERIC" in migration
    assert "SCALE(amount) <= 4" in migration
    assert "ABS(amount) < 100000000000000000000" in migration
    assert "amount::TEXT NOT IN ('NaN', 'Infinity', '-Infinity')" in migration
    assert ") NOT VALID;" in migration


def test_migration_seeds_duplicate_safe_uetr_claim_registry():
    migration = (
        __import__("pathlib")
        .Path(
            "retired/pg-deploy-db-migrations/20260720_payments_convergence_backfill.sql"
        )
        .read_text(encoding="utf-8")
    )

    assert "CREATE TABLE IF NOT EXISTS public.payment_uetr_registry" in migration
    assert "uetr        TEXT PRIMARY KEY" in migration
    assert "SELECT DISTINCT uetr, 'existing-canonical'" in migration
    assert "FROM public.transactions" in migration
    assert "ON CONFLICT (uetr) DO NOTHING" in migration
