"""KoreReg domain aggregates — event-sourced tests (no stubs)."""

from __future__ import annotations

from datetime import date

import pytest

from domain import (
    ObligationState,
    RegError,
    ReportingObligation,
    ReportState,
    SarState,
    SuspiciousActivityReport,
    TransactionReport,
)
from money import Money

CID = "test-corr-id"
LEI_A = "7LTWFZYICNSX8D621K86"
LEI_B = "549300ABCDEFGH123439"
LEI_C = "529900T8BM49AURSDO55"


# --------------------------------------------------------------- TransactionReport


def _draft(**over):
    kw = dict(
        reporting_entity_lei=LEI_A,
        buyer_lei=LEI_B,
        seller_lei=LEI_C,
        instrument_id="US0378331005",
        quantity="1000",
        price=Money.of("187.50", "USD"),
        trade_datetime="2026-07-15T09:30:00Z",
        correlation_id=CID,
    )
    kw.update(over)
    return TransactionReport.draft(**kw)


def test_draft_validates_leis():
    rep, evt = _draft()
    assert rep.state == ReportState.DRAFT
    assert rep.buyer_lei == LEI_B
    assert evt.event_type == "korenet.reg.report_drafted.v1"


def test_draft_rejects_bad_lei():
    with pytest.raises(RegError):
        _draft(buyer_lei="7LTWFZYICNSX8D621K87")  # bad check digits


def test_draft_rejects_nonpositive_quantity():
    with pytest.raises(RegError):
        _draft(quantity="0")


def test_report_lifecycle_to_acknowledged():
    rep, e0 = _draft()
    e1 = rep.validate(correlation_id=CID)
    e2 = rep.propose_submission(runbook_id="RB-REG-SUBMIT-001", correlation_id=CID)
    assert rep.state == ReportState.SUBMISSION_PROPOSED
    e3 = rep.acknowledge(regulator_reference="FCA-REF-1", correlation_id=CID)
    assert rep.state == ReportState.ACKNOWLEDGED
    rebuilt = TransactionReport.rehydrate(rep.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == rep.snapshot()


def test_submission_only_from_validated():
    rep, _ = _draft()
    with pytest.raises(RegError):
        rep.propose_submission(runbook_id="RB", correlation_id=CID)


def test_report_reject_from_draft():
    rep, _ = _draft()
    rep.reject(reason="bad data", correlation_id=CID)
    assert rep.state == ReportState.REJECTED


# --------------------------------------------------------------- SAR


def _open_sar(**over):
    kw = dict(
        subject="Acme Ltd",
        activity_type="structuring",
        amount=Money.of("250000.00", "USD"),
        correlation_id=CID,
    )
    kw.update(over)
    return SuspiciousActivityReport.open(**kw)


def test_sar_lifecycle_to_filing_proposed():
    sar, e0 = _open_sar()
    e1 = sar.review(correlation_id=CID)
    e2 = sar.propose_filing(
        runbook_id="RB-REG-SAR-FILE-001", fiu="FinCEN", correlation_id=CID
    )
    assert sar.state == SarState.FILING_PROPOSED
    e3 = sar.close(reason="filed", correlation_id=CID)
    assert sar.state == SarState.CLOSED
    rebuilt = SuspiciousActivityReport.rehydrate(sar.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == sar.snapshot()


def test_sar_requires_positive_amount():
    with pytest.raises(RegError):
        _open_sar(amount=Money.zero("USD"))


def test_sar_filing_only_under_review():
    sar, _ = _open_sar()
    with pytest.raises(RegError):
        sar.propose_filing(runbook_id="RB", correlation_id=CID)


def test_sar_dismiss_then_close():
    sar, _ = _open_sar()
    sar.review(correlation_id=CID)
    sar.dismiss(reason="false positive", correlation_id=CID)
    assert sar.state == SarState.DISMISSED
    sar.close(reason="closed", correlation_id=CID)
    assert sar.state == SarState.CLOSED


# --------------------------------------------------------------- ReportingObligation


def test_obligation_register_and_period_end():
    ob, e0 = ReportingObligation.register(
        name="EMIR Trade Reporting",
        frequency="daily",
        jurisdiction="EU",
        lag_business_days=1,
        correlation_id=CID,
    )
    assert ob.state == ObligationState.ACTIVE
    e1 = ob.record_period_end(period_end=date(2026, 7, 15), correlation_id=CID)
    # Wed 2026-07-15 + 1 business day = Thu 2026-07-16
    assert ob.last_due_date == date(2026, 7, 16)
    rebuilt = ReportingObligation.rehydrate(ob.aggregate_id, [e0, e1])
    assert rebuilt.snapshot() == ob.snapshot()


def test_obligation_bad_frequency():
    with pytest.raises(RegError):
        ReportingObligation.register(
            name="X",
            frequency="hourly",
            jurisdiction="US",
            lag_business_days=0,
            correlation_id=CID,
        )


def test_obligation_suspend_blocks_period_end():
    ob, _ = ReportingObligation.register(
        name="X",
        frequency="monthly",
        jurisdiction="UK",
        lag_business_days=10,
        correlation_id=CID,
    )
    ob.suspend(reason="paused", correlation_id=CID)
    assert ob.state == ObligationState.SUSPENDED
    with pytest.raises(RegError):
        ob.record_period_end(period_end=date(2026, 7, 15), correlation_id=CID)
    ob.reactivate(correlation_id=CID)
    assert ob.state == ObligationState.ACTIVE


def test_envelope_shape():
    _, evt = _draft()
    env = evt.envelope()
    assert env["eventType"] == "korenet.reg.report_drafted.v1"
    assert env["source"] == "korereg"
    assert env["payload"]["buyer_lei"] == LEI_B
