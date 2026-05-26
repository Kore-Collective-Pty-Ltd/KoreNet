"""
KoreNet Banking Portal — Azure Event Hub (2-way)
=================================================

Producer side publishes banking events on the
``banking-portal-egress`` event hub; consumer side subscribes to
``banking-portal-ingress`` for inbound corridor/ledger/sentinel events.

Connection string from env ``EVENTHUB_CONNECTION_STRING`` (set in k8s
from the ``EVENTHUB-CONNECTION-STRING`` Key Vault secret).

Endpoints:
  POST /api/events/publish    — publish an event (LICK signed)
  GET  /api/events/recent     — last N events ingested locally
  GET  /api/events/health     — connection probe
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections import deque
from typing import Any, Deque, Dict, List, Optional

from flask import Blueprint, jsonify, request
from sovereign_stack import audit_anchor, enforce_omega_full, sign_envelope

log = logging.getLogger("banking-portal.eventhub")

bp = Blueprint("eventhub", __name__, url_prefix="/api/events")


_CONN_STR = os.environ.get("EVENTHUB_CONNECTION_STRING", "")
_EGRESS_HUB = os.environ.get("EVENTHUB_EGRESS", "banking-portal-egress")
_INGRESS_HUB = os.environ.get("EVENTHUB_INGRESS", "banking-portal-ingress")
_CONSUMER_GROUP = os.environ.get("EVENTHUB_CONSUMER_GROUP", "$Default")
_RECENT_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=200)


# Optional imports — module loads even when azure-eventhub is missing so
# tests can run in environments without Azure SDK installed. At runtime
# the absence of the SDK is reported as ``status: "absent"``.
try:
    from azure.eventhub import EventData, EventHubConsumerClient, EventHubProducerClient

    _AZURE_AVAILABLE = True
except Exception:  # noqa: BLE001
    _AZURE_AVAILABLE = False


class EventHubBridge:
    """Thin wrapper around the Azure SDK with the LICK envelope baked in."""

    def __init__(self) -> None:
        self._producer: Optional[Any] = None
        self._consumer_thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    # ── Producer ─────────────────────────────────────────────────────────

    def _producer_client(self):
        if self._producer is not None:
            return self._producer
        if not (_AZURE_AVAILABLE and _CONN_STR):
            return None
        self._producer = EventHubProducerClient.from_connection_string(
            conn_str=_CONN_STR,
            eventhub_name=_EGRESS_HUB,
        )
        return self._producer

    def publish(
        self,
        event_type: str,
        payload: Dict[str, Any],
        *,
        correlation_id: str = "",
        kore_id: str = "",
    ) -> Dict[str, Any]:
        producer = self._producer_client()
        if producer is None:
            return {
                "status": "absent",
                "reason": "EVENTHUB_CONNECTION_STRING not set or SDK missing",
            }

        envelope = sign_envelope(
            payload, correlation_id=correlation_id, kore_id=kore_id
        )
        body = {
            "event_type": event_type,
            "payload": payload,
            "envelope": envelope,
            "correlation_id": correlation_id or envelope.get("X-Correlation-ID", ""),
            "kore_id": kore_id,
            "ts": time.time(),
        }
        try:
            batch = producer.create_batch()
            batch.add(EventData(json.dumps(body, default=str)))
            producer.send_batch(batch)
        except Exception as exc:  # noqa: BLE001
            log.error("eventhub_publish_failed event_type=%s err=%s", event_type, exc)
            return {"status": "error", "error": str(exc)[:200]}

        audit_anchor.write(
            f"eventhub_publish.{event_type}",
            body,
            correlation_id=correlation_id,
            kore_id=kore_id,
        )
        return {"status": "ok", "hub": _EGRESS_HUB}

    # ── Consumer ─────────────────────────────────────────────────────────

    def _on_event(self, partition_context, event):
        try:
            data = json.loads(event.body_as_str())
        except Exception:  # noqa: BLE001
            data = {"raw": event.body_as_str()[:2000]}
        record = {
            "ts": time.time(),
            "partition": partition_context.partition_id,
            "data": data,
        }
        _RECENT_BUFFER.append(record)
        partition_context.update_checkpoint(event)

    def start_consumer(self) -> None:
        if not (_AZURE_AVAILABLE and _CONN_STR):
            log.info(
                "eventhub consumer not starting — SDK or connection string missing"
            )
            return
        if self._consumer_thread and self._consumer_thread.is_alive():
            return

        def _run():
            client = EventHubConsumerClient.from_connection_string(
                conn_str=_CONN_STR,
                consumer_group=_CONSUMER_GROUP,
                eventhub_name=_INGRESS_HUB,
            )
            try:
                with client:
                    client.receive(on_event=self._on_event, starting_position="-1")
            except Exception as exc:  # noqa: BLE001
                log.error("eventhub_consumer_crashed err=%s", exc)

        t = threading.Thread(target=_run, name="eventhub-consumer", daemon=True)
        t.start()
        self._consumer_thread = t
        log.info(
            "eventhub_consumer_started hub=%s group=%s", _INGRESS_HUB, _CONSUMER_GROUP
        )


bridge = EventHubBridge()


# ── HTTP endpoints ───────────────────────────────────────────────────────


@bp.route("/health", methods=["GET"])
def eh_health():
    return jsonify(
        {
            "azure_sdk": _AZURE_AVAILABLE,
            "conn_string": bool(_CONN_STR),
            "egress_hub": _EGRESS_HUB,
            "ingress_hub": _INGRESS_HUB,
            "consumer_group": _CONSUMER_GROUP,
            "buffered_in": len(_RECENT_BUFFER),
        }
    )


@bp.route("/publish", methods=["POST"])
@enforce_omega_full("LICK")
def eh_publish():
    body = request.get_json(silent=True) or {}
    event_type = body.get("event_type", "")
    payload = body.get("payload", {})
    if not event_type:
        return jsonify({"error": "event_type required"}), 400
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    return jsonify(
        bridge.publish(
            event_type, payload, correlation_id=corr, kore_id=body.get("kore_id", "")
        )
    )


@bp.route("/recent", methods=["GET"])
@enforce_omega_full("LICK")
def eh_recent():
    try:
        limit = min(max(int(request.args.get("limit", 50)), 1), 200)
    except (ValueError, TypeError):
        limit = 50
    items: List[Dict[str, Any]] = list(_RECENT_BUFFER)[-limit:]
    return jsonify({"count": len(items), "items": items})


__all__ = ["bp", "bridge"]
