"""Consumer idempotency tests: at-least-once redelivery is processed once."""

from __future__ import annotations

import dataclasses
from typing import List, Optional

import pytest
from pcr.config import Settings
from pcr.consumer import ConfirmationRequestConsumer
from pcr.idempotency import DedupCache, JsonlDedupCache, build_dedup_cache

from .conftest import FakeSources


def test_dedup_cache_membership_and_add():
    cache = DedupCache(max_size=3)
    assert "a" not in cache
    cache.add("a")
    assert "a" in cache
    assert len(cache) == 1


def test_dedup_cache_evicts_lru():
    cache = DedupCache(max_size=2)
    cache.add("a")
    cache.add("b")
    # Touch "a" so "b" becomes least-recently-used.
    assert "a" in cache
    cache.add("c")  # evicts "b"
    assert "a" in cache
    assert "c" in cache
    assert "b" not in cache
    assert len(cache) == 2


def test_jsonldedupcache_survives_restart(tmp_path):
    """Durable dedup: a key added by one instance is seen by a new instance."""
    path = str(tmp_path / "dedupe.jsonl")
    first = JsonlDedupCache(path)
    assert "m-42" not in first
    first.add("m-42")
    # Simulate restart: brand-new cache object over the same file.
    second = JsonlDedupCache(path)
    assert "m-42" in second
    assert "m-43" not in second


def test_build_dedup_cache_defaults_to_jsonl(tmp_path):
    settings = dataclasses.replace(
        Settings(),
        dedup_store="jsonl",
        dedup_path=str(tmp_path / "dedupe.jsonl"),
    )
    cache = build_dedup_cache(settings)
    assert isinstance(cache, JsonlDedupCache)


def test_build_dedup_cache_memory_opt_out():
    settings = dataclasses.replace(Settings(), dedup_store="memory", dedup_path="")
    assert isinstance(build_dedup_cache(settings), DedupCache)


class _FakeMessage:
    """Minimal stand-in for a Service Bus received message."""

    def __init__(self, body: str, message_id: str, correlation_id: str) -> None:
        self._body = body
        self.message_id = message_id
        self.correlation_id = correlation_id

    def __str__(self) -> str:
        return self._body


class _FakeReceiver:
    """Records settlement calls made by the consumer."""

    def __init__(self) -> None:
        self.completed: List[str] = []
        self.dead_lettered: List[str] = []
        self.abandoned: List[str] = []
        self.operations: List[str] = []

    async def complete_message(self, msg) -> None:
        self.completed.append(msg.message_id)
        self.operations.append("complete")

    async def dead_letter_message(
        self, msg, reason: str = "", error_description: str = ""
    ) -> None:
        self.dead_lettered.append(msg.message_id)
        self.operations.append(f"dead-letter:{reason}")

    async def abandon_message(self, msg) -> None:
        self.abandoned.append(msg.message_id)
        self.operations.append("abandon")


@pytest.fixture
def dedup_settings() -> Settings:
    # Hermetic: force the in-memory store so tests never touch /var/lib.
    return dataclasses.replace(
        Settings(), dedup_enabled=True, dedup_store="memory", dedup_path=""
    )


@pytest.mark.asyncio
async def test_duplicate_message_processed_once(monkeypatch, dedup_settings):
    calls: List[str] = []

    async def _fake_handle_request(*, uetr, correlation_id, **_kwargs):
        calls.append(uetr)

        class _Outcome:
            def to_dict(self_inner):
                return {"uetr": uetr, "status": "CONFIRMED"}

        return _Outcome()

    events: List[str] = []
    monkeypatch.setattr(
        "pcr.consumer.handle_request", _fake_handle_request, raising=True
    )
    monkeypatch.setattr(
        "pcr.consumer.emit_event",
        lambda *a, **k: events.append(k.get("event_type")),
        raising=True,
    )

    consumer = ConfirmationRequestConsumer(FakeSources(), dedup_settings)
    receiver = _FakeReceiver()
    body = '{"uetr": "U1", "requestType": "confirmation"}'

    first = _FakeMessage(body, message_id="m-1", correlation_id="c-1")
    second = _FakeMessage(body, message_id="m-1", correlation_id="c-2")

    await consumer._process(receiver, first)
    await consumer._process(receiver, second)

    # Business logic ran exactly once despite two deliveries of the same message id.
    assert calls == ["U1"]
    # Both deliveries are settled (completed) so neither is redelivered.
    assert receiver.completed == ["m-1", "m-1"]
    assert receiver.abandoned == []
    # The second delivery emits the duplicate-skipped event, not a resolved one.
    assert "BankConfirmationRequestResolved" in events
    assert "BankConfirmationRequestDuplicateSkipped" in events


@pytest.mark.asyncio
async def test_dedup_not_recorded_on_transient_failure(monkeypatch, dedup_settings):
    calls: List[str] = []

    async def _boom(*, uetr, correlation_id, **_kwargs):
        calls.append(uetr)
        raise RuntimeError("transient backend error")

    monkeypatch.setattr("pcr.consumer.handle_request", _boom, raising=True)
    monkeypatch.setattr("pcr.consumer.emit_event", lambda *a, **k: None, raising=True)
    monkeypatch.setattr("pcr.consumer.emit_error", lambda *a, **k: None, raising=True)

    consumer = ConfirmationRequestConsumer(FakeSources(), dedup_settings)
    receiver = _FakeReceiver()
    body = '{"uetr": "U1", "requestType": "confirmation"}'

    msg = _FakeMessage(body, message_id="m-9", correlation_id="c-9")
    await consumer._process(receiver, msg)
    # A transient failure abandons the message and does NOT mark it seen, so the
    # redelivery is reprocessed rather than silently skipped.
    await consumer._process(receiver, _FakeMessage(body, "m-9", "c-9b"))

    assert calls == ["U1", "U1"]
    assert receiver.abandoned == ["m-9", "m-9"]
    assert receiver.completed == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("body", "error_code", "reason"),
    [
        ("{broken", "CONSUMER_MALFORMED_MESSAGE", "malformed-json"),
        (
            '{"requestType":"confirmation"}',
            "CONSUMER_MISSING_UETR",
            "missing-uetr",
        ),
        (
            '{"requestType":"teleport","uetr":"U1"}',
            "CONSUMER_UNKNOWN_REQUEST_TYPE",
            "unknown-request-type",
        ),
    ],
)
async def test_permanent_failure_emits_error_before_dead_letter(
    monkeypatch, dedup_settings, body, error_code, reason
):
    receiver = _FakeReceiver()
    errors = []

    def fake_emit_error(*_args, **kwargs):
        errors.append(kwargs)
        receiver.operations.append("error")

    monkeypatch.setattr("pcr.consumer.emit_error", fake_emit_error, raising=True)
    consumer = ConfirmationRequestConsumer(FakeSources(), dedup_settings)

    await consumer._process(
        receiver, _FakeMessage(body, message_id="message-1", correlation_id="corr-1")
    )

    assert receiver.operations == ["error", f"dead-letter:{reason}"]
    assert errors[0]["code"] == error_code
    assert errors[0]["correlation_id"] == "corr-1"
    assert errors[0]["causation_id"] == "message-1"
    assert receiver.completed == []
    assert receiver.abandoned == []
