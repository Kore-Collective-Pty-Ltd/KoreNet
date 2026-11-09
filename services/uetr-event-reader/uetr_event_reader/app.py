"""uetr-event-reader — reads ULL's ``uetr-events`` on a dedicated subscription.

Bodies are decrypted by ``EventBusConnector`` (KoreNet.Messaging format, key from
``MESSAGING_ENCRYPTION_KEY``). Observing an event proves Service Bus delivery
only; it is never evidence of settlement, beneficiary credit, liquidity or
payment finality.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Callable, Dict, Optional

from fastapi import FastAPI
from fastapi.responses import JSONResponse

try:
    from korenet_infrastructure.middleware.event_bus_connector import EventBusConnector
except ImportError:  # container image ships the connector as a top-level module
    from event_bus_connector import EventBusConnector  # type: ignore

TOPIC = "uetr-events"
DEFAULT_SUBSCRIPTION = "uetr-event-reader"
DISCLAIMER = (
    "Service Bus delivery observed only; not evidence of settlement, "
    "beneficiary credit, liquidity or payment finality."
)
_DEDUPE_WINDOW = 10_000

logger = logging.getLogger("uetr_event_reader")


def _first(payload: Dict[str, Any], *keys: str) -> Optional[Any]:
    for key in keys:
        value = payload.get(key)
        if value not in (None, ""):
            return value
    return None


class UetrEventObserver:
    """Records delivered UETR events; idempotent on EventId."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seen: "OrderedDict[str, None]" = OrderedDict()
        self.received = 0
        self.duplicates = 0
        self.by_type: Dict[str, int] = {}
        self.last: Optional[Dict[str, Any]] = None

    def record(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        observation = {
            "event": "uetr.event.observed",
            "eventId": _first(payload, "EventId", "eventId", "Id", "id"),
            "eventType": str(
                _first(payload, "EventType", "eventType", "Type", "type") or "unknown"
            ),
            "uetr": _first(payload, "Uetr", "uetr", "UETR"),
            "correlationId": _first(
                payload, "CorrelationId", "correlationId", "correlation_id"
            ),
            "observedAt": datetime.now(timezone.utc).isoformat(),
            "finality": "NOT_ASSESSED",
            "disclaimer": DISCLAIMER,
        }
        event_id = observation["eventId"]
        with self._lock:
            if event_id is not None and str(event_id) in self._seen:
                self.duplicates += 1
                observation["duplicate"] = True
                logger.info(json.dumps(observation))
                return observation
            if event_id is not None:
                self._seen[str(event_id)] = None
                if len(self._seen) > _DEDUPE_WINDOW:
                    self._seen.popitem(last=False)
            self.received += 1
            self.by_type[observation["eventType"]] = (
                self.by_type.get(observation["eventType"], 0) + 1
            )
            self.last = observation
        logger.info(json.dumps(observation))
        return observation

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "received": self.received,
                "duplicates": self.duplicates,
                "byType": dict(self.by_type),
                "last": self.last,
            }


class UetrEventReader:
    """Starts one receiver on ``uetr-events``; fails closed without the key."""

    def __init__(
        self,
        observer: UetrEventObserver,
        connector_factory: Callable[[], Any] = EventBusConnector,
    ) -> None:
        self.observer = observer
        self._factory = connector_factory
        self.connector: Optional[Any] = None
        self.subscription = os.environ.get(
            "UETR_READER_SUBSCRIPTION", DEFAULT_SUBSCRIPTION
        )
        self.state = "NOT_STARTED"

    def start(self) -> str:
        if not os.environ.get("MESSAGING_ENCRYPTION_KEY"):
            self.state = "MISSING_MESSAGING_ENCRYPTION_KEY"
            logger.error(
                "uetr-event-reader not started: MESSAGING_ENCRYPTION_KEY unset "
                "(encrypted bodies would be dead-lettered)"
            )
            return self.state
        self.connector = self._factory()
        ok = self.connector.subscribe(TOPIC, self.subscription, self.observer.record)
        self.state = "RECEIVING" if ok else "SUBSCRIBE_FAILED"
        return self.state

    def receiver_alive(self) -> bool:
        if self.connector is None:
            return False
        receivers = self.connector.get_status().get("active_receivers", {})
        return bool(receivers.get(f"{TOPIC}/{self.subscription}"))

    def ready(self) -> bool:
        return self.state == "RECEIVING" and self.receiver_alive()


def create_app(reader: Optional[UetrEventReader] = None) -> FastAPI:
    reader = reader or UetrEventReader(UetrEventObserver())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        reader.start()
        yield

    app = FastAPI(title="uetr-event-reader", lifespan=lifespan)

    @app.get("/health")
    def health() -> Dict[str, str]:
        return {"status": "alive"}

    @app.get("/readyz")
    def readyz() -> JSONResponse:
        ready = reader.ready()
        return JSONResponse(
            status_code=200 if ready else 503,
            content={"ready": ready, "state": reader.state},
        )

    @app.get("/status")
    def status() -> Dict[str, Any]:
        return {
            "topic": TOPIC,
            "subscription": reader.subscription,
            "state": reader.state,
            "receiverAlive": reader.receiver_alive(),
            "observed": reader.observer.snapshot(),
            "disclaimer": DISCLAIMER,
        }

    return app


logging.basicConfig(level=logging.INFO)
app = create_app()
