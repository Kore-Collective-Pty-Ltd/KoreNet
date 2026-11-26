"""Tests for the EventBus silence watchdog check.

Follows the Q.U.E.S.T. diagnostic test conventions in
tests/test_quest_diagnostics.py: injectable providers, no network, every
emitted event carries correlationId/causationId/tenantId, and ambiguity
fails closed.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from korenet_infrastructure.services.eventbus_silence_watchdog import (
    ERROR_TOPIC,
    EventBusSilenceWatchdog,
    SILENCE_LOG_MARKER,
    count_silence_markers,
    run_eventbus_silence_check,
)
from korenet_infrastructure.sovereign.kors_watchdog_sentinel import (
    KORSWatchdogSentinel,
)

FIXED = datetime(2026, 10, 12, 12, 0, 0, tzinfo=timezone.utc)
TOPICS = ["settlement-events", "ledger-events"]


def _collect_events():
    events = []

    def emit(event_type, payload=None):
        events.append({"eventType": event_type, **(payload or {})})

    return events, emit


def _healthy_watchdog(events_emit=None, **overrides):
    emit = events_emit or (lambda et, pl: None)
    last = FIXED - timedelta(seconds=30)
    kwargs = dict(
        get_last_event_at=lambda topic: last,
        get_dlq_depth=lambda topic: 0,
        get_silence_marker_count=lambda: 0,
        emit_event=emit,
        notify_failure=Mock(),
        critical_topics=TOPICS,
        silence_threshold_seconds=300,
        now=lambda: FIXED,
    )
    kwargs.update(overrides)
    return EventBusSilenceWatchdog(**kwargs)


# ── happy path ────────────────────────────────────────────────────────────────


def test_all_healthy_emits_pass_with_correlation():
    events, emit = _collect_events()
    notify = Mock()
    watchdog = _healthy_watchdog(events_emit=emit, notify_failure=notify)
    result = watchdog.run(causation_id="sweep-42")

    assert result.passed is True
    assert result.summary["status"] == "PASS"
    assert notify.call_count == 0
    check_events = [e for e in events if e["eventType"] == "eventbus.silence.check"]
    assert len(check_events) == 1
    event = check_events[0]
    assert event["status"] == "PASS"
    assert event["correlationId"] == result.run_id
    assert event["causationId"] == "sweep-42"
    assert event["tenantId"] == "korenet"
    assert event["messageId"]
    assert event["timestampUtc"]


def test_emitted_events_share_run_correlation():
    events, emit = _collect_events()
    result = _healthy_watchdog(events_emit=emit).run()
    assert events
    assert all(e["correlationId"] == result.run_id for e in events)
    assert all(e["causationId"] == result.run_id for e in events)


# ── (a) topic silence ─────────────────────────────────────────────────────────


def test_silent_critical_topic_fails_and_alerts():
    events, emit = _collect_events()
    notify = Mock()
    stale = {
        "settlement-events": FIXED - timedelta(minutes=10),
        "ledger-events": FIXED - timedelta(seconds=30),
    }
    watchdog = _healthy_watchdog(
        events_emit=emit,
        notify_failure=notify,
        get_last_event_at=lambda topic: stale[topic],
    )
    result = watchdog.run()

    assert result.passed is False
    silence = next(c for c in result.checks if c["check"] == "TopicSilence")
    assert silence["passed"] is False
    assert [s["topic"] for s in silence["silent_topics"]] == ["settlement-events"]
    assert silence["healthy_topics"] == ["ledger-events"]
    notify.assert_called_once()
    alert = notify.call_args.args[0]
    assert alert["correlationId"] == result.run_id
    assert alert["severity"] == "CRITICAL"


def test_missing_last_event_evidence_fails_closed():
    watchdog = _healthy_watchdog(get_last_event_at=lambda topic: None)
    result = watchdog.run()
    assert result.passed is False
    silence = next(c for c in result.checks if c["check"] == "TopicSilence")
    assert len(silence["silent_topics"]) == len(TOPICS)


@pytest.mark.parametrize(
    "bad_ts",
    ["not-a-timestamp", "2026-10-12 11:59:00", 12345, FIXED - timedelta(hours=1)],
)
def test_ambiguous_or_stale_timestamps_fail_closed(bad_ts):
    watchdog = _healthy_watchdog(get_last_event_at=lambda topic: bad_ts)
    assert watchdog.run().passed is False


def test_last_event_provider_error_fails_closed():
    def boom(topic):
        raise RuntimeError("metrics endpoint down")

    watchdog = _healthy_watchdog(get_last_event_at=boom)
    result = watchdog.run()
    assert result.passed is False
    silence = next(c for c in result.checks if c["check"] == "TopicSilence")
    assert all("provider error" in s.get("reason", "") for s in silence["silent_topics"])


# ── (b) DLQ depth ────────────────────────────────────────────────────────────


def test_dlq_depth_over_threshold_fails():
    events, emit = _collect_events()
    depths = {"settlement-events": 0, "ledger-events": 7}
    watchdog = _healthy_watchdog(
        events_emit=emit, get_dlq_depth=lambda topic: depths[topic]
    )
    result = watchdog.run()

    assert result.passed is False
    dlq = next(c for c in result.checks if c["check"] == "DlqDepth")
    assert dlq["passed"] is False
    assert dlq["violations"] == [
        {"topic": "ledger-events", "dlq_depth": 7, "threshold": 0}
    ]
    assert any(e["eventType"] == "eventbus.silence.dlq" for e in events)


def test_dlq_provider_error_fails_closed():
    def boom(topic):
        raise RuntimeError("dlq unreadable")

    assert _healthy_watchdog(get_dlq_depth=boom).run().passed is False


# ── EVENTBUS-SILENCE marker ───────────────────────────────────────────────────


def test_silence_marker_count_above_zero_fails():
    watchdog = _healthy_watchdog(get_silence_marker_count=lambda: 2)
    result = watchdog.run()
    assert result.passed is False
    marker = next(c for c in result.checks if c["check"] == "SilenceMarker")
    assert marker["marker_count"] == 2


def test_marker_provider_error_fails_closed():
    def boom():
        raise RuntimeError("log scrape failed")

    assert _healthy_watchdog(get_silence_marker_count=boom).run().passed is False


def test_count_silence_markers_scans_log_lines():
    lines = [
        "INFO all good",
        f'CRITICAL {SILENCE_LOG_MARKER} emergency Event Hub publish failed',
        "WARNING something else",
        f"{SILENCE_LOG_MARKER} second lost event",
    ]
    assert count_silence_markers(lines) == 2
    assert count_silence_markers([]) == 0


# ── delivery / fan-out ────────────────────────────────────────────────────────


def test_emit_failure_marks_run_failed_and_still_alerts():
    notify = Mock()

    def bus_down(event_type, payload):
        raise RuntimeError("bus offline")

    watchdog = _healthy_watchdog(emit_event=bus_down, notify_failure=notify)
    result = watchdog.run()
    assert result.passed is False
    assert result.summary["deliveryFailures"]
    notify.assert_called_once()


def test_notify_failure_is_recorded_not_raised():
    def notify_boom(alert):
        raise RuntimeError("teams down")

    watchdog = _healthy_watchdog(
        get_silence_marker_count=lambda: 1, notify_failure=notify_boom
    )
    result = watchdog.run()
    assert result.passed is False
    assert result.summary["alertDeliveryFailure"] == "RuntimeError"


def test_unconfigured_providers_fail_closed():
    result = run_eventbus_silence_check(
        emit_event=lambda et, pl: None, notify_failure=lambda a: None
    )
    assert result.passed is False
    assert result.summary["status"] == "FAIL"


# ── wiring into the KORS watchdog health surface ──────────────────────────────


def test_kors_watchdog_marks_eventbus_unhealthy_on_silence():
    sentinel = KORSWatchdogSentinel()
    sentinel.initialize()
    watchdog = _healthy_watchdog(get_silence_marker_count=lambda: 3)
    sentinel.attach_eventbus_silence_check(watchdog.run)

    sweep = sentinel.run_health_sweep()

    assert sweep["all_healthy"] is False
    check = sentinel.health_checks["EVENTBUS_SERVICE"]
    assert check.status == "UNHEALTHY"
    assert any("eventbus silence check" in i for i in check.issues)
    assert any(a.alert_type == "EVENTBUS_SILENCE" for a in sentinel.alerts)


def test_kors_watchdog_eventbus_healthy_when_check_passes():
    sentinel = KORSWatchdogSentinel()
    sentinel.initialize()
    sentinel.attach_eventbus_silence_check(_healthy_watchdog().run)

    sweep = sentinel.run_health_sweep()

    assert sentinel.health_checks["EVENTBUS_SERVICE"].status == "HEALTHY"
    assert sweep["all_healthy"] is True


def test_kors_watchdog_checker_error_fails_closed():
    sentinel = KORSWatchdogSentinel()
    sentinel.initialize()

    def boom():
        raise RuntimeError("check crashed")

    sentinel.attach_eventbus_silence_check(boom)
    sentinel.run_health_sweep()

    assert sentinel.health_checks["EVENTBUS_SERVICE"].status == "UNHEALTHY"


def test_error_topic_constant_is_infrastructure_errors():
    assert ERROR_TOPIC == "korenet-infrastructure-errors"
