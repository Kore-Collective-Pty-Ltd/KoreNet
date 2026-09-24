"""Tests for Settlement Finality Tracker."""

from decimal import Decimal

from services.settlement_tracker import SettlementFinalityTracker, FinalityState


def test_settlement_lifecycle():
    tracker = SettlementFinalityTracker()
    record = tracker.create(
        "TXN-001", Decimal("1_000_000"), chain="ethereum", required_confirmations=12
    )

    assert record.state == FinalityState.PENDING

    tracker.add_confirmation(record.settlement_id, 6)
    assert record.state == FinalityState.CONFIRMING
    assert record.confirmation_pct == 50

    tracker.add_confirmation(record.settlement_id, 6)
    assert record.state == FinalityState.ANCHORED

    tracker.finalize(
        record.settlement_id, lick_signature="LICK-ABC", anchor_hash="0xDEAD"
    )
    assert record.is_final
    assert record.lick_signature == "LICK-ABC"


def test_settlement_failure():
    tracker = SettlementFinalityTracker()
    record = tracker.create("TXN-002", Decimal("500_000"), exchange="binance")
    tracker.fail(record.settlement_id, "exchange timeout")

    assert record.state == FinalityState.FAILED
    assert record.error == "exchange timeout"
    assert tracker._failed_count == 1


def test_timeout_detection():
    tracker = SettlementFinalityTracker(max_settlement_time_s=0)  # instant timeout
    record = tracker.create("TXN-003", Decimal("100"))

    timed_out = tracker.check_timeouts()
    assert record.settlement_id in timed_out
    assert record.state == FinalityState.FAILED


def test_stats():
    tracker = SettlementFinalityTracker()
    r1 = tracker.create(
        "T1", Decimal("1_000_000"), chain="eth", required_confirmations=1
    )
    r2 = tracker.create(
        "T2", Decimal("2_000_000"), chain="poly", required_confirmations=1
    )

    tracker.add_confirmation(r1.settlement_id, 1)
    tracker.finalize(r1.settlement_id, lick_signature="LICK-1", anchor_hash="0xBEEF")
    tracker.fail(r2.settlement_id, "error")

    stats = tracker.get_stats()
    assert stats["finalized"] == 1
    assert stats["failed"] == 1
    assert stats["pending"] == 0
