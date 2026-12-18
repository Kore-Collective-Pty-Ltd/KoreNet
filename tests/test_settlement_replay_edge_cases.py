"""Ten offline replay edge cases; no broker, database, or network clients."""

from __future__ import annotations

import hashlib
from copy import deepcopy
from dataclasses import replace

import pytest

from test_settlement_replay_harness import H, _event, _window_doc


def test_new_delivery_identity_preserves_original_idempotent_effect() -> None:
    projection = H.SettlementProjection()
    original = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, key="shared-key")
    redelivery = replace(
        original,
        event_id="evt-redelivery",
        correlation_id="corr-redelivery",
        causation_id=original.event_id,
        timestamp_utc="2026-01-02T00:00:00+00:00",
    )
    assert projection.apply(original).outcome is H.ApplyOutcome.APPLIED
    before = projection.fingerprint()

    result = projection.apply(redelivery)

    assert result.outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    assert result.reason_code == "ALREADY_APPLIED"
    assert result.event_id == redelivery.event_id
    assert result.correlation_id == redelivery.correlation_id
    assert not result.mutated
    assert not result.dead_letter
    assert projection.fingerprint() == before
    assert projection.effects[0]["eventId"] == original.event_id
    assert projection.effects[0]["correlationId"] == original.correlation_id
    assert len(projection.effects) == 1


def test_cross_settlement_key_conflict_remains_rejected_on_every_replay() -> None:
    original = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, key="shared-key")
    conflicting = replace(original, settlement_id="S2", event_id="evt-conflict")
    independent = replace(conflicting, idempotency_key="independent-key")
    window = replace(H.synthetic_window(), events=(original, conflicting, independent))

    result = H.replay_window(window)

    assert result.deterministic
    assert result.idempotent
    assert result.converges_under_duplication
    assert result.discipline_ok
    assert result.baseline_effect_count == 2
    assert result.redelivery_effect_count == 2
    assert result.duplicated_effect_count == 2
    assert result.baseline.dead_lettered == 1
    assert result.redelivery.dead_lettered == 1
    assert result.redelivery.suppressed == 2
    assert result.duplicated.dead_lettered == 2
    projection = H.SettlementProjection()
    assert projection.apply(original).outcome is H.ApplyOutcome.APPLIED
    before = projection.fingerprint()
    for delivery in (conflicting, conflicting):
        conflict = projection.apply(delivery)
        assert conflict.outcome is H.ApplyOutcome.CONFLICT_HASH_MISMATCH
        assert conflict.reason_code == "IDEMPOTENCY_HASH_MISMATCH"
        assert conflict.dead_letter
        assert not conflict.mutated
        assert projection.fingerprint() == before
    assert projection.apply(original).outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    assert projection.apply(independent).outcome is H.ApplyOutcome.APPLIED
    assert set(projection.terminal_state()["settlements"]) == {"S1", "S2"}


def test_rejected_transition_does_not_reserve_its_idempotency_key() -> None:
    projection = H.SettlementProjection()
    dispatched = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED)
    acknowledged = _event("S1", H.EVENT_SETTLEMENT_ACKNOWLEDGED)
    assert projection.apply(dispatched).outcome is H.ApplyOutcome.APPLIED
    assert projection.apply(acknowledged).outcome is H.ApplyOutcome.APPLIED
    before = projection.fingerprint()

    rejected = projection.apply(replace(dispatched, idempotency_key="retry-key"))

    assert rejected.outcome is H.ApplyOutcome.CONFLICT_ILLEGAL_TRANSITION
    assert rejected.reason_code == "ILLEGAL_TRANSITION"
    assert rejected.dead_letter
    assert not rejected.mutated
    assert projection.fingerprint() == before
    finality = _event("S1", H.EVENT_SETTLEMENT_FINALITY, key="retry-key")
    assert projection.apply(finality).outcome is H.ApplyOutcome.APPLIED
    after = projection.fingerprint()
    assert projection.apply(finality).outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    assert projection.fingerprint() == after
    assert projection.terminal_state()["settlements"]["S1"]["status"] == "FINALITY"
    assert len(projection.effects) == 3


def test_effects_accessor_does_not_expose_mutable_audit_records() -> None:
    projection = H.SettlementProjection()
    original = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED)
    assert projection.apply(original).outcome is H.ApplyOutcome.APPLIED
    before = projection.fingerprint()
    expected = deepcopy(projection.effects)

    exposed = projection.effects
    exposed[0]["requestHash"] = "tampered"
    exposed.clear()

    assert projection.effects == expected
    assert projection.fingerprint() == before
    assert projection.apply(original).outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    assert projection.fingerprint() == before


def test_terminal_state_snapshot_is_detached_from_future_effects() -> None:
    projection = H.SettlementProjection()
    assert projection.apply(
        _event("S1", H.EVENT_SETTLEMENT_DISPATCHED)
    ).outcome is H.ApplyOutcome.APPLIED
    snapshot = projection.terminal_state()
    expected = deepcopy(snapshot)

    assert projection.apply(
        _event("S1", H.EVENT_SETTLEMENT_ACKNOWLEDGED)
    ).outcome is H.ApplyOutcome.APPLIED

    assert snapshot == expected
    before = projection.fingerprint()
    snapshot["settlements"]["S1"]["amount"] = 999.0
    snapshot["effects"][0]["eventId"] = "tampered"
    snapshot["effects"].clear()
    assert projection.fingerprint() == before
    assert projection.terminal_state()["effectCount"] == 2


def test_dead_letter_accessor_does_not_expose_mutable_rejection_evidence() -> None:
    invalid = _event("S1", "SETTLEMENT_UNKNOWN")
    bus = H.PeekLockBus([invalid])
    report = H.drive(bus, H.SettlementProjection())
    assert report.dead_lettered == 1
    assert report.discipline_ok
    expected = deepcopy(bus.dead_letters)
    dispositions = bus.disposition_counts()

    exposed = bus.dead_letters
    exposed[0]["deadletterReason"] = "tampered"
    exposed[0]["correlationId"] = "tampered"
    exposed.clear()

    assert bus.dead_letters == expected
    assert bus.disposition_counts() == dispositions
    assert bus.depth == 0
    assert bus.unresolved_leases() == []


def test_missing_window_envelope_and_payload_fields_fail_closed() -> None:
    for field_name in ("captureId", "correlationId", "capturedAt", "topic", "events"):
        document = _window_doc()
        del document[field_name]
        with pytest.raises(H.HarnessError, match=field_name):
            H.parse_window(document)
    for field_name in (*H.REQUIRED_ENVELOPE_FIELDS, "settlementId", "currency", "amount"):
        document = _window_doc()
        del document["events"][0][field_name]
        with pytest.raises(H.HarnessError, match=field_name):
            H.parse_window(document)
    for field_name in H.REQUIRED_ENVELOPE_FIELDS:
        for empty_value in (None, ""):
            document = _window_doc()
            document["events"][0][field_name] = empty_value
            with pytest.raises(H.HarnessError, match=field_name):
                H.parse_window(document)


def test_malformed_capture_shapes_and_nonnumeric_amounts_fail_closed() -> None:
    for malformed in (None, [], "not-an-object"):
        with pytest.raises(H.HarnessError, match="JSON object"):
            H.parse_window(malformed)
    for malformed_events in ([], "not-a-list", {"eventId": "not-a-list"}):
        document = _window_doc()
        document["events"] = malformed_events
        with pytest.raises(H.HarnessError, match="events"):
            H.parse_window(document)
    for malformed_event in (None, [], "not-an-event"):
        document = _window_doc()
        document["events"][0] = malformed_event
        with pytest.raises(H.HarnessError, match=r"event\[0\] must be an object"):
            H.parse_window(document)
    for invalid_amount in (None, "", "not-money", [], {}):
        document = _window_doc()
        document["events"][0]["amount"] = invalid_amount
        with pytest.raises(H.HarnessError, match="amount is not numeric"):
            H.parse_window(document)


def test_invalid_deliveries_deadletter_without_poisoning_valid_identity() -> None:
    original = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, key="valid-key")
    unknown = replace(original, event_type="SETTLEMENT_UNKNOWN")
    keyless = replace(original, idempotency_key="")
    bus = H.PeekLockBus([unknown, keyless, original, original])
    projection = H.SettlementProjection()

    report = H.drive(bus, projection)

    assert report.delivered == 4
    assert report.applied == 1
    assert report.suppressed == 1
    assert report.dead_lettered == 2
    assert report.dispositions == {
        "completed": 2,
        "abandoned": 0,
        "deadlettered": 2,
        "unresolved": 0,
    }
    assert report.discipline_ok
    assert bus.dead_letters[0]["deadletterReason"].startswith("UNKNOWN_EVENT_TYPE:")
    assert bus.dead_letters[1]["deadletterReason"].startswith("MISSING_IDEMPOTENCY_KEY:")
    assert all(row["correlationId"] == original.correlation_id for row in bus.dead_letters)
    assert projection.counts[H.ApplyOutcome.INVALID.value] == 2
    assert len(projection.effects) == 1
    assert bus.depth == 0


def test_two_decimal_hash_precision_preserves_cent_conflicts() -> None:
    """The existing hash contract rounds sub-cent values; it is not Decimal storage."""
    original = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, amount=100.0, key="money-key")
    equivalent = replace(original, currency="zar", amount=100.004)
    different_cent = replace(original, amount=100.01)
    expected = hashlib.sha256(b"S1|ZAR|100.00|money-key").hexdigest()
    expected_cent = hashlib.sha256(b"S1|ZAR|100.01|money-key").hexdigest()
    assert original.request_hash() == expected
    assert equivalent.request_hash() == expected
    assert different_cent.request_hash() == expected_cent
    assert expected != expected_cent
    projection = H.SettlementProjection()
    assert projection.apply(original).outcome is H.ApplyOutcome.APPLIED
    before = projection.fingerprint()

    assert projection.apply(equivalent).outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    conflict = projection.apply(different_cent)

    assert conflict.outcome is H.ApplyOutcome.CONFLICT_HASH_MISMATCH
    assert conflict.dead_letter
    assert not conflict.mutated
    assert projection.fingerprint() == before
    assert projection.terminal_state()["settlements"]["S1"]["amount"] == 100.0
    assert len(projection.effects) == 1