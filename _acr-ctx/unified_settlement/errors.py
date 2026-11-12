"""Error taxonomy and routing for the unified settlement engine.

Every failure produces a structured error event carrying the fields required
by the spec's errorHandling.requiredErrorFields, routed to the correct
Service Bus topic and Teams channel by category. Sensitive data
(account numbers, keys, documents) is never included.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

# category -> (eventbus topic key, teams channel key)
CATEGORY_ROUTES = {
    "PAYMENT": ("PAYMENT", "PAYMENT"),
    "SETTLEMENT": ("SETTLEMENT", "SETTLEMENT"),
    "COMPLIANCE": ("COMPLIANCE", "COMPLIANCE"),
    "INFRASTRUCTURE": ("INFRASTRUCTURE", "INFRASTRUCTURE"),
    "VAULT": ("VAULT", "VAULT"),
    "VALIDATION": ("VALIDATION", None),  # validation has no dedicated Teams channel
}

SEVERITY_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


class SettlementBlocked(Exception):
    """Raised when a blocking rule fires. Carries the rule + error event."""

    def __init__(self, rule: str, error_code: str, message: str, *,
                 category: str = "VALIDATION", severity: str = "HIGH",
                 retryable: bool = False, review: bool = True,
                 correlation_id: str = "", payment_id: str = ""):
        super().__init__(message)
        self.rule = rule
        self.error_code = error_code
        self.category = category
        self.severity = severity
        self.retryable = retryable
        self.review = review
        self.correlation_id = correlation_id
        self.payment_id = payment_id


@dataclass
class ErrorEvent:
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = "SETTLEMENT_ERROR"
    correlation_id: str = ""
    payment_id: str = ""
    error_code: str = ""
    category: str = "VALIDATION"
    severity: str = "HIGH"
    retryable: bool = False
    occurred_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    secure_case_reference: str = field(default_factory=lambda: f"CASE-{uuid.uuid4().hex[:12].upper()}")
    rule: str = ""
    message: str = ""
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "eventId": self.event_id,
            "eventType": self.event_type,
            "correlationId": self.correlation_id,
            "paymentId": self.payment_id,
            "errorCode": self.error_code,
            "category": self.category,
            "severity": self.severity,
            "retryable": self.retryable,
            "occurredAt": self.occurred_at,
            "secureCaseReference": self.secure_case_reference,
            "rule": self.rule,
            "message": self.message,
            "detail": self.detail,
        }


class ErrorRouter:
    """Routes error events to the EventBus topic and Teams channel for the
    event's category. Emitters are injected; failures to emit are themselves
    recorded (never silently dropped)."""

    def __init__(self, spec_error_handling: Dict[str, Any],
                 event_bus: Optional[Callable[[str, Dict[str, Any]], None]] = None,
                 teams: Optional[Callable[[str, Dict[str, Any]], None]] = None):
        eh = spec_error_handling or {}
        self._topics = (eh.get("eventBus", {}) or {}).get("topics", {}) or {}
        self._channels = (eh.get("teams", {}) or {}).get("channels", {}) or {}
        self._sensitive = set((eh.get("teams", {}) or {}).get("prohibitedEventData", []) or [])
        self._event_bus = event_bus
        self._teams = teams
        self.emitted: List[ErrorEvent] = []
        self.emit_failures: List[str] = []

    def emit(self, exc: SettlementBlocked, *, correlation_id: str = "",
             payment_id: str = "") -> ErrorEvent:
        event = ErrorEvent(
            correlation_id=correlation_id or exc.correlation_id,
            payment_id=payment_id or exc.payment_id,
            error_code=exc.error_code,
            category=exc.category,
            severity=exc.severity,
            retryable=exc.retryable,
            rule=exc.rule,
            message=str(exc),
        )
        self.emitted.append(event)
        topic_key, channel_key = CATEGORY_ROUTES.get(event.category, ("INFRASTRUCTURE", "INFRASTRUCTURE"))
        topic = self._topics.get(topic_key, f"korenet-{topic_key.lower()}-errors")
        payload = event.to_dict()
        if self._event_bus is not None:
            try:
                self._event_bus(topic, payload)
            except Exception as bus_exc:  # noqa: BLE001 - emit failures must surface
                self.emit_failures.append(f"eventbus:{bus_exc}")
        if channel_key and self._teams is not None:
            try:
                self._teams(self._channels.get(channel_key, channel_key), payload)
            except Exception as teams_exc:  # noqa: BLE001
                self.emit_failures.append(f"teams:{teams_exc}")
        return event

    @staticmethod
    def scrub(detail: Dict[str, Any], prohibited: Optional[set] = None) -> Dict[str, Any]:
        """Remove prohibited sensitive keys before an event leaves the engine."""
        banned = prohibited or set()
        banned_norm = {b.lower() for b in banned}
        out: Dict[str, Any] = {}
        for k, v in (detail or {}).items():
            if str(k).lower() in banned_norm:
                continue
            out[k] = v
        return out
