"""Tests for the settlement-event consumer (Option 3 consumer of
sovereign_crypto_core).

Exercises the full bus-agnostic consumer logic with plain dict messages — no
Azure dependency — covering exactly-once (inbox), replay suppression, the
fail-closed double-spend guard, malformed-message dead-lettering, and the
read-only audit observation staged on the outbox.

    python -m pytest tests/test_sovereign_settlement_consumer_core.py -q
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    ConsumerOutcome,
    SettlementEventConsumer,
)


def _msg(message_id: str, idem: str, status: str = "PENDING", **extra):
    base = {
        "messageId": message_id,
        "correlationId": f"corr-{message_id}",
        "operation": "settlement.transfer",
        "idempotencyKey": idem,
        "status": status,
    }
    base.update(extra)
    return base


def test_new_message_is_processed_and_journaled():
    c = SettlementEventConsumer()
    r = c.handle(_msg("m1", "idem-1"))
    assert r.outcome is ConsumerOutcome.PROCESSED
    assert r.dead_letter is False
    assert r.marker is not None and r.marker["idempotencyKey"] == "idem-1"
    # inbox marked, journal integrity intact, observation staged
    assert c.inbox.already_processed("m1") is True
    assert c.journal.verify() is True
    obs = c.outbox.pending()
    assert len(obs) == 1
    assert obs[0].topic == "korenet-settlement-diagnostics"
    assert obs[0].correlation_id == "corr-m1"
    assert obs[0].causation_id == "m1"
    assert obs[0].payload["outcome"] == "PROCESSED"


def test_redelivered_message_id_is_deduped():
    c = SettlementEventConsumer()
    c.handle(_msg("m1", "idem-1"))
    r = c.handle(_msg("m1", "idem-1"))  # same messageId redelivered
    assert r.outcome is ConsumerOutcome.DUPLICATE
    assert r.dead_letter is False
    # no second observation staged
    assert len(c.outbox.pending()) == 1


def test_same_idem_status_different_message_is_replay_suppressed():
    c = SettlementEventConsumer()
    c.handle(_msg("ra", "idem-r", status="PENDING"))
    r = c.handle(_msg("rb", "idem-r", status="PENDING"))  # replay w/ new msg id
    assert r.outcome is ConsumerOutcome.REPLAY_SUPPRESSED
    assert r.dead_letter is False
    assert r.marker is not None and r.marker["duplicate"] is True


def test_double_spend_after_terminal_is_rejected_fail_closed():
    c = SettlementEventConsumer()
    assert c.handle(_msg("t1", "idem-ds", status="FINAL")).outcome is (
        ConsumerOutcome.PROCESSED
    )
    r = c.handle(_msg("t2", "idem-ds", status="AUTHORIZED"))  # re-open money move
    assert r.outcome is ConsumerOutcome.REJECTED_DOUBLE_SPEND
    assert r.dead_letter is True
    # the rejection is audited on the outbox
    assert any(
        o.payload["outcome"] == "REJECTED_DOUBLE_SPEND" for o in c.outbox.pending()
    )


def test_missing_operation_is_invalid_dead_letter():
    c = SettlementEventConsumer()
    bad = _msg("b1", "idem-b")
    del bad["operation"]
    r = c.handle(bad)
    assert r.outcome is ConsumerOutcome.INVALID
    assert r.dead_letter is True
    assert c.inbox.already_processed("b1") is False  # not marked processed


def test_missing_idempotency_key_is_invalid():
    c = SettlementEventConsumer()
    bad = _msg("b2", "idem-x")
    del bad["idempotencyKey"]
    r = c.handle(bad)
    assert r.outcome is ConsumerOutcome.INVALID
    assert r.dead_letter is True


def test_unknown_status_is_invalid():
    c = SettlementEventConsumer()
    r = c.handle(_msg("b3", "idem-y", status="NOT_A_STATUS"))
    assert r.outcome is ConsumerOutcome.INVALID
    assert r.dead_letter is True


def test_missing_message_id_or_correlation_is_invalid():
    c = SettlementEventConsumer()
    assert c.handle({"operation": "x", "idempotencyKey": "i"}).outcome is (
        ConsumerOutcome.INVALID
    )
    assert c.handle({"messageId": "only-id"}).outcome is ConsumerOutcome.INVALID


def test_non_mapping_message_is_invalid():
    c = SettlementEventConsumer()
    r = c.handle(["not", "a", "mapping"])  # type: ignore[arg-type]
    assert r.outcome is ConsumerOutcome.INVALID
    assert r.dead_letter is True


def test_snake_case_keys_are_accepted():
    c = SettlementEventConsumer()
    r = c.handle(
        {
            "message_id": "s1",
            "correlation_id": "cs1",
            "operation": "settlement.transfer",
            "idempotency_key": "idem-s1",
            "status": "PENDING",
        }
    )
    assert r.outcome is ConsumerOutcome.PROCESSED
    assert c.inbox.already_processed("s1") is True


def test_distinct_operations_all_journaled_and_chain_valid():
    c = SettlementEventConsumer()
    for i in range(25):
        r = c.handle(_msg(f"m{i}", f"idem-{i}"))
        assert r.outcome is ConsumerOutcome.PROCESSED
    assert c.journal.verify() is True
    assert len(c.outbox.pending()) == 25


def test_result_to_dict_shape():
    c = SettlementEventConsumer()
    d = c.handle(_msg("m1", "idem-1")).to_dict()
    assert set(d) == {
        "outcome",
        "messageId",
        "correlationId",
        "detail",
        "deadLetter",
        "marker",
    }
    assert d["outcome"] == "PROCESSED"
    assert d["deadLetter"] is False
