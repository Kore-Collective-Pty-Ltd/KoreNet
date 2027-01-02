"""Shadow-mode CRM payment projection tests (offline; no DB, no broker).

These lock the non-negotiable constraint of G-P2-010: settlement state is projected
into ``crm_payments_shadow`` and compared against live ``crm_payments``, but live CRM
is never written. Enabling write-back is an owner decision, not a code path.
"""

import importlib.util
import sys
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from korenet_infrastructure.reconciliation.payments_convergence import (
    CRM_AMOUNT_MISMATCH,
    CRM_CONFLICTING_UETR,
    CRM_CURRENCY_MISMATCH,
    CRM_DRIFT_EVENT,
    CRM_MISSING,
    CRM_ORPHAN,
    CRM_PAYMENTS_READ_SQL,
    CRM_PROJECTION_EVENT,
    CRM_STATUS_MISMATCH,
    ERROR_TOPIC,
    LIVE_CRM_TABLE,
    SHADOW_CRM_TABLE,
    CrmPaymentRecord,
    DriftPublishError,
    LiveCrmWriteBlocked,
    PaymentRecord,
    Store,
    assert_read_only_sql,
    assert_shadow_target,
    build_shadow_projection,
    classify_status,
    project_crm_shadow,
    publish_shadow_projection,
    render_shadow_upsert,
)

CRM_ROOT = Path(__file__).parents[1] / "services" / "crm-portal"
_SPEC = importlib.util.spec_from_file_location(
    "crm_shadow_payment_projection", CRM_ROOT / "shadow_payment_projection.py"
)
assert _SPEC and _SPEC.loader
shadow_portal = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = shadow_portal
_SPEC.loader.exec_module(shadow_portal)


UETR_A = "11111111111111111111111111111111AAAA"
UETR_B = "22222222222222222222222222222222BBBB"
UETR_C = "33333333333333333333333333333333CCCC"


class FakeSettlementReader:
    def __init__(self, records):
        self._records = list(records)

    def records(self, store: Store):
        return [r for r in self._records if r.store == store]


class FakeCrmReader:
    """Read-only CRM reader. Deliberately has no write method at all."""

    def __init__(self, records):
        self._records = list(records)

    def records(self):
        return list(self._records)


def _settlement(uetr, amount="100.00", currency="USD", status="SETTLED"):
    return PaymentRecord(
        uetr=uetr,
        store=Store.CORE,
        status=status,
        amount=Decimal(amount),
        currency=currency,
    )


def _crm(uetr, amount="100.00", currency="USD", status="SETTLED", ref=None):
    return CrmPaymentRecord(
        uetr=uetr,
        status=status,
        amount=Decimal(amount),
        currency=currency,
        payment_ref=ref,
    )


# --------------------------------------------------------------------------- #
#  Shadow-only: the projection cannot write to live CRM.                       #
# --------------------------------------------------------------------------- #


def test_render_shadow_upsert_targets_only_the_shadow_table():
    rows = project_crm_shadow(FakeSettlementReader([_settlement(UETR_A)]))
    statements = render_shadow_upsert(rows, correlation_id="cid-1")

    assert len(statements) == 1
    sql, params = statements[0]
    assert f"INSERT INTO {SHADOW_CRM_TABLE}" in sql
    # The live CRM table must not appear anywhere in a rendered write.
    assert LIVE_CRM_TABLE not in sql.replace(SHADOW_CRM_TABLE, "")
    assert params[0] == UETR_A
    assert params[5] == "cid-1"


@pytest.mark.parametrize(
    "target",
    [LIVE_CRM_TABLE, "public.crm_payments", "crm_payments_shadow_backup", ""],
)
def test_render_shadow_upsert_refuses_any_non_shadow_target(target):
    rows = project_crm_shadow(FakeSettlementReader([_settlement(UETR_A)]))
    with pytest.raises(LiveCrmWriteBlocked):
        render_shadow_upsert(rows, target_table=target)


def test_assert_shadow_target_accepts_only_the_shadow_table():
    assert assert_shadow_target(SHADOW_CRM_TABLE) == SHADOW_CRM_TABLE
    with pytest.raises(LiveCrmWriteBlocked):
        assert_shadow_target(LIVE_CRM_TABLE)


def test_crm_read_sql_is_read_only():
    assert assert_read_only_sql(CRM_PAYMENTS_READ_SQL) == CRM_PAYMENTS_READ_SQL


@pytest.mark.parametrize(
    "sql",
    [
        f"UPDATE {LIVE_CRM_TABLE} SET status='SETTLED'",
        f"INSERT INTO {LIVE_CRM_TABLE} (uetr) VALUES ($1)",
        f"DELETE FROM {LIVE_CRM_TABLE}",
        f"SELECT 1; UPDATE {LIVE_CRM_TABLE} SET status='SETTLED'",
        f"WITH x AS (SELECT 1) UPDATE {LIVE_CRM_TABLE} SET status='X'",
    ],
)
def test_assert_read_only_sql_refuses_mutations(sql):
    with pytest.raises(LiveCrmWriteBlocked):
        assert_read_only_sql(sql)


def test_projection_reports_that_live_crm_was_not_written():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A)]),
        FakeCrmReader([_crm(UETR_A)]),
        correlation_id="cid-2",
    )
    assert projection.live_crm_written is False
    assert projection.target_table == SHADOW_CRM_TABLE
    summary = projection.summary_event("cid-2")
    assert summary["liveCrmWritten"] is False
    assert summary["shadowMode"] is True
    assert summary["targetTable"] == SHADOW_CRM_TABLE


def test_observed_crm_records_are_immutable():
    record = _crm(UETR_A, status="PENDING")
    with pytest.raises(Exception):
        record.status = "SETTLED"  # frozen: the projection cannot rewrite CRM state


def test_portal_module_declares_write_back_disabled():
    assert shadow_portal.SHADOW_MODE is True
    assert shadow_portal.LIVE_WRITE_BACK_ENABLED is False
    status = shadow_portal.projection_status()
    assert status["liveWriteBackEnabled"] is False
    assert status["liveCrmWritten"] is False
    assert status["targetTable"] == SHADOW_CRM_TABLE
    assert status["keyedBy"] == "uetr"
    assert status["writeBackAuthority"] == "owner-decision"


def test_portal_shadow_plan_refuses_live_crm_target():
    rows = project_crm_shadow(FakeSettlementReader([_settlement(UETR_A)]))
    with pytest.raises(LiveCrmWriteBlocked):
        shadow_portal.shadow_upsert_plan(rows, target_table=LIVE_CRM_TABLE)


def test_portal_module_contains_no_live_crm_write_statement():
    lowered = (
        (CRM_ROOT / "shadow_payment_projection.py").read_text(encoding="utf-8").lower()
    )
    for verb in ("insert into ", "update ", "delete from "):
        assert f"{verb}{LIVE_CRM_TABLE}" not in lowered
    # No execution surface at all: it renders statements, it never runs them.
    for token in ("conn.execute", "conn.fetch", "await ", "executemany"):
        assert token not in lowered


# --------------------------------------------------------------------------- #
#  Keyed by UETR.                                                              #
# --------------------------------------------------------------------------- #


def test_projection_is_keyed_by_uetr_not_payment_ref():
    settlement = FakeSettlementReader([_settlement(UETR_A)])
    # Same payment, same UETR, but a CRM-local payment_ref that shares nothing.
    crm = FakeCrmReader([_crm(UETR_A, ref="CRM-LOCAL-REF-9999")])

    projection = build_shadow_projection(settlement, crm)

    assert [row.uetr for row in projection.rows] == [UETR_A]
    assert projection.matched == 1
    assert projection.drift == []


def test_crm_rows_without_uetr_cannot_join_and_are_counted():
    settlement = FakeSettlementReader([_settlement(UETR_A)])
    crm = FakeCrmReader(
        [
            _crm(UETR_A),
            CrmPaymentRecord(uetr="", status="SETTLED", amount=Decimal("5.00")),
            CrmPaymentRecord(uetr="   ", status="SETTLED", amount=Decimal("6.00")),
        ]
    )

    projection = build_shadow_projection(settlement, crm)

    assert projection.crm_rows_observed == 3
    assert projection.crm_rows_without_uetr == 2
    # An unkeyable CRM row is not silently matched to anything.
    assert projection.matched == 1


def test_duplicate_uetrs_collapse_to_one_shadow_row():
    settlement = FakeSettlementReader(
        [_settlement(UETR_A, amount="1.00"), _settlement(UETR_A, amount="2.00")]
    )
    rows = project_crm_shadow(settlement)
    assert len(rows) == 1
    assert rows[0].uetr == UETR_A


@pytest.mark.parametrize(
    "difference",
    [
        {"status": "PENDING"},
        {"amount": Decimal("100.01")},
        {"currency": "ZAR"},
        {"payment_ref": "OTHER-PAYMENT"},
    ],
    ids=["status", "amount", "currency", "payment-ref"],
)
def test_conflicting_crm_uetr_never_matches_regardless_of_order(difference):
    matching = _crm(UETR_A, ref="CRM-PAYMENT")
    conflicting = replace(matching, **difference)
    original = [conflicting, matching, matching]
    projections = []
    for records in (original, list(reversed(original))):
        crm = FakeCrmReader([*records, _crm(UETR_B)])
        before = crm.records()
        projection = build_shadow_projection(
            FakeSettlementReader([_settlement(UETR_A), _settlement(UETR_B)]),
            crm,
            correlation_id="cid-conflict",
        )
        assert projection.crm_rows_observed == 4
        assert projection.matched == 1
        assert projection.match_rate == Decimal("0.5000")
        assert projection.matches_live_crm is False
        assert [(item.uetr, item.kind) for item in projection.drift] == [
            (UETR_A, CRM_CONFLICTING_UETR)
        ]
        event = projection.to_events("cid-conflict")[0]
        assert event["topic"] == ERROR_TOPIC
        assert event["correlationId"] == "cid-conflict"
        assert event["severity"] == "HIGH"
        assert event["liveCrmWritten"] is False
        assert crm.records() == before
        projections.append(projection)
    assert projections[0] == projections[1]


def test_identical_crm_replays_match_once():
    record = _crm(UETR_A, ref="CRM-PAYMENT")
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A)]),
        FakeCrmReader([record, replace(record), record]),
    )
    assert projection.crm_rows_observed == 3
    assert projection.matched == 1
    assert projection.matches_live_crm is True
    assert projection.drift == []


def test_portal_reports_crm_conflict_without_changing_canonical_plan():
    report = shadow_portal.build_shadow_report(
        FakeSettlementReader([_settlement(UETR_A)]),
        FakeCrmReader([_crm(UETR_A, status="PENDING"), _crm(UETR_A)]),
        correlation_id="cid-conflict-report",
    )
    assert report["matchesLiveCrm"] is False
    assert report["matchRate"] == "0.0000"
    assert report["driftCount"] == 1
    assert report["driftEvents"][0]["kind"] == CRM_CONFLICTING_UETR
    assert report["summaryEvent"]["severity"] == "HIGH"
    assert report["summaryEvent"]["matched"] == 0
    assert report["plannedShadowUpserts"] == 1
    assert report["status"]["liveCrmWritten"] is False


# --------------------------------------------------------------------------- #
#  Drift detection and reporting.                                              #
# --------------------------------------------------------------------------- #


def test_converged_projection_matches_live_crm():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A), _settlement(UETR_B, amount="7.50")]),
        FakeCrmReader([_crm(UETR_A), _crm(UETR_B, amount="7.50")]),
    )
    assert projection.matches_live_crm is True
    assert projection.drift == []
    assert projection.matched == 2
    assert projection.match_rate == Decimal("1.0000")


def test_status_divergence_is_detected():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, status="SETTLED")]),
        FakeCrmReader([_crm(UETR_A, status="PENDING")]),
    )
    kinds = {d.kind for d in projection.drift}
    assert kinds == {CRM_STATUS_MISMATCH}
    assert projection.matches_live_crm is False
    assert projection.matched == 0


def test_equivalent_status_vocabularies_are_not_reported_as_drift():
    # CRM says COMPLETED, settlement says SETTLED — the same state, different word.
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, status="SETTLED")]),
        FakeCrmReader([_crm(UETR_A, status="COMPLETED")]),
    )
    assert projection.drift == []
    assert classify_status("COMPLETED") == classify_status("SETTLED") == "SETTLED"


def test_unmapped_status_vocabulary_surfaces_as_drift_not_silence():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, status="SETTLED")]),
        FakeCrmReader([_crm(UETR_A, status="AWAITING_BRANCH_SIGNOFF")]),
    )
    assert [d.kind for d in projection.drift] == [CRM_STATUS_MISMATCH]
    assert "AWAITING_BRANCH_SIGNOFF" in projection.drift[0].detail


def test_amount_divergence_is_detected_exactly():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, amount="100.00")]),
        FakeCrmReader([_crm(UETR_A, amount="100.01")]),
    )
    assert [d.kind for d in projection.drift] == [CRM_AMOUNT_MISMATCH]
    assert "100.01" in projection.drift[0].detail


def test_scale_difference_alone_is_not_drift():
    # Canonical stores scale 4, CRM stores scale 2. Same value, different scale.
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, amount="100.0000")]),
        FakeCrmReader([_crm(UETR_A, amount="100.00")]),
    )
    assert projection.drift == []


def test_currency_divergence_is_detected():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, currency="USD")]),
        FakeCrmReader([_crm(UETR_A, currency="ZAR")]),
    )
    assert [d.kind for d in projection.drift] == [CRM_CURRENCY_MISMATCH]


def test_payment_missing_from_crm_is_detected():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A)]),
        FakeCrmReader([]),
    )
    assert [d.kind for d in projection.drift] == [CRM_MISSING]
    assert projection.drift[0].uetr == UETR_A


def test_crm_orphan_not_in_settlement_is_detected():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A)]),
        FakeCrmReader([_crm(UETR_A), _crm(UETR_C)]),
    )
    orphans = [d for d in projection.drift if d.kind == CRM_ORPHAN]
    assert [d.uetr for d in orphans] == [UETR_C]


def test_drift_is_reported_not_corrected():
    settlement_records = [_settlement(UETR_A, status="SETTLED")]
    crm_records = [_crm(UETR_A, status="PENDING")]
    crm = FakeCrmReader(crm_records)

    projection = build_shadow_projection(FakeSettlementReader(settlement_records), crm)

    assert projection.drift
    # The CRM island is untouched: same rows, same values, after reporting.
    after = crm.records()
    assert [r.uetr for r in after] == [UETR_A]
    assert [r.status for r in after] == ["PENDING"]


# --------------------------------------------------------------------------- #
#  Event construction (constructed, not published to a live bus).              #
# --------------------------------------------------------------------------- #


class RecordingPublisher:
    def __init__(self, fail_on: int | None = None):
        self.sent: list[tuple[str, dict]] = []
        self._fail_on = fail_on

    def __call__(self, topic_name: str, payload: dict):
        if self._fail_on is not None and len(self.sent) == self._fail_on:
            raise RuntimeError("broker unavailable")
        self.sent.append((topic_name, payload))
        return {"ok": True}


def test_drift_events_route_to_settlement_errors_with_correlation_id():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, status="SETTLED")]),
        FakeCrmReader([_crm(UETR_A, status="PENDING")]),
        correlation_id="cid-drift",
    )
    events = projection.to_events("cid-drift", causation_id="cause-1")

    assert events
    for event in events:
        assert event["topic"] == ERROR_TOPIC == "korenet-settlement-errors"
        assert event["correlationId"] == "cid-drift"
        assert event["causationId"] == "cause-1"
        assert event["eventType"] == CRM_DRIFT_EVENT
        assert event["timestampUtc"]
        assert event["liveCrmWritten"] is False


def test_summary_event_emitted_even_when_converged():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A)]),
        FakeCrmReader([_crm(UETR_A)]),
    )
    publisher = RecordingPublisher()
    events = publish_shadow_projection(projection, publisher, correlation_id="cid-ok")

    assert len(events) == 1
    topic, payload = publisher.sent[0]
    assert topic == ERROR_TOPIC
    assert payload["eventType"] == CRM_PROJECTION_EVENT
    assert payload["correlationId"] == "cid-ok"
    assert payload["matchesLiveCrm"] is True
    assert payload["severity"] == "LOW"


def test_publish_failure_is_raised_not_swallowed():
    projection = build_shadow_projection(
        FakeSettlementReader([_settlement(UETR_A, status="SETTLED")]),
        FakeCrmReader([_crm(UETR_A, status="PENDING")]),
    )
    publisher = RecordingPublisher(fail_on=1)
    with pytest.raises(DriftPublishError) as excinfo:
        publish_shadow_projection(projection, publisher)
    assert excinfo.value.published == 1


def test_portal_report_returns_events_without_publishing():
    report = shadow_portal.build_shadow_report(
        FakeSettlementReader([_settlement(UETR_A, status="SETTLED")]),
        FakeCrmReader([_crm(UETR_A, status="PENDING")]),
        correlation_id="cid-report",
    )

    assert report["correlationId"] == "cid-report"
    assert report["matchesLiveCrm"] is False
    assert report["driftCount"] == 1
    assert report["summaryEvent"]["topic"] == ERROR_TOPIC
    assert report["driftEvents"][0]["correlationId"] == "cid-report"
    assert report["plannedShadowUpserts"] == 1
    assert report["status"]["liveWriteBackEnabled"] is False


# --------------------------------------------------------------------------- #
#  Read-only CRM adapter.                                                      #
# --------------------------------------------------------------------------- #


def test_asyncpg_crm_reader_issues_only_the_read_only_select():
    import asyncio

    issued: list[str] = []

    class CrmConnection:
        async def fetch(self, sql):
            issued.append(sql)
            return [
                {
                    "uetr": UETR_A,
                    "status": "PENDING",
                    "amount": "100.00",
                    "currency": "ZAR",
                    "payment_ref": "PAY-1",
                }
            ]

    reader = shadow_portal.AsyncSqlCrmPaymentReader(CrmConnection())
    asyncio.run(reader.load(correlation_id="cid-read"))

    assert issued == [CRM_PAYMENTS_READ_SQL]
    assert all(sql.lower().lstrip().startswith("select ") for sql in issued)
    records = reader.records()
    assert [r.uetr for r in records] == [UETR_A]
    assert records[0].amount == Decimal("100.00")


def test_asyncpg_crm_reader_quarantines_inexact_amount():
    import asyncio

    class CrmConnection:
        async def fetch(self, _sql):
            return [
                {
                    "uetr": UETR_A,
                    "status": "PENDING",
                    "amount": "1.00001",
                    "currency": "ZAR",
                    "payment_ref": None,
                }
            ]

    reader = shadow_portal.AsyncSqlCrmPaymentReader(CrmConnection())
    asyncio.run(reader.load(correlation_id="cid-q", causation_id="cause-q"))

    assert reader.records() == []
    assert len(reader.quarantined) == 1
    event = reader.quarantined[0].to_event()
    assert event["topic"] == ERROR_TOPIC
    assert event["correlationId"] == "cid-q"
    assert event["causationId"] == "cause-q"
