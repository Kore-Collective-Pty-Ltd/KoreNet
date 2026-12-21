"""Offline tests for payments convergence + shadow CRM projection (no live DB)."""

import asyncio
from decimal import Decimal

import pytest

from korenet_infrastructure.reconciliation.payments_convergence import (
    CANONICAL_STORE,
    ERROR_TOPIC,
    DriftPublishError,
    PaymentRecord,
    ShadowCrmRow,
    Store,
    parse_money,
    project_crm_shadow,
    publish_report,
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


class RecordingPublisher:
    """Captures published events; optionally fails on the nth call."""

    def __init__(self, fail_on: int | None = None):
        self.sent: list[tuple[str, dict]] = []
        self._fail_on = fail_on

    def __call__(self, topic_name: str, payload: dict):
        if self._fail_on is not None and len(self.sent) == self._fail_on:
            raise RuntimeError("broker unavailable")
        self.sent.append((topic_name, payload))
        return {"ok": True}


def test_orphan_rate_is_zero_for_empty_estate():
    report = reconcile(FakeReader({}))
    assert report.orphan_rate == Decimal("0.0000")


def test_orphan_rate_reported():
    orphan = "55555555555555555555555555555555EEEE"
    reconciled = "66666666666666666666666666666666FFFF"
    data = {s: [_rec(reconciled, s, "5.00")] for s in Store}
    data[Store.SETTLEMENT] = list(data[Store.SETTLEMENT]) + [
        _rec(orphan, Store.SETTLEMENT, "9.00")
    ]
    report = reconcile(FakeReader(data))
    assert report.distinct_uetrs == 2
    assert report.orphaned_single_store == 1
    assert report.orphan_rate == Decimal("0.5000")
    assert report.summary_event()["orphanRate"] == "0.5000"


def test_publish_report_emits_summary_even_when_clean():
    u = "77777777777777777777777777777777AAAA"
    data = {s: [_rec(u, s, "1.00")] for s in Store}
    report = reconcile(FakeReader(data))
    assert report.drift == []

    publisher = RecordingPublisher()
    events = publish_report(report, publisher, correlation_id="cid-clean")

    # A silent reconciler and a clean one must not look the same.
    assert len(events) == 1
    topic, payload = publisher.sent[0]
    assert topic == ERROR_TOPIC
    assert payload["event"] == "PAYMENT_STORE_CONVERGENCE"
    assert payload["correlationId"] == "cid-clean"
    assert payload["canonicalStore"] == CANONICAL_STORE.value


def test_publish_report_emits_drift_with_correlation_id():
    u = "88888888888888888888888888888888BBBB"
    data = {Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "50.00")]}
    report = reconcile(FakeReader(data))

    publisher = RecordingPublisher()
    publish_report(report, publisher, correlation_id="cid-drift")

    assert all(t == ERROR_TOPIC for t, _ in publisher.sent)
    assert all(p["correlationId"] == "cid-drift" for _, p in publisher.sent)
    kinds = {p["event"] for _, p in publisher.sent}
    assert kinds == {"PAYMENT_STORE_CONVERGENCE", "PAYMENT_STORE_DRIFT"}


def test_publish_failure_is_raised_not_swallowed():
    u = "99999999999999999999999999999999CCCC"
    data = {Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "7.00")]}
    report = reconcile(FakeReader(data))

    publisher = RecordingPublisher(fail_on=1)
    with pytest.raises(DriftPublishError) as excinfo:
        publish_report(report, publisher)

    # Unreported drift is invisible drift, so the caller must learn about it.
    assert excinfo.value.published == 1
    assert excinfo.value.total > 1


def test_runner_fails_closed_without_connection_string(monkeypatch, capsys):
    from korenet_infrastructure.reconciliation import run_payments_convergence as runner

    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("POSTGRES_CONNECTION_STRING", raising=False)

    assert runner.main(["--dry-run"]) == runner.EXIT_FAILED
    assert "PAYMENT_STORE_CONVERGENCE_FAILED" in capsys.readouterr().err


def test_runner_dry_run_signals_drift_via_exit_code(monkeypatch, capsys):
    from korenet_infrastructure.reconciliation import run_payments_convergence as runner

    u = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA1111"
    report = reconcile(FakeReader({Store.SETTLEMENT: [_rec(u, Store.SETTLEMENT, "3.00")]}))
    monkeypatch.setattr(runner, "_collect", lambda cid: (report, []))
    monkeypatch.setattr(runner.asyncio, "run", lambda coro: coro)

    # A scheduler has to be able to alert on drift without parsing stdout.
    assert runner.main(["--dry-run", "--correlation-id", "cid-run"]) == runner.EXIT_DRIFT_FOUND
    out = capsys.readouterr().out
    assert "PAYMENT_STORE_DRIFT" in out
    assert "cid-run" in out


def test_runner_dry_run_clean_estate_exits_zero(monkeypatch, capsys):
    from korenet_infrastructure.reconciliation import run_payments_convergence as runner

    u = "BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB2222"
    report = reconcile(FakeReader({s: [_rec(u, s, "4.00")] for s in Store}))
    monkeypatch.setattr(runner, "_collect", lambda cid: (report, []))
    monkeypatch.setattr(runner.asyncio, "run", lambda coro: coro)

    assert runner.main(["--dry-run"]) == runner.EXIT_OK
    assert "PAYMENT_STORE_CONVERGENCE" in capsys.readouterr().out
