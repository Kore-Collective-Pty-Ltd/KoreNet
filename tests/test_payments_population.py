"""Offline tests for the canonical payments population/backfill (no live DB).

Exercises build_population_plan (READ-ONLY plan) and PopulationExecutor
(dry-run by default; actual inserts guarded and idempotent) with an in-memory
fake reader and a fake asyncpg connection.
"""

import asyncio
<<<<<<< HEAD
from decimal import Decimal
=======
import json
from decimal import Decimal
from pathlib import Path
>>>>>>> origin/main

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
<<<<<<< HEAD
    build_population_plan,
=======
    build_repository_evidence_manifest,
    build_population_plan,
    verify_external_evidence,
>>>>>>> origin/main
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
    """Fake asyncpg connection recording INSERT calls; simulates the NOT EXISTS guard."""

    def __init__(self, existing_uetrs: set[str] | None = None):
        self._existing = set(existing_uetrs or set())
        self.calls: list[tuple] = []

    async def execute(self, sql: str, *args):
        self.calls.append((sql, args))
        uetr = args[0]
        if uetr in self._existing:
            return "INSERT 0 0"  # guard skipped
        self._existing.add(uetr)
        return "INSERT 0 1"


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
    assert row.sync_status == "BACKFILL:public.settlement_transactions"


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
    assert len(conn.calls) == 2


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
    assert "ON CONFLICT (uetr) DO NOTHING" in sql
    assert "RETURNING uetr" in sql
    assert "FROM claimed" in sql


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
        .Path("db/migrations/20260720_payments_convergence_backfill.sql")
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
        .Path("db/migrations/20260720_payments_convergence_backfill.sql")
        .read_text(encoding="utf-8")
    )

    assert "CREATE TABLE IF NOT EXISTS public.payment_uetr_registry" in migration
    assert "uetr        TEXT PRIMARY KEY" in migration
    assert "SELECT DISTINCT uetr, 'existing-canonical'" in migration
    assert "FROM public.transactions" in migration
    assert "ON CONFLICT (uetr) DO NOTHING" in migration
<<<<<<< HEAD
=======


def test_standard_bank_repository_evidence_is_consolidated_fail_closed():
    repo_root = Path(__file__).resolve().parents[1]
    manifest = build_repository_evidence_manifest(repo_root, "KORE-STB-C0DA407176EA")

    assert manifest.uetr == "805107d0-19e5-4a98-8561-c1a09270309f"
    assert manifest.amount == Decimal("2720007000.00")
    assert manifest.currency == "ZAR"
    assert manifest.trust_status == "ACTIVE"
    assert manifest.settlement_rail == "RTGS/SAMOS"
    assert manifest.uetr_lookup_eligible is False
    assert manifest.operational_bank_reference is None
    assert manifest.ready_for_operational_ingestion is False
    assert all(item.exists for item in manifest.files)
    assert all(item.hash_matches is not False for item in manifest.files)
    assert "beneficiary payment enablement is false" in manifest.blockers
    assert (
        "source vault is not transaction-bound to the payment evidence"
        in manifest.blockers
    )
    assert (
        "genuine SAMOS/RTGS settlement reference is pending bank handling"
        in manifest.limitations
    )


def test_repository_evidence_rejects_source_identity_mismatch(tmp_path: Path):
    (tmp_path / "config" / "koreid").mkdir(parents=True)
    (tmp_path / "evidence").mkdir()
    source = {
        "transfer_config": {
            "kore_id": "WRONG",
            "uetr": "uetr-1",
            "transfer_id": "transfer-1",
            "amount": {"value": "1.00", "currency": "ZAR"},
        }
    }
    (tmp_path / "evidence" / "source.json").write_text(
        json.dumps(source), encoding="utf-8"
    )
    registry = {
        "records": {
            "KORE-EXPECTED": {
                "source": "evidence/source.json",
                "payment": {
                    "uetr": "uetr-1",
                    "transferId": "transfer-1",
                    "amount": "1.00",
                    "currency": "ZAR",
                },
            }
        }
    }
    (tmp_path / "config" / "koreid" / "current-koreid-records.json").write_text(
        json.dumps(registry), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="canonical/source evidence mismatch: koreId"):
        build_repository_evidence_manifest(tmp_path, "KORE-EXPECTED")


def test_external_evidence_is_hash_verified_without_copying(tmp_path: Path):
    evidence_path = tmp_path / "evidence.pdf"
    evidence_path.write_bytes(b"verified evidence")
    expected = __import__("hashlib").sha256(b"verified evidence").hexdigest()

    evidence = verify_external_evidence(evidence_path, expected.upper())

    assert evidence.exists is True
    assert evidence.sha256 == expected
    assert evidence.hash_matches is True
    assert evidence.path == str(evidence_path)
    assert evidence.classification == "EXTERNAL_DOCUMENT"
    assert evidence.independent is True


def test_refreshed_payment_pack_is_ingested_as_generated_support(tmp_path: Path):
    refresh = tmp_path / "payment-pack-refresh.pdf"
    refresh.write_bytes(b"generated payment pack refresh")
    repo_root = Path(__file__).resolve().parents[1]

    manifest = build_repository_evidence_manifest(
        repo_root,
        "KORE-STB-C0DA407176EA",
        external_evidence_paths={"payment_pack_refresh": refresh},
    )

    evidence = next(item for item in manifest.files if item.path == str(refresh))
    assert evidence.exists is True
    assert evidence.sha256
    assert evidence.classification == "GENERATED_PAYMENT_PACK_REFRESH"
    assert evidence.independent is False
    assert (
        "receiving-bank final posting/settlement acknowledgement is pending"
        in manifest.blockers
    )
>>>>>>> origin/main
