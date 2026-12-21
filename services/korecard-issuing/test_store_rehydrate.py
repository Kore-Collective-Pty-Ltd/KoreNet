"""Rehydration from persisted card_events envelopes.

Without this, pod restart or a second uvicorn worker makes issued cards
vanish from load() while their events still exist in PostgreSQL.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))

from domain import Card, CardIssued, CardRequested, CardStatus  # noqa: E402
from store import EventStore, event_from_envelope  # noqa: E402


def _envelope(evt) -> dict:
    return evt.envelope()


def test_event_from_envelope_roundtrip_card_requested():
    evt = CardRequested(
        aggregate_id="agg-1", correlation_id="cid-1",
        cardholder="Ada Lovelace", kore_id="KID-1", currency="ZAR",
        card_type="virtual", scheme="visa", bin="448725",
    )
    rebuilt = event_from_envelope(_envelope(evt))
    assert isinstance(rebuilt, CardRequested)
    assert rebuilt.aggregate_id == "agg-1"
    assert rebuilt.cardholder == "Ada Lovelace"
    assert rebuilt.bin == "448725"
    assert rebuilt.event_id == evt.event_id


def test_event_from_envelope_roundtrip_card_issued_never_pan():
    evt = CardIssued(
        aggregate_id="agg-1", correlation_id="cid-2",
        token="tok", bin="448725", last4="1234", expiry="2029-09",
    )
    env = _envelope(evt)
    assert "pan" not in env["payload"]
    rebuilt = event_from_envelope(env)
    assert isinstance(rebuilt, CardIssued)
    assert rebuilt.last4 == "1234"
    assert rebuilt.expiry == "2029-09"


def test_event_from_envelope_rejects_foreign_and_corrupt():
    assert event_from_envelope({"eventType": "korenet.other.thing.v1"}) is None
    assert event_from_envelope({"eventType": "korenet.card.nonexistent.v1"}) is None
    assert event_from_envelope({}) is None
    # unknown payload keys are ignored, not fatal
    env = _envelope(CardRequested(aggregate_id="a", correlation_id="c",
                                  cardholder="X", currency="ZAR", bin="448725"))
    env["payload"]["unexpected"] = "dropped"
    rebuilt = event_from_envelope(env)
    assert isinstance(rebuilt, CardRequested)


def test_card_rehydrate_from_persisted_envelopes():
    card, requested = Card.request(
        cardholder="Ada Lovelace", currency="ZAR", bin="448725",
        kore_id="KID-1", correlation_id="cid-r")
    card.issue(issue_date=datetime(2026, 9, 25, tzinfo=timezone.utc).date(),
               validity_years=3, correlation_id="cid-i")
    # rebuild the issued event list the way _load_pg would
    envelopes = [requested.envelope(),
                 CardIssued(aggregate_id=card.aggregate_id, correlation_id="cid-i",
                            token=card.token, bin=card.bin, last4=card.last4,
                            expiry=card.expiry).envelope()]
    events = [event_from_envelope(e) for e in envelopes]
    assert all(e is not None for e in events)
    rehydrated = Card.rehydrate(card.aggregate_id, events)
    assert rehydrated.status == CardStatus.ISSUED
    assert rehydrated.last4 == card.last4
    assert rehydrated._issued_pan is None  # PAN never rehydrates


def test_memory_only_store_unchanged_without_pg(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    store = EventStore()
    card, evt = Card.request(cardholder="B", currency="USD", bin="453212",
                             correlation_id="c")
    store.append(card.aggregate_id, 0, [evt])
    assert len(store.load(card.aggregate_id)) == 1
    assert store.load("missing") == []
