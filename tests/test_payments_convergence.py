"""Offline tests for payments convergence + shadow CRM projection (no live DB)."""

import asyncio
from decimal import Decimal

import pytest

from korenet_infrastructure.reconciliation.payments_convergence import (
    CANONICAL_STORE,
    ERROR_TOPIC,
    PaymentRecord,
    ShadowCrmRow,
    Store,
    parse_money,
    project_crm_shadow,
    reconcile,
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
    )


def test_parse_money_rejects_float():
    with pytest.raises(ValueError):
        parse_money(1.23)  # float has no exact representation — fail closed

    with pytest.raises(ValueError):
        parse_money(True)


def test_parse_money_accepts_exact():
    assert parse_money("100.50") == Decimal("100.50")
    assert parse_money(42) == Decimal(42)
    assert parse_money(Decimal("7.7")) == Decimal("7.7")


@pytest.mark.parametrize(
    "value",
    [
        "1.00001",
        "1e2",
        Decimal("NaN"),
        Decimal("Infinity"),
        "100000000000000000000.0000",
        "100000000000000000000",
    ],
)
def test_parse_money_rejects_values_postgres_would_round_or_cannot_store(value):
    with pytest.raises(ValueError):
        parse_money(value)


def test_asyncpg_reader_quarantines_invalid_source_amount():
    class SourceConnection:
        async def fetch(self, _sql):
            return [
                {
                    "uetr": "SOURCE-UETR",
                    "status": "PENDING",
                    "amount": "1.00001",
                    "currency": "USD",
                    "payment_id": None,
                    "kore_id": None,
                    "settlement_reference": None,
                    "corridor_code": None,
                }
            ]

    from korenet_infrastructure.reconciliation.payments_convergence import (
        AsyncpgPaymentStoreReader,
    )

    reader = AsyncpgPaymentStoreReader(SourceConnection())
    asyncio.run(reader.load(correlation_id="cid", causation_id="cause"))

    assert all(reader.records(store) == [] for store in Store)
    assert len(reader.quarantined) == len(Store)
    event = reader.quarantined[0].to_event()
    assert event["correlationId"] == "cid"
    assert event["causationId"] == "cause"
    assert event["errorCode"] == "PAYMENT_AMOUNT_INVALID"


def test_fully_reconciled_has_no_drift():
    u = "11111111111111111111111111111111AAAA"
    data = {s: [_rec(u, s, "100.00")] for s in Store}
    report = reconcile(FakeReader(data))
    assert report.distinct_uetrs == 1
    assert report.reconciled_all == 1
    assert report.orphaned_single_store == 0
    assert report.drift == []


def test_orphan_not_in_canonical_flagged():
    u = "22222222222222222222222222222222BBBB"
    # Only in SETTLEMENT, not in canonical CORE.
    data = {Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "50.00")]}
    report = reconcile(FakeReader(data))
    assert report.orphaned_single_store == 1
    kinds = {d.kind for d in report.drift}
    assert "ORPHAN_NOT_IN_CANONICAL" in kinds
    events = report.to_events()
    assert events and events[0]["topic"] == ERROR_TOPIC
    assert events[0]["event"] == "PAYMENT_STORE_DRIFT"


def test_missing_in_store_flagged():
    u = "33333333333333333333333333333333CCCC"
    # In canonical only.
    data = {Store.CORE: [_rec(u, Store.CORE, "10.00")]}
    report = reconcile(FakeReader(data))
    missing = [d for d in report.drift if d.kind == "MISSING_IN_STORE"]
    # Missing from all three projected stores.
    assert len(missing) == 3


def test_amount_mismatch_flagged():
    u = "44444444444444444444444444444444DDDD"
    data = {
        Store.CORE: [_rec(u, Store.CORE, "100.00")],
        Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "100.01")],
        Store.FINALITY: [_rec(u, Store.FINALITY, "100.00")],
        Store.SA: [_rec(u, Store.SA, "100.00")],
    }
    report = reconcile(FakeReader(data))
    mism = [d for d in report.drift if d.kind == "AMOUNT_MISMATCH"]
    assert len(mism) == 1
    assert "100.01" in mism[0].detail


def test_crm_shadow_projection_is_canonical_only_and_dry_run():
    u1 = "55555555555555555555555555555555EEEE"
    u2 = "66666666666666666666666666666666FFFF"
    data = {
        Store.CORE: [_rec(u1, Store.CORE, "1.00", status="SETTLED")],
        # u2 only in settlement — must NOT appear in the canonical-based projection.
        Store.SETTLEMENT: [_rec(u2, Store.SETTLEMENT, "2.00")],
    }
    rows = project_crm_shadow(FakeReader(data))
    assert all(isinstance(r, ShadowCrmRow) for r in rows)
    uetrs = {r.uetr for r in rows}
    assert uetrs == {u1}
    assert rows[0].status == "SETTLED"
    assert rows[0].amount == Decimal("1.00")


def test_canonical_store_is_core():
    assert CANONICAL_STORE == Store.CORE
