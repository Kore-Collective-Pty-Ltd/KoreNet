"""Enhancement #26 — Event-Driven Liquidity & Settlement Telemetry.

Emits structured JSON events for every meaningful transition (inbound, clearing,
settlement, payroll, sweep, liquidity-sync, reconciliation, errors). Events are
always logged (structured) and, when a sink is wired, forwarded to the KoreNet
Service Bus error bus for the error-category events — matching the platform rule
"never silence errors; every caught error MUST be logged + published".

The emitter never raises on a telemetry sink failure (telemetry must not break
the payment path) but it *does* log the sink failure at ERROR level.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.TreasuryClearing.Telemetry")

# Category -> Service Bus topic (copilot-instructions.md §7).
_ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}

Sink = Callable[[Dict[str, Any]], None]


@dataclass
class TreasuryEvent:
    event_type: str
    correlation_id: str
    payload: Dict[str, Any] = field(default_factory=dict)
    severity: str = "INFO"
    category: str = "settlement"
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    source: str = "treasury-clearing-core"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "eventId": self.event_id,
            "eventType": self.event_type,
            "correlationId": self.correlation_id,
            "severity": self.severity,
            "category": self.category,
            "timestamp": self.timestamp,
            "source": self.source,
            "topic": _ERROR_TOPICS.get(self.category),
            "payload": self.payload,
        }


class TelemetryEmitter:
    """Structured event emitter with an in-memory ring buffer + optional sinks."""

    def __init__(self, *, buffer_size: int = 2048, error_sink: Optional[Sink] = None) -> None:
        self._lock = threading.RLock()
        self._buffer: List[TreasuryEvent] = []
        self._buffer_size = buffer_size
        self._sinks: List[Sink] = []
        if error_sink is not None:
            self._sinks.append(error_sink)

    def add_sink(self, sink: Sink) -> None:
        with self._lock:
            self._sinks.append(sink)

    def emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        severity: str = "INFO",
        category: str = "settlement",
    ) -> TreasuryEvent:
        event = TreasuryEvent(
            event_type=event_type,
            correlation_id=correlation_id,
            payload=payload or {},
            severity=severity,
            category=category,
        )
        record = event.to_dict()
        log_line = json.dumps(record, default=str, sort_keys=True)
        if severity in ("ERROR", "CRITICAL", "HIGH"):
            logger.error(log_line)
        elif severity in ("WARN", "WARNING", "MEDIUM"):
            logger.warning(log_line)
        else:
            logger.info(log_line)

        with self._lock:
            self._buffer.append(event)
            if len(self._buffer) > self._buffer_size:
                self._buffer = self._buffer[-self._buffer_size :]
            sinks = list(self._sinks)

        for sink in sinks:
            try:
                sink(record)
            except Exception as exc:  # telemetry must never break the payment path
                logger.error(
                    "telemetry sink failed for event %s: %s", event.event_id, exc
                )
        return event

    def emit_error(
        self,
        event_type: str,
        *,
        correlation_id: str,
        code: str,
        message: str,
        category: str = "settlement",
        severity: str = "HIGH",
        payload: Optional[Dict[str, Any]] = None,
    ) -> TreasuryEvent:
        body = {"error": {"code": code, "message": message}}
        if payload:
            body.update(payload)
        return self.emit(
            event_type,
            correlation_id=correlation_id,
            payload=body,
            severity=severity,
            category=category,
        )

    def recent(self, limit: int = 100, event_type: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            events = list(self._buffer)
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        return [e.to_dict() for e in events[-limit:]]


def build_error_bus_sink() -> Optional[Sink]:
    """Wire the repo's Azure Service Bus error bus as a telemetry sink, if present.

    Returns ``None`` if the error bus module is unavailable so the emitter simply
    runs in log-only mode (dev). This keeps the core importable without Azure deps.
    """
    try:
        from korenet_infrastructure.services import error_event_bus  # type: ignore
    except Exception:  # pragma: no cover - optional dependency
        return None

    publish = getattr(error_event_bus, "publish_error", None) or getattr(
        error_event_bus, "publish", None
    )
    if not callable(publish):  # pragma: no cover - defensive
        return None

    def _sink(record: Dict[str, Any]) -> None:
        # Only forward error-category events to the bus.
        if record.get("severity") in ("ERROR", "CRITICAL", "HIGH"):
            publish(record)  # type: ignore[misc]

    return _sink
