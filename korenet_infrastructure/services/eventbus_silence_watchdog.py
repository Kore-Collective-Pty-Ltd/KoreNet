"""EventBus Silence Watchdog — v7.7.7 (Q.U.E.S.T.-aligned diagnostic check).

Nothing alerted when the bus went quiet: a topic that stops producing events
is indistinguishable from a healthy-but-idle topic unless a watchdog *asserts*
expected liveness. This check is the assertion. It follows the Q.U.E.S.T.
diagnostic conventions from ``services/shared/quest_diagnostics.py``:

    * every run emits a structured PASS/FAIL diagnostic event — a quiet
      watchdog is itself reportable, never inferred healthy;
    * every event carries ``correlationId`` / ``causationId`` / ``tenantId`` /
      ``messageId`` / ``timestampUtc``;
    * **fail closed on ambiguity**: missing evidence, unparseable timestamps,
      provider errors, or unreadable counters all count as FAIL — "no news"
      is never treated as success.

Checks performed per run:

    1. ``TopicSilence``   — every critical topic must have a last-published
       timestamp within ``silence_threshold_seconds`` (default 5 min).
    2. ``DlqDepth``       — dead-letter depth per critical topic must be
       ``<= dlq_depth_threshold``.
    3. ``SilenceMarker``  — the scrapeable ``[EVENTBUS-SILENCE]`` critical log
       marker emitted by ``event_bus_singleton._emergency_eh_publish`` (an
       event LOST because Service Bus *and* the emergency Event Hub were
       unreachable) must not have fired inside the window.

Routing (error-routing law — no silent fallbacks):

    * diagnostic results are published to ``korenet-infrastructure-errors``
      via ``event_bus_singleton._publish`` — that topic auto-routes to the
      Teams **Sentinel Alerts** channel via ``TOPIC_CHANNEL_MAP``;
    * on FAIL an alert is additionally pushed through ``notify_failure``
      (default: ``TeamsGraphIntegration.send_to_teams("Sentinel Alerts")``)
      so the alert survives even when the bus itself is the thing that died.

All data providers are injectable callables so the check is fully unit-testable
offline. Missing providers fail closed — like QUEST, unconfigured means FAIL,
never inferred readiness.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional

logger = logging.getLogger("korenet.eventbus_silence_watchdog")

VERSION = "7.7.7"

# Scrapeable marker emitted by
# korenet_infrastructure.middleware.event_bus_singleton._emergency_eh_publish
# when BOTH Service Bus and the emergency Event Hub are unreachable and the
# event is lost. Any occurrence inside the check window is a hard FAIL.
SILENCE_LOG_MARKER = "[EVENTBUS-SILENCE]"

# Topic the diagnostic result + alert are published to. Mapped to the Teams
# "Sentinel Alerts" channel by event_bus_connector.TOPIC_CHANNEL_MAP.
ERROR_TOPIC = "korenet-infrastructure-errors"

# Teams channel for the out-of-band alert path (bus-independent notify).
TEAMS_ALERT_CHANNEL = "Sentinel Alerts"

# Critical topics that must produce within the silence window. Mirrors the
# publisher surface in event_bus_singleton — the topics a healthy sovereign
# control plane is never allowed to go quiet on for long.
DEFAULT_CRITICAL_TOPICS: List[str] = [
    "settlement-events",
    "ledger-events",
    "compliance-events",
    "security-events",
    "enforcement-events",
    "control-plane-events",
    "vault-events",
]

DEFAULT_SILENCE_THRESHOLD_SECONDS = 300  # N minutes = 5
DEFAULT_DLQ_DEPTH_THRESHOLD = 0


def _unavailable(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError("Watchdog provider is not configured")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _default_emit(event_type: str, payload: Dict[str, Any]) -> None:
    """Route the diagnostic event onto the Service Bus error topic.

    ``_publish`` never raises and internally falls back to the emergency
    Event Hub path (which emits ``[EVENTBUS-SILENCE]``) if the bus is down —
    so a dead bus cannot silently swallow this check's own FAIL event.
    """
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )

    _eb_publish(
        ERROR_TOPIC,
        {"event_type": event_type, "sovereign_version": VERSION, **payload},
    )


def _default_notify(alert: Dict[str, Any]) -> Dict[str, Any]:
    """Out-of-band Teams alert via TeamsGraphIntegration.

    Independent of the Service Bus path so a bus outage still pages humans.
    """
    from korenet_infrastructure.middleware.event_bus_singleton import get_teams

    teams = get_teams()
    if teams is None:
        raise RuntimeError("TeamsGraphIntegration unavailable")
    summary = alert.get("summary", {})
    return teams.send_to_teams(
        TEAMS_ALERT_CHANNEL,
        json.dumps(
            {
                "eventType": alert.get("eventType"),
                "status": alert.get("status"),
                "correlationId": alert.get("correlationId"),
                "failures": summary.get("failures", []),
            },
            default=str,
        ),
    )


def count_silence_markers(lines: Iterable[str]) -> int:
    """Count ``[EVENTBUS-SILENCE]`` markers in a stream of log lines.

    The marker is the last-resort record left when an emergency Event Hub
    publish fails — each one is an event that was LOST, so even a single
    occurrence fails the check.
    """
    return sum(1 for line in lines if SILENCE_LOG_MARKER in line)


@dataclass
class EventBusSilenceCheckResult:
    """Aggregate result of one watchdog run (Q.U.E.S.T. result shape)."""

    run_id: str
    timestamp: str
    passed: bool
    checks: List[Dict[str, Any]] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    causation_id: Optional[str] = None
    trigger: str = "watchdog-sweep"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "correlationId": self.run_id,
            "causationId": self.causation_id or self.run_id,
            "trigger": self.trigger,
            "timestampUtc": self.timestamp,
            "passed": self.passed,
            "checks": self.checks,
            "summary": self.summary,
        }


class EventBusSilenceWatchdog:
    """Watchdog check: detect a silent EventBus before callers notice.

    Parameters
    ----------
    get_last_event_at : callable(topic) -> datetime | ISO str | None
        Most recent publish timestamp for a topic. ``None``/missing means
        *no evidence of activity* — fail-closed, counts as silent.
    get_dlq_depth : callable(topic) -> int
        Dead-letter queue depth for a topic.
    get_silence_marker_count : callable() -> int
        Number of ``[EVENTBUS-SILENCE]`` markers observed in the window
        (scraped from logs/metrics by the caller or a log sink).
    emit_event : callable(event_type, payload)
        Diagnostic event sink. Default publishes to ERROR_TOPIC via the
        event-bus singleton.
    notify_failure : callable(alert_dict)
        Teams alert path invoked on FAIL. Default posts to the
        Sentinel Alerts channel via TeamsGraphIntegration.
    critical_topics : list[str]
        Topics that must stay live. Defaults to DEFAULT_CRITICAL_TOPICS.
    silence_threshold_seconds : int
        N-minute silence window (default 300s).
    dlq_depth_threshold : int
        Maximum tolerable DLQ depth per topic (default 0).
    tenant_id : str
        Stamped onto every emitted event per the fleet correlation contract.
    """

    def __init__(
        self,
        *,
        get_last_event_at: Callable[[str], Any] = _unavailable,
        get_dlq_depth: Callable[[str], int] = _unavailable,
        get_silence_marker_count: Callable[[], int] = _unavailable,
        emit_event: Callable[[str, Dict[str, Any]], None] = _default_emit,
        notify_failure: Callable[[Dict[str, Any]], Any] = _default_notify,
        critical_topics: Optional[List[str]] = None,
        silence_threshold_seconds: int = DEFAULT_SILENCE_THRESHOLD_SECONDS,
        dlq_depth_threshold: int = DEFAULT_DLQ_DEPTH_THRESHOLD,
        tenant_id: str = "korenet",
        now: Callable[[], datetime] = _utcnow,
    ) -> None:
        if not 0 < silence_threshold_seconds < float("inf"):
            raise ValueError("silence_threshold_seconds must be finite and positive")
        if not 0 <= dlq_depth_threshold < float("inf"):
            raise ValueError("dlq_depth_threshold must be finite and >= 0")
        self._last_event_at = get_last_event_at
        self._dlq_depth = get_dlq_depth
        self._marker_count = get_silence_marker_count
        self._emit_sink = emit_event
        self._notify = notify_failure
        self._topics = list(critical_topics or DEFAULT_CRITICAL_TOPICS)
        self._silence_threshold = int(silence_threshold_seconds)
        self._dlq_threshold = int(dlq_depth_threshold)
        self._tenant_id = tenant_id
        self._now = now
        self._correlation_id = str(uuid.uuid4())
        self._causation_id: Optional[str] = None
        self._trigger = "watchdog-sweep"
        self._delivery_errors: List[str] = []

    # ── plumbing ─────────────────────────────────────────────────────────

    def _envelope(self, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            **payload,
            "eventType": event_type,
            "correlationId": self._correlation_id,
            "causationId": self._causation_id or self._correlation_id,
            "tenantId": self._tenant_id,
            "trigger": self._trigger,
            "timestampUtc": self._now().isoformat(),
            "source": "eventbus.silence.watchdog",
            "sovereign_version": VERSION,
            "messageId": hashlib.sha256(
                f"{self._correlation_id}:{event_type}".encode()
            ).hexdigest(),
        }

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> bool:
        envelope = self._envelope(event_type, payload)
        try:
            self._emit_sink(event_type, envelope)
            return True
        except Exception as exc:
            # Diagnostic delivery failure must never be silent — record and
            # log it; the aggregate result will mark the run failed.
            self._delivery_errors.append(event_type)
            logger.error(
                json.dumps(
                    self._envelope(
                        "eventbus.silence.delivery_failed",
                        {
                            "severity": "HIGH",
                            "failedEventType": event_type,
                            "errorType": type(exc).__name__,
                        },
                    )
                )
            )
            return False

    def _parse_observed_at(self, topic: str, raw: Any) -> Optional[datetime]:
        """Parse a provider-supplied timestamp; None => unusable evidence."""
        if raw is None:
            return None
        if isinstance(raw, datetime):
            parsed = raw
        elif isinstance(raw, str):
            try:
                parsed = datetime.fromisoformat(raw)
            except ValueError:
                logger.warning(
                    "Unparseable last-event timestamp topic=%s value=%r "
                    "correlationId=%s",
                    topic,
                    raw,
                    self._correlation_id,
                )
                return None
        else:
            return None
        if parsed.tzinfo is None:
            # Naive timestamps are ambiguous evidence — fail closed by
            # rejecting them rather than assuming UTC.
            return None
        return parsed

    # ── checks ───────────────────────────────────────────────────────────

    def check_topic_silence(self) -> Dict[str, Any]:
        """Assert every critical topic published within the silence window."""
        reference = self._now()
        if reference.tzinfo is None:
            raise ValueError("Diagnostic clock must be timezone aware")
        silent: List[Dict[str, Any]] = []
        healthy: List[str] = []
        for topic in self._topics:
            age_seconds: Optional[float] = None
            last_event_at: Optional[str] = None
            try:
                observed = self._parse_observed_at(
                    topic, self._last_event_at(topic)
                )
            except Exception as exc:
                observed = None
                silent.append(
                    {
                        "topic": topic,
                        "reason": f"provider error: {type(exc).__name__}",
                    }
                )
                continue
            if observed is not None:
                last_event_at = observed.isoformat()
                age_seconds = (reference - observed).total_seconds()
                # Future timestamps are as invalid as missing ones — the
                # evidence cannot be trusted, so the topic is not healthy.
                if 0 <= age_seconds <= self._silence_threshold:
                    healthy.append(topic)
                    continue
            silent.append(
                {
                    "topic": topic,
                    "last_event_at": last_event_at,
                    "age_seconds": age_seconds,
                    "threshold_seconds": self._silence_threshold,
                }
            )
        passed = not silent
        self._emit(
            "eventbus.silence.topics",
            {
                "status": "PASS" if passed else "FAIL",
                "silent_topics": silent,
                "healthy_topics": healthy,
                "silence_threshold_seconds": self._silence_threshold,
            },
        )
        return {
            "check": "TopicSilence",
            "passed": passed,
            "silent_topics": silent,
            "healthy_topics": healthy,
        }

    def check_dlq_depth(self) -> Dict[str, Any]:
        """Assert DLQ depth per critical topic is at/below threshold."""
        over: List[Dict[str, Any]] = []
        depths: Dict[str, int] = {}
        for topic in self._topics:
            try:
                depth = self._dlq_depth(topic)
                # Non-integer / negative depth is ambiguous — fail closed.
                if type(depth) is not int or depth < 0:
                    raise ValueError(f"invalid DLQ depth {depth!r}")
            except Exception as exc:
                over.append(
                    {"topic": topic, "reason": f"provider error: {type(exc).__name__}"}
                )
                continue
            depths[topic] = depth
            if depth > self._dlq_threshold:
                over.append(
                    {
                        "topic": topic,
                        "dlq_depth": depth,
                        "threshold": self._dlq_threshold,
                    }
                )
        passed = not over
        self._emit(
            "eventbus.silence.dlq",
            {
                "status": "PASS" if passed else "FAIL",
                "violations": over,
                "depths": depths,
                "dlq_depth_threshold": self._dlq_threshold,
            },
        )
        return {
            "check": "DlqDepth",
            "passed": passed,
            "violations": over,
            "depths": depths,
        }

    def check_silence_marker(self) -> Dict[str, Any]:
        """Assert no [EVENTBUS-SILENCE] emergency-publish markers fired."""
        try:
            count = self._marker_count()
            if type(count) is not int or count < 0:
                raise ValueError(f"invalid marker count {count!r}")
        except Exception as exc:
            count = None
            passed = False
            reason = f"provider error: {type(exc).__name__}"
        else:
            passed = count == 0
            reason = None
        self._emit(
            "eventbus.silence.marker",
            {
                "status": "PASS" if passed else "FAIL",
                "marker": SILENCE_LOG_MARKER,
                "marker_count": count,
                "reason": reason,
            },
        )
        return {
            "check": "SilenceMarker",
            "passed": passed,
            "marker_count": count,
            "reason": reason,
        }

    # ── orchestrator ─────────────────────────────────────────────────────

    def run(
        self,
        *,
        trigger: str = "watchdog-sweep",
        causation_id: Optional[str] = None,
    ) -> EventBusSilenceCheckResult:
        """Run all silence checks and emit a PASS/FAIL diagnostic event.

        Never raises for provider faults (fail-closed => FAIL). Returns the
        aggregate result; a FAIL result also triggers the Teams alert path.
        """
        run_id = str(uuid.uuid4())
        self._correlation_id = run_id
        self._causation_id = causation_id
        self._trigger = trigger
        self._delivery_errors = []
        ts = self._now().isoformat()

        checks = [
            self.check_topic_silence(),
            self.check_dlq_depth(),
            self.check_silence_marker(),
        ]
        failures = [c["check"] for c in checks if not c["passed"]]
        passed = not failures and not self._delivery_errors

        summary = {
            "status": "PASS" if passed else "FAIL",
            "checks": {c["check"]: ("PASS" if c["passed"] else "FAIL") for c in checks},
            "failures": failures,
            "deliveryFailures": list(self._delivery_errors),
            "recommendedAction": (
                "Continue monitoring"
                if passed
                else "Investigate silent topics / DLQ growth / emergency-publish "
                "markers; verify Service Bus and Event Hub reachability"
            ),
        }
        self._emit(
            "eventbus.silence.check",
            {
                "status": summary["status"],
                "run_id": run_id,
                "summary": summary,
            },
        )

        if not passed:
            alert = self._envelope(
                "eventbus.silence.alert",
                {
                    "status": "FAIL",
                    "severity": "CRITICAL",
                    "summary": summary,
                },
            )
            logger.critical(
                "[EVENTBUS-SILENCE-CHECK] FAIL correlationId=%s failures=%s",
                run_id,
                failures,
            )
            try:
                self._notify(alert)
            except Exception as exc:
                summary["alertDeliveryFailure"] = type(exc).__name__
                logger.error(
                    "Teams alert path failed correlationId=%s: %s", run_id, exc
                )

        summary["deliveryFailures"] = list(self._delivery_errors)
        return EventBusSilenceCheckResult(
            run_id=run_id,
            timestamp=ts,
            passed=passed,
            checks=checks,
            summary=summary,
            causation_id=causation_id,
            trigger=trigger,
        )


def run_eventbus_silence_check(
    *,
    emit_event: Callable[[str, Dict[str, Any]], None] = _default_emit,
    notify_failure: Callable[[Dict[str, Any]], Any] = _default_notify,
    get_last_event_at: Callable[[str], Any] = _unavailable,
    get_dlq_depth: Callable[[str], int] = _unavailable,
    get_silence_marker_count: Callable[[], int] = _unavailable,
    critical_topics: Optional[List[str]] = None,
    silence_threshold_seconds: int = DEFAULT_SILENCE_THRESHOLD_SECONDS,
    dlq_depth_threshold: int = DEFAULT_DLQ_DEPTH_THRESHOLD,
    tenant_id: str = "korenet",
    trigger: str = "watchdog-sweep",
    causation_id: Optional[str] = None,
) -> EventBusSilenceCheckResult:
    """Convenience wrapper — missing providers produce FAIL, never readiness."""
    return EventBusSilenceWatchdog(
        get_last_event_at=get_last_event_at,
        get_dlq_depth=get_dlq_depth,
        get_silence_marker_count=get_silence_marker_count,
        emit_event=emit_event,
        notify_failure=notify_failure,
        critical_topics=critical_topics,
        silence_threshold_seconds=silence_threshold_seconds,
        dlq_depth_threshold=dlq_depth_threshold,
        tenant_id=tenant_id,
    ).run(trigger=trigger, causation_id=causation_id)


def _default_dlq_depth(topic: str) -> int:
    """Sum dead-letter counts across a topic's subscriptions via the SB admin API.

    Requires SERVICE_BUS_CONNECTION_STRING and the azure-servicebus management
    SDK. Raises on any failure — callers treat that as fail-closed.
    """
    conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING", "")
    if not conn:
        raise RuntimeError("SERVICE_BUS_CONNECTION_STRING not configured")
    from azure.servicebus.management import ServiceBusAdministrationClient

    total = 0
    with ServiceBusAdministrationClient.from_connection_string(conn) as admin:
        for sub in admin.list_subscriptions(topic):
            props = admin.get_subscription_runtime_properties(topic, sub.name)
            total += getattr(props, "dead_letter_message_count", 0) or 0
    return total


def build_default_silence_check() -> Callable[..., EventBusSilenceCheckResult]:
    """Zero-arg silence checker wired to the process EventBus telemetry.

    Providers:
      * last-publish timestamps from ``event_bus_singleton`` activity tracking
      * ``[EVENTBUS-SILENCE]`` marker count from the same module
      * DLQ depth via the Service Bus administration client (fail-closed when
        unconfigured — a pod that cannot measure DLQ depth reports FAIL)
    """
    from korenet_infrastructure.middleware import event_bus_singleton as _ebs

    return EventBusSilenceWatchdog(
        get_last_event_at=_ebs.get_topic_last_publish_at,
        get_dlq_depth=_default_dlq_depth,
        get_silence_marker_count=_ebs.get_silence_marker_count,
    ).run
