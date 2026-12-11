"""Tests for the transaction flight recorder + settlement-recovery read model."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from transaction_flight_recorder import (  # noqa: E402
    FlightRecorderError,
    TransactionFlightRecorder,
)

_ACK_EVIDENCE = [
    {
        "kind": "bank_ack",
        "reference": "SBSA-ACK-99213",
        "source": "Standard Bank of South Africa",
        "channel": "MT103_ACK",
        "receivedAtUtc": "2026-08-04T09:00:00Z",
    }
]

_SETTLE_EVIDENCE = [
    {
        "kind": "settlement_confirmation",
        "reference": "SAMOS-SETTLE-7741",
        "source": "SAMOS RTGS",
        "channel": "RTGS_CONFIRM",
    }
]


@pytest.fixture
def clock():
    base = datetime(2026, 8, 4, 9, 0, 0, tzinfo=timezone.utc)
    state = {"t": base}

    def _now():
        state["t"] += timedelta(seconds=1)
        return state["t"]

    return _now


@pytest.fixture
def recorder(clock):
    return TransactionFlightRecorder(clock=clock)


def _initiate(rec, tx="TXN-1", corr="CORR-1", rail="RTGS"):
    return rec.record(tx, corr, rail, "INITIATED", actor="ops", note="created")


def _settle_path(rec, tx="TXN-1", corr="CORR-1"):
    _initiate(rec, tx, corr)
    rec.record(tx, corr, "RTGS", "SUBMITTED", actor="rail", note="sent")
    rec.record(
        tx, corr, "RTGS", "BANK_ACKNOWLEDGED",
        evidence=_ACK_EVIDENCE, actor="bank-ingest", note="ack captured",
    )
    return rec.record(
        tx, corr, "RTGS", "SETTLED",
        evidence=_SETTLE_EVIDENCE, actor="rail", note="settled",
    )


# --------------------------------------------------------------- record rules
def test_first_event_must_be_initiated(recorder):
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "SETTLED")


def test_unknown_state_rejected(recorder):
    _initiate(recorder)
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "MAGIC_DONE")


def test_illegal_transition_rejected(recorder):
    _initiate(recorder)
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "SETTLED",
                        evidence=_SETTLE_EVIDENCE)


def test_correlation_id_is_immutable_per_transaction(recorder):
    _initiate(recorder)
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-OTHER", "RTGS", "SUBMITTED")


@pytest.mark.parametrize("missing", ["transaction_id", "correlation_id", "rail"])
def test_required_fields_fail_closed(recorder, missing):
    kwargs = {
        "transaction_id": "TXN-1",
        "correlation_id": "CORR-1",
        "rail": "RTGS",
        "state": "INITIATED",
    }
    kwargs[missing] = ""
    with pytest.raises(FlightRecorderError):
        recorder.record(**kwargs)


# ------------------------------------------------------------- evidence gate
def test_settled_requires_evidence(recorder):
    _initiate(recorder)
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED")
    recorder.record("TXN-1", "CORR-1", "RTGS", "BANK_ACKNOWLEDGED",
                    evidence=_ACK_EVIDENCE)
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "SETTLED")


def test_bank_ack_requires_evidence(recorder):
    _initiate(recorder)
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED")
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "BANK_ACKNOWLEDGED")


@pytest.mark.parametrize("missing", ["reference", "source", "channel"])
def test_evidence_entry_missing_field_rejected(recorder, missing):
    _initiate(recorder)
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED")
    bad = [dict(_ACK_EVIDENCE[0])]
    del bad[0][missing]
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "BANK_ACKNOWLEDGED",
                        evidence=bad)


@pytest.mark.parametrize("channel", ["KORENET", "korenet-sentinel", "SIMULATED", "FORCED"])
def test_internal_channel_cannot_author_bank_evidence(recorder, channel):
    _initiate(recorder)
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED")
    bad = [dict(_ACK_EVIDENCE[0], channel=channel)]
    with pytest.raises(FlightRecorderError):
        recorder.record("TXN-1", "CORR-1", "RTGS", "BANK_ACKNOWLEDGED",
                        evidence=bad)


def test_optional_evidence_still_validated(recorder):
    _initiate(recorder)
    with pytest.raises(FlightRecorderError):
        recorder.record(
            "TXN-1", "CORR-1", "RTGS", "FAILED",
            evidence=[{"reference": "x"}],  # missing source+channel
        )


# ------------------------------------------------------------ replay / chain
def test_replay_returns_ordered_history(recorder):
    _settle_path(recorder)
    history = recorder.replay("TXN-1")
    assert [h["state"] for h in history] == [
        "INITIATED", "SUBMITTED", "BANK_ACKNOWLEDGED", "SETTLED"
    ]
    assert history[1]["from_state"] == "INITIATED"
    assert history[-1]["evidence"][0]["reference"] == "SAMOS-SETTLE-7741"
    # chain links: each event id is unique and committed
    assert len({h["id"] for h in history}) == 4
    assert all(h["id"].startswith("KID-") for h in history)


def test_chain_verifies(recorder):
    _settle_path(recorder)
    assert recorder.verify_chain("TXN-1") is True


def test_chain_break_detected(recorder):
    _settle_path(recorder)
    # Tamper with a recorded event's payload in place.
    recorder._events[1] = recorder._events[1].__class__(
        **{**recorder._events[1].__dict__, "note": "tampered"}
    )
    assert recorder.verify_chain("TXN-1") is False


def test_timeline_groups_by_correlation(recorder):
    _settle_path(recorder, tx="TXN-1", corr="CORR-A")
    _initiate(recorder, tx="TXN-2", corr="CORR-B")
    tl = recorder.timeline("CORR-A")
    assert {e["transaction_id"] for e in tl} == {"TXN-1"}
    assert len(tl) == 4


def test_event_sink_receives_events():
    seen = []
    rec = TransactionFlightRecorder(
        clock=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc),
        event_sink=lambda s, b: seen.append((s, b)),
    )
    _initiate(rec)
    assert seen and seen[0][0] == "flight.event.recorded"
    assert seen[0][1]["transaction_id"] == "TXN-1"


# --------------------------------------------------------- recovery read model
def test_settled_status_is_clean(recorder):
    _settle_path(recorder)
    status = recorder.recovery_status("TXN-1")
    assert status.current_state == "SETTLED"
    assert status.chain_verified is True
    assert status.gaps == ()
    assert status.proposed_actions[0]["action"] == "none"
    assert len(status.evidence_refs) == 2


def test_failed_transaction_proposes_recovery(recorder):
    _initiate(recorder)
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED")
    recorder.record("TXN-1", "CORR-1", "RTGS", "FAILED", note="rail timeout")
    status = recorder.recovery_status("TXN-1")
    actions = {a["action"] for a in status.proposed_actions}
    assert "open_recovery_case" in actions
    assert "request_bank_statement_evidence" in actions
    assert "manual_review" in actions  # failure without RECOVERY_REQUESTED


def test_recovery_requested_then_resubmitted(recorder):
    _initiate(recorder)
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED")
    recorder.record("TXN-1", "CORR-1", "RTGS", "FAILED")
    recorder.record("TXN-1", "CORR-1", "RTGS", "RECOVERY_REQUESTED",
                    note="ops approved retry prep")
    recorder.record("TXN-1", "CORR-1", "RTGS", "SUBMITTED", note="resubmit")
    status = recorder.recovery_status("TXN-1")
    assert status.current_state == "SUBMITTED"
    assert "failure/return recorded with no RECOVERY_REQUESTED event" not in status.gaps


def test_unknown_transaction_status_fails_closed(recorder):
    with pytest.raises(FlightRecorderError):
        recorder.recovery_status("NOPE")


def test_status_is_read_only(recorder):
    _settle_path(recorder)
    before = recorder.replay("TXN-1")
    recorder.recovery_status("TXN-1")
    assert recorder.replay("TXN-1") == before
