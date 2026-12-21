"""Live event ingestion — wires the monitor into KoreNet event streams.

The monitor subscribes (peek-lock, read-only) to one or more Service Bus topics
that carry workflow lifecycle events, groups them by ``correlationId`` per
workflow type, and continuously reconciles each open instance against its
expectation rule. Verdict transitions fan out to ``korenet-compliance-errors``
via :class:`ComplianceEventPublisher`.

Two triggers drive reconciliation:
  * arrival of a relevant event (may complete a PASS / expose an out-of-order STALE);
  * a periodic sweep (catches *silence* — a PENDING instance whose deadline has
    passed becomes a GAP even though no further event ever arrives).

The pure grouping / de-duplication logic is fully unit-testable. The async
Service Bus receive loop is a thin, fail-open shell (no financial or state
execution; a bus outage degrades to structured logging).
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .engine import ComplianceEngine, ReconcileResult
from .events import ComplianceEventPublisher
from .models import ControlCheck, ObservedEvent, Verdict

_LOG = logging.getLogger("eventcompliance.consumer")

# Terminal verdicts — once reached, the instance is evicted from the open set to
# bound memory; the last verdict is retained so we never re-fan-out a duplicate.
_TERMINAL = (Verdict.PASS, Verdict.GAP, Verdict.STALE)

_InstanceKey = Tuple[str, str]  # (workflow_type, correlation_id)


def _parse_timestamp(raw: Any) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp; naive values are assumed UTC. None on failure."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str) and raw.strip():
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_stream_event(raw: Any) -> Optional[ObservedEvent]:
    """Parse a Service Bus message body into an :class:`ObservedEvent`.

    Accepts a ``dict`` or a JSON string. Tolerant of the two casing conventions
    seen on the bus (``eventType``/``event_type``, ``correlationId``/
    ``correlation_id``, ``timestampUtc``/``occurred_at``/``timestamp``). Returns
    ``None`` for anything it cannot confidently interpret — the monitor never
    guesses at compliance-relevant data.
    """
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", errors="replace")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return None
    if not isinstance(raw, dict):
        return None

    event_type = raw.get("eventType") or raw.get("event_type")
    correlation_id = raw.get("correlationId") or raw.get("correlation_id")
    ts = raw.get("timestampUtc") or raw.get("occurred_at") or raw.get("timestamp")
    if not event_type or not correlation_id:
        return None
    occurred_at = _parse_timestamp(ts)
    if occurred_at is None:
        return None
    try:
        return ObservedEvent(
            event_type=str(event_type),
            correlation_id=str(correlation_id),
            occurred_at=occurred_at,
        )
    except ValueError:
        return None


def workflow_for_event(event_type: str, engine: ComplianceEngine) -> Optional[str]:
    """Deterministically map an event type to the workflow rule that requires it."""
    for workflow_type, rule in engine.rules.items():
        if event_type in rule.required:
            return workflow_type
    return None


class EventAccumulator:
    """Groups observed events by (workflow, correlationId) and de-duplicates fan-out.

    Pure and deterministic — no I/O. Retains only the earliest occurrence per event
    type (matching the engine's earliest-wins semantics) and the last published
    verdict per instance so a stable state is never re-emitted.
    """

    def __init__(self) -> None:
        self._events: Dict[_InstanceKey, Dict[str, ObservedEvent]] = {}
        self._last_verdict: Dict[_InstanceKey, Verdict] = {}

    def add(self, engine: ComplianceEngine, event: ObservedEvent) -> Optional[str]:
        """Record a relevant event; returns the matched workflow type (or None)."""
        workflow_type = workflow_for_event(event.event_type, engine)
        if workflow_type is None:
            return None
        key = (workflow_type, event.correlation_id)
        # Instance already reached a terminal verdict — closed; ignore late events
        # (do not re-open) but acknowledge the type still matched a rule.
        if self._last_verdict.get(key) in _TERMINAL:
            return workflow_type
        bucket = self._events.setdefault(key, {})
        prev = bucket.get(event.event_type)
        if prev is None or event.occurred_at < prev.occurred_at:
            bucket[event.event_type] = event
        return workflow_type

    def reconcile_instance(
        self,
        engine: ComplianceEngine,
        workflow_type: str,
        correlation_id: str,
        now: Optional[datetime] = None,
    ) -> Optional[ReconcileResult]:
        """Reconcile one instance; return the result ONLY if the verdict changed."""
        key = (workflow_type, correlation_id)
        bucket = self._events.get(key)
        if not bucket:
            return None
        result = engine.reconcile(workflow_type, list(bucket.values()), now)
        verdict = result.check.verdict
        if self._last_verdict.get(key) == verdict:
            return None  # no transition — suppress duplicate fan-out
        self._last_verdict[key] = verdict
        if verdict in _TERMINAL:
            # bound memory: drop buffered events but keep the verdict for de-dup
            self._events.pop(key, None)
        return result

    def open_instances(self) -> List[_InstanceKey]:
        """Instances still awaiting completion (candidates for the silence sweep)."""
        return list(self._events.keys())

    def last_verdict(
        self, workflow_type: str, correlation_id: str
    ) -> Optional[Verdict]:
        return self._last_verdict.get((workflow_type, correlation_id))


class StreamConsumer:
    """Async, peek-lock Service Bus consumer feeding the reconciliation engine.

    Read-only / shadow-mode: it never acknowledges anything back onto a
    financial path. Messages are completed after processing (or abandoned on a
    transient failure so the broker can redeliver). Fail-open: a bus/transport
    error is logged and the loop continues.
    """

    def __init__(
        self,
        engine: ComplianceEngine,
        publisher: ComplianceEventPublisher,
        service_bus_fqdn: str,
        input_topics: List[str],
        subscription: str,
        *,
        sweep_interval_seconds: int = 60,
        on_check: Optional[Callable[[ControlCheck], None]] = None,
        accumulator: Optional[EventAccumulator] = None,
    ) -> None:
        self._engine = engine
        self._publisher = publisher
        self._fqdn = service_bus_fqdn
        self._topics = [t for t in input_topics if t]
        self._subscription = subscription
        self._sweep_interval = max(5, int(sweep_interval_seconds))
        self._on_check = on_check
        self._acc = accumulator or EventAccumulator()
        self._stop = asyncio.Event()

    @property
    def accumulator(self) -> EventAccumulator:
        return self._acc

    def _emit(self, result: Optional[ReconcileResult]) -> None:
        if result is None:
            return
        if self._on_check is not None:
            self._on_check(result.check)
        # Fan out PASS + control-gap transitions; PENDING never fans out.
        if result.check.verdict in (Verdict.PASS, Verdict.GAP, Verdict.STALE):
            self._publisher.publish(result.check)

    def ingest(
        self, raw: Any, now: Optional[datetime] = None
    ) -> Optional[ReconcileResult]:
        """Parse + accumulate + reconcile a single raw message. Testable core."""
        event = parse_stream_event(raw)
        if event is None:
            return None
        workflow_type = self._acc.add(self._engine, event)
        if workflow_type is None:
            return None
        result = self._acc.reconcile_instance(
            self._engine, workflow_type, event.correlation_id, now
        )
        self._emit(result)
        return result

    def sweep(self, now: Optional[datetime] = None) -> int:
        """Re-reconcile open instances (silence detection). Returns fan-out count."""
        now = now or datetime.now(timezone.utc)
        emitted = 0
        for workflow_type, correlation_id in self._acc.open_instances():
            result = self._acc.reconcile_instance(
                self._engine, workflow_type, correlation_id, now
            )
            if result is not None:
                self._emit(result)
                emitted += 1
        return emitted

    def stop(self) -> None:
        self._stop.set()

    async def run(self) -> None:  # pragma: no cover - requires live Azure Service Bus
        if not self._fqdn or not self._topics:
            _LOG.info(
                json.dumps(
                    {
                        "source": "event-compliance-monitor",
                        "severity": "INFO",
                        "message": "consumer disabled (no bus fqdn or input topics)",
                    }
                )
            )
            return

        from azure.identity.aio import DefaultAzureCredential
        from azure.servicebus.aio import ServiceBusClient

        credential = DefaultAzureCredential()
        try:
            async with ServiceBusClient(self._fqdn, credential) as client:
                sweeper = asyncio.create_task(self._sweep_loop())
                try:
                    await asyncio.gather(
                        *[self._consume_topic(client, t) for t in self._topics]
                    )
                finally:
                    sweeper.cancel()
        finally:
            await credential.close()

    async def _sweep_loop(self) -> None:  # pragma: no cover - timing loop
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._sweep_interval)
            except asyncio.TimeoutError:
                pass
            if self._stop.is_set():
                return
            try:
                self.sweep()
            except Exception as exc:  # fail-open
                _LOG.error(
                    json.dumps(
                        {
                            "source": "event-compliance-monitor",
                            "severity": "HIGH",
                            "topic": "korenet-infrastructure-errors",
                            "error": {
                                "code": "COMPLIANCE_SWEEP_FAILED",
                                "message": str(exc),
                            },
                        }
                    )
                )

    async def _consume_topic(self, client: Any, topic: str) -> None:  # pragma: no cover
        receiver = client.get_subscription_receiver(
            topic_name=topic, subscription_name=self._subscription, max_wait_time=5
        )
        async with receiver:
            while not self._stop.is_set():
                messages = await receiver.receive_messages(
                    max_message_count=32, max_wait_time=5
                )
                for msg in messages:
                    try:
                        self.ingest(str(msg))
                        await receiver.complete_message(msg)
                    except Exception as exc:  # fail-open: redeliver
                        _LOG.error(
                            json.dumps(
                                {
                                    "source": "event-compliance-monitor",
                                    "severity": "HIGH",
                                    "topic": "korenet-infrastructure-errors",
                                    "error": {
                                        "code": "COMPLIANCE_INGEST_FAILED",
                                        "message": str(exc),
                                    },
                                }
                            )
                        )
                        await receiver.abandon_message(msg)
