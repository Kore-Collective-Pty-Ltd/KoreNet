from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
import json
import logging

logger = logging.getLogger(__name__)

ERROR_TOPIC_BY_CATEGORY = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
    "auth": "korenet-vault-errors",
}


@dataclass(frozen=True)
class EventEnvelope:
    correlationId: str
    runbookId: str
    stage: str
    status: str
    payload: Dict[str, Any]
    topic: Optional[str] = None
    timestampUtc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correlationId": self.correlationId,
            "runbookId": self.runbookId,
            "stage": self.stage,
            "status": self.status,
            "timestampUtc": self.timestampUtc,
            "payload": self.payload,
        }


class EventBus:
    def __init__(self) -> None:
        self._subscribers: Dict[str, List[Callable[[Dict[str, Any]], None]]] = {}
        self._events: Dict[str, List[Dict[str, Any]]] = {}

    def subscribe(self, topic: str, handler: Callable[[Dict[str, Any]], None]) -> None:
        self._subscribers.setdefault(topic, []).append(handler)

    def publish(self, topic: str, event: Dict[str, Any] | EventEnvelope) -> Dict[str, Any]:
        payload = event.to_dict() if isinstance(event, EventEnvelope) else dict(event)
        self._validate_event(payload)

        self._events.setdefault(topic, []).append(payload)
        for handler in self._subscribers.get(topic, []):
            try:
                handler(payload)
            except Exception as exc:  # pragma: no cover
                logger.exception("EventBus subscriber failure topic=%s error=%s", topic, exc)

        return {"topic": topic, "accepted": True, "event": payload}

    def publish_error(
        self,
        category: str,
        *,
        correlation_id: str,
        source: str,
        code: str,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        severity: str = "MEDIUM",
    ) -> Dict[str, Any]:
        topic = ERROR_TOPIC_BY_CATEGORY.get(category, "korenet-infrastructure-errors")
        event = {
            "correlationId": correlation_id,
            "severity": severity,
            "topic": topic,
            "source": source,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error": {
                "code": code,
                "message": message,
                "category": category,
            },
            "context": context or {},
        }
        self._events.setdefault(topic, []).append(event)
        return {"topic": topic, "accepted": True, "event": event}

    def get_events(self, topic: str) -> List[Dict[str, Any]]:
        return list(self._events.get(topic, []))

    def dump_json(self, topic: str) -> str:
        return json.dumps(self.get_events(topic), indent=2, sort_keys=True)

    @staticmethod
    def _validate_event(event: Dict[str, Any]) -> None:
        required = ["correlationId", "runbookId", "stage", "status", "timestampUtc", "payload"]
        missing = [k for k in required if k not in event]
        if missing:
            raise ValueError(f"EventBus event missing required fields: {missing}")

        if not str(event["correlationId"]).strip():
            raise ValueError("EventBus event requires non-empty correlationId")
