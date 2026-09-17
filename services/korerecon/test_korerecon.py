"""Tests for the KoreRecon domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    Break,
    MatchProfile,
    Reconciliation,
    ReconDomainError,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- MatchProfile


def test_profile_create_and_retire():
    p, _ = MatchProfile.create(
        name="daily-bank", currency="USD", tolerance=usd("0.05"), correlation_id=CID
    )
    assert p.state.value == "active"
    assert p.tolerance == usd("0.05")
    p.retire(reason="superseded", correlation_id=CID)
    assert p.state.value == "retired"


def test_profile_tolerance_currency_mismatch_raises():
    with pytest.raises(ReconDomainError):
        MatchProfile.create(
            name="x",
            currency="USD",
            tolerance=Money.of("0.05", "EUR"),
            correlation_id=CID,
        )


def test_profile_negative_tolerance_raises():
    with pytest.raises(ReconDomainError):
        MatchProfile.create(
            name="x", currency="USD", tolerance=usd("-0.01"), correlation_id=CID
        )


# --------------------------------------------------------------------- Reconciliation


def test_reconciliation_run_all_matched():
    r, _ = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    r.add_internal(record_id="i1", key="T1", amount=usd("100.00"), correlation_id=CID)
    r.add_external(record_id="e1", key="T1", amount=usd("100.00"), correlation_id=CID)
    r.run(correlation_id=CID)
    assert r.state.value == "completed"
    assert r.summary["matchedCount"] == 1
    assert r.summary["reconciled"] is True


def test_reconciliation_run_with_breaks():
    r, _ = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    r.add_internal(record_id="i1", key="T1", amount=usd("100.00"), correlation_id=CID)
    r.add_external(record_id="e2", key="T2", amount=usd("50.00"), correlation_id=CID)
    r.run(correlation_id=CID)
    assert r.summary["breakCount"] == 2
    assert r.summary["reconciled"] is False


def test_reconciliation_no_add_after_run():
    r, _ = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    r.add_internal(record_id="i1", key="T1", amount=usd("100.00"), correlation_id=CID)
    r.run(correlation_id=CID)
    with pytest.raises(ReconDomainError):
        r.add_internal(record_id="i2", key="T2", amount=usd("1.00"), correlation_id=CID)


def test_reconciliation_duplicate_record_raises():
    r, _ = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    r.add_internal(record_id="i1", key="T1", amount=usd("100.00"), correlation_id=CID)
    with pytest.raises(ReconDomainError):
        r.add_internal(
            record_id="i1", key="T1", amount=usd("100.00"), correlation_id=CID
        )


def test_reconciliation_empty_run_raises():
    r, _ = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    with pytest.raises(ReconDomainError):
        r.run(correlation_id=CID)


@pytest.mark.parametrize("side", ["add_internal", "add_external"])
@pytest.mark.parametrize("field,value", [("record_id", "  "), ("record_id", None), ("record_id", 123), ("key", ""), ("key", "\t"), ("key", None)])
def test_invalid_record_identity_is_rejected_before_state_changes(side, field, value):
    reconciliation, _ = Reconciliation.create(
        name="fixture", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    version = reconciliation.version
    arguments = {"record_id": "source-id", "key": "source-key", "amount": usd("1.00"), "correlation_id": CID}
    arguments[field] = value
    with pytest.raises(ReconDomainError):
        getattr(reconciliation, side)(**arguments)
    assert reconciliation.version == version
    assert reconciliation.internal == []
    assert reconciliation.external == []
    assert reconciliation.state.value == "draft"


def test_legacy_duplicate_records_do_not_complete_a_run():
    reconciliation, _ = Reconciliation.create(
        name="fixture", currency="USD", tolerance=usd("0.00"), correlation_id=CID
    )
    reconciliation.add_internal(record_id="i1", key="K", amount=usd("1.00"), correlation_id=CID)
    reconciliation.add_external(record_id="e1", key="K", amount=usd("1.00"), correlation_id=CID)
    reconciliation.external.append(dict(reconciliation.external[0]))
    version = reconciliation.version
    with pytest.raises(ReconDomainError, match="duplicate external"):
        reconciliation.run(correlation_id=CID)
    assert reconciliation.version == version
    assert reconciliation.state.value == "draft"
    assert reconciliation.summary == {}


def test_reconciliation_within_tolerance():
    r, _ = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.10"), correlation_id=CID
    )
    r.add_internal(record_id="i1", key="T1", amount=usd("100.00"), correlation_id=CID)
    r.add_external(record_id="e1", key="T1", amount=usd("100.05"), correlation_id=CID)
    r.run(correlation_id=CID)
    assert r.summary["matchedCount"] == 1
    assert r.matched[0]["status"] == "WITHIN_TOLERANCE"


# --------------------------------------------------------------------- Break


def test_break_lifecycle_gated():
    b, _ = Break.open(
        reconciliation_id="rec-1",
        reason="AMOUNT_MISMATCH",
        side="both",
        amount=usd("5.00"),
        correlation_id=CID,
    )
    assert b.state.value == "open"
    b.investigate(investigator="ops", correlation_id=CID)
    assert b.state.value == "investigating"
    evt = b.propose_adjustment(runbook_id="RB-RECON-ADJUST-001", correlation_id=CID)
    assert b.state.value == "adjustment_proposed"
    assert evt.amount == {"amount": "5.00", "currency": "USD"}
    b.resolve(resolution_reference="ADJ-1", correlation_id=CID)
    assert b.state.value == "resolved"


def test_break_adjustment_requires_investigation():
    b, _ = Break.open(
        reconciliation_id="rec-1",
        reason="X",
        side="both",
        amount=usd("5.00"),
        correlation_id=CID,
    )
    with pytest.raises(ReconDomainError):
        b.propose_adjustment(runbook_id="RB-RECON-ADJUST-001", correlation_id=CID)


def test_break_write_off():
    b, _ = Break.open(
        reconciliation_id="rec-1",
        reason="X",
        side="both",
        amount=usd("5.00"),
        correlation_id=CID,
    )
    b.write_off(reason="immaterial", correlation_id=CID)
    assert b.state.value == "written_off"


def test_break_requires_reason():
    with pytest.raises(ReconDomainError):
        Break.open(
            reconciliation_id="rec-1",
            reason="",
            side="both",
            amount=usd("5.00"),
            correlation_id=CID,
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    r, evt = Reconciliation.create(
        name="july", currency="USD", tolerance=usd("0.05"), correlation_id=CID
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.recon.reconciliation_created.v1"
    assert env["source"] == "korerecon"
    assert env["correlationId"] == CID
    assert env["payload"]["name"] == "july"
    assert env["payload"]["tolerance"] == {"amount": "0.05", "currency": "USD"}
