"""Tests for the live event-stream consumer (pure grouping / fan-out logic)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from eventcompliance.consumer import (
    EventAccumulator,
    StreamConsumer,
    parse_stream_event,
    workflow_for_event,
)
from eventcompliance.engine import ComplianceEngine
from eventcompliance.models import Verdict
from eventcompliance.rules import default_rules

SCREENING = "korenet.compliance.screening.completed.v1"
APPROVAL = "korenet.approval.granted.v1"
EVIDENCE = "korenet.audit.evidence.anchored.v1"

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _engine() -> ComplianceEngine:
    return ComplianceEngine(default_rules())


class _FakePublisher:
    def __init__(self) -> None:
        self.published: list = []

    def publish(self, check) -> bool:
        self.published.append(check)
        return True


def _consumer():
    engine = _engine()
    pub = _FakePublisher()
    recorded: list = []
    consumer = StreamConsumer(
        engine,
        pub,  # type: ignore[arg-type]
        service_bus_fqdn="",
        input_topics=["korenet-settlement-events"],
        subscription="event-compliance-monitor",
        on_check=recorded.append,
    )
    return consumer, pub, recorded


# --- parse_stream_event -----------------------------------------------------


def test_parse_camel_case_dict():
    ev = parse_stream_event(
        {
            "eventType": SCREENING,
            "correlationId": "c1",
            "timestampUtc": "2026-01-01T12:00:00+00:00",
        }
    )
    assert ev is not None
    assert ev.event_type == SCREENING
    assert ev.correlation_id == "c1"
    assert ev.occurred_at == T0


def test_parse_snake_case_and_json_string():
    raw = (
        '{"event_type": "%s", "correlation_id": "c2", "occurred_at": "2026-01-01T12:00:00Z"}'
        % APPROVAL
    )
    ev = parse_stream_event(raw)
    assert ev is not None
    assert ev.event_type == APPROVAL
    assert ev.correlation_id == "c2"


def test_parse_bytes_body():
    ev = parse_stream_event(
        b'{"eventType": "%s", "correlationId": "c3", "timestamp": "2026-01-01T12:00:00Z"}'
        % EVIDENCE.encode()
    )
    assert ev is not None and ev.correlation_id == "c3"


def test_parse_naive_timestamp_assumed_utc():
    ev = parse_stream_event(
        {
            "eventType": SCREENING,
            "correlationId": "c4",
            "timestampUtc": "2026-01-01T12:00:00",
        }
    )
    assert ev is not None
    assert ev.occurred_at.tzinfo is not None
    assert ev.occurred_at == T0


def test_parse_rejects_missing_fields_and_garbage():
    assert parse_stream_event({"eventType": SCREENING}) is None  # no correlationId
    assert parse_stream_event({"correlationId": "x"}) is None  # no eventType
    assert parse_stream_event("not json") is None
    assert parse_stream_event(12345) is None
    assert (
        parse_stream_event(
            {"eventType": SCREENING, "correlationId": "x", "timestampUtc": "nope"}
        )
        is None
    )


# --- workflow mapping -------------------------------------------------------


def test_workflow_for_event_maps_required_events():
    eng = _engine()
    assert workflow_for_event(SCREENING, eng) == "settlement"
    assert workflow_for_event(APPROVAL, eng) == "settlement"
    assert workflow_for_event("korenet.unrelated.event.v1", eng) is None


# --- accumulator ------------------------------------------------------------


def test_accumulator_ignores_irrelevant_events():
    eng = _engine()
    acc = EventAccumulator()
    ev = parse_stream_event(
        {
            "eventType": "korenet.unrelated.v1",
            "correlationId": "c",
            "timestampUtc": T0.isoformat(),
        }
    )
    # unrelated events never parse into a known workflow
    assert ev is not None
    assert acc.add(eng, ev) is None


def test_accumulator_earliest_wins_and_dedup():
    eng = _engine()
    acc = EventAccumulator()
    later = parse_stream_event(
        {
            "eventType": SCREENING,
            "correlationId": "c",
            "timestampUtc": (T0 + timedelta(seconds=50)).isoformat(),
        }
    )
    earlier = parse_stream_event(
        {"eventType": SCREENING, "correlationId": "c", "timestampUtc": T0.isoformat()}
    )
    assert acc.add(eng, later) == "settlement"
    assert acc.add(eng, earlier) == "settlement"
    r = acc.reconcile_instance(eng, "settlement", "c", now=T0 + timedelta(seconds=60))
    assert r is not None and r.check.verdict is Verdict.PENDING


# --- end to end ingest ------------------------------------------------------


def _ev(event_type: str, corr: str, offset: int) -> dict:
    return {
        "eventType": event_type,
        "correlationId": corr,
        "timestampUtc": (T0 + timedelta(seconds=offset)).isoformat(),
    }


def test_ingest_full_happy_path_pass_fans_out_once():
    consumer, pub, recorded = _consumer()
    consumer.ingest(_ev(SCREENING, "w1", 0), now=T0 + timedelta(seconds=10))
    consumer.ingest(_ev(APPROVAL, "w1", 60), now=T0 + timedelta(seconds=70))
    r = consumer.ingest(_ev(EVIDENCE, "w1", 120), now=T0 + timedelta(seconds=130))
    assert r is not None and r.check.verdict is Verdict.PASS
    # PASS fanned out exactly once; PENDING intermediates did not fan out
    assert len(pub.published) == 1
    assert pub.published[0].verdict is Verdict.PASS
    # re-delivering the same terminal event does not re-open / re-emit
    assert (
        consumer.ingest(_ev(EVIDENCE, "w1", 120), now=T0 + timedelta(seconds=200))
        is None
    )
    assert len(pub.published) == 1


def test_ingest_pending_does_not_fan_out():
    consumer, pub, _ = _consumer()
    r = consumer.ingest(_ev(SCREENING, "w2", 0), now=T0 + timedelta(seconds=10))
    assert r is not None and r.check.verdict is Verdict.PENDING
    assert pub.published == []


def test_out_of_order_is_stale_and_fans_out():
    consumer, pub, _ = _consumer()
    # evidence anchored BEFORE approval → ordering violated → STALE
    consumer.ingest(_ev(SCREENING, "w3", 0), now=T0 + timedelta(seconds=5))
    consumer.ingest(_ev(EVIDENCE, "w3", 30), now=T0 + timedelta(seconds=35))
    r = consumer.ingest(_ev(APPROVAL, "w3", 60), now=T0 + timedelta(seconds=65))
    assert r is not None and r.check.verdict is Verdict.STALE
    assert len(pub.published) == 1 and pub.published[0].verdict is Verdict.STALE


# --- silence sweep ----------------------------------------------------------


def test_sweep_flags_gap_on_silence():
    consumer, pub, _ = _consumer()
    # only screening ever arrives; instance stays PENDING then deadline passes
    r = consumer.ingest(_ev(SCREENING, "w4", 0), now=T0 + timedelta(seconds=10))
    assert r is not None and r.check.verdict is Verdict.PENDING
    assert pub.published == []
    # sweep well past the 3600s deadline → GAP fans out
    emitted = consumer.sweep(now=T0 + timedelta(seconds=4000))
    assert emitted == 1
    assert len(pub.published) == 1 and pub.published[0].verdict is Verdict.GAP
    # subsequent sweep is idempotent (no duplicate fan-out)
    assert consumer.sweep(now=T0 + timedelta(seconds=5000)) == 0
    assert len(pub.published) == 1
