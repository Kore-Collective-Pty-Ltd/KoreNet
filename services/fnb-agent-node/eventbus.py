"""Azure Service Bus transport for the FNB Agent.Node.

Service Bus is the asynchronous backbone: the node never calls the ledger-sync
worker, the reconciliation worker or Sentinel directly. It publishes a canonical
event and the bus fans it out. Synchronous HTTP is retained only for health,
readiness, handshake and query — operations where the caller genuinely needs an
immediate answer.

Reliability properties implemented here:
  * ``message_id`` is set to the deterministic idempotency key so a redelivery is
    identifiable and traceable. Note that the ``ledger-events`` topic has
    ``requiresDuplicateDetection=false``, and that flag can only be set at topic
    creation — so the broker does NOT collapse duplicates for us. Deduplication
    is guaranteed instead by two database constraints: the UNIQUE
    ``idempotency_key`` on ``railsync.bank_shadow_ledger`` and the partial unique
    index ``bank_ledger_sync_single_posting_uq``. That is the stronger guarantee
    anyway, since it survives broker reconfiguration and replay.
  * ``correlation_id`` / ``causation_id`` propagate for end-to-end tracing.
  * Publication failures raise to the caller. A shadow-ledger row that could not
    be published must stay unpublished and be retried — silently dropping it
    would leave a bank event with no downstream path and no alert.
  * Error events degrade to log-only, and only error events, because failing to
    publish an error must not mask the original error.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional, Tuple

import schemas

_SDK_AVAILABLE = True
try:  # pragma: no cover - import guard
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage
except Exception:  # pragma: no cover - import guard
    _SDK_AVAILABLE = False


def service_bus_credential() -> Any:
    """Workload-identity pods also inherit AZURE_CLIENT_SECRET from
    korenet-secrets; EnvironmentCredential would pair it with the managed
    identity's client id (AADSTS7000232), so skip it when federated."""
    return DefaultAzureCredential(
        exclude_environment_credential=bool(
            os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
        )
    )


try:  # pragma: no cover - import guard
    from config import BANK_ID as _SOURCE_BANK_ID

    SOURCE = f"{_SOURCE_BANK_ID.lower().replace('_', '-')}-agent-node"
except Exception:  # pragma: no cover - config never fails to define BANK_ID
    SOURCE = "bank-agent-node"
SOURCE = os.environ.get("KORENET_EVENT_SOURCE", "").strip() or SOURCE


class PublishError(RuntimeError):
    """The event could not be placed on the bus. Surfaced, never swallowed."""


def _log(record: Mapping[str, Any]) -> None:
    sys.stdout.write(json.dumps(dict(record), default=str) + "\n")
    sys.stdout.flush()


class EventPublisher:
    """Thin, lazily-connected Service Bus publisher."""

    def __init__(self, namespace_fqdn: str = "", *, source: str = SOURCE) -> None:
        self._namespace = (
            namespace_fqdn or os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "")
        ).strip()
        self._source = source
        self._client: Optional[Any] = None

    # ------------------------------------------------------------- capability
    @staticmethod
    def sdk_available() -> bool:
        return _SDK_AVAILABLE

    def enabled(self) -> bool:
        return bool(self._namespace) and _SDK_AVAILABLE

    def verify(self) -> Tuple[bool, str]:
        """Prove we can actually reach the namespace, without sending anything.

        Opening a sender materialises the AMQP link and exercises the Workload
        Identity token exchange, so a credential or RBAC problem surfaces here
        instead of at the first real event.
        """
        if not self.enabled():
            return False, "Service Bus not configured"
        try:
            client = self._get_client()
            with client.get_topic_sender(schemas.TOPIC_FLEET):
                pass
            return (
                True,
                f"AMQP link established to {self._namespace}/{schemas.TOPIC_FLEET}",
            )
        except Exception as exc:  # noqa: BLE001 - reported, not raised
            return False, f"Service Bus unreachable: {type(exc).__name__}: {exc}"

    def _get_client(self) -> Any:
        if self._client is None:  # pragma: no cover - requires live Azure
            self._client = ServiceBusClient(self._namespace, service_bus_credential())
        return self._client

    # -------------------------------------------------------------- publishing
    def publish(
        self,
        event: Mapping[str, Any],
        *,
        message_id: Optional[str] = None,
        time_to_live_s: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Publish a canonical event to its mapped topic.

        ``message_id`` should be the deterministic idempotency key for ledger
        events so a redelivery is traceable. It is NOT relied on for correctness
        — see the module docstring: deduplication is enforced in the database.
        """
        schemas.verify_event(event)
        topic = schemas.topic_for(event["eventType"])
        envelope = {
            "topic": topic,
            "eventId": event["eventId"],
            "eventType": event["eventType"],
            "correlationId": event["correlationId"],
            "messageId": message_id or event["eventId"],
        }

        if not self.enabled():
            _log(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "source": self._source,
                    "severity": "MEDIUM",
                    "message": "Service Bus unavailable; event not published",
                    "correlationId": event["correlationId"],
                    "data": envelope,
                }
            )
            raise PublishError(
                f"Service Bus not configured; {event['eventType']} could not be published"
            )

        try:
            client = self._get_client()
            with client.get_topic_sender(
                topic
            ) as sender:  # pragma: no cover - live Azure
                message = ServiceBusMessage(
                    json.dumps(event, default=str),
                    content_type="application/json",
                    subject=event["eventType"],
                    message_id=envelope["messageId"],
                    correlation_id=event["correlationId"],
                    application_properties={
                        "eventType": event["eventType"],
                        "schemaVersion": event["schemaVersion"],
                        "bankId": event["bankId"],
                        "nodeId": event["nodeId"],
                        "environment": event["environment"],
                        "producer": event["producer"],
                        "causationId": event.get("causationId") or "",
                        "payloadHash": event["payloadHash"],
                    },
                )
                if time_to_live_s:
                    from datetime import timedelta

                    message.time_to_live = timedelta(seconds=time_to_live_s)
                sender.send_messages(message)
        except Exception as exc:  # noqa: BLE001
            _log(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "source": self._source,
                    "severity": "HIGH",
                    "message": "Service Bus publish failed",
                    "correlationId": event["correlationId"],
                    "data": {**envelope, "error": f"{type(exc).__name__}: {exc}"},
                }
            )
            raise PublishError(
                f"publish to {topic} failed: {type(exc).__name__}: {exc}"
            ) from exc

        _log(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": self._source,
                "severity": "INFO",
                "message": "event published",
                "correlationId": event["correlationId"],
                "data": envelope,
            }
        )
        return envelope

    def publish_error(
        self,
        *,
        correlation_id: str,
        error_code: str,
        message: str,
        category: str = "infrastructure",
        severity: str = "HIGH",
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Route an error to its mapped topic. Best-effort by design.

        This is the one publish path that must not raise: it is called from
        exception handlers, and an exception thrown while reporting an exception
        destroys the original diagnosis.
        """
        topic = {
            "payment": schemas.TOPIC_PAYMENT_ERRORS,
            "settlement": schemas.TOPIC_SETTLEMENT_ERRORS,
            "infrastructure": schemas.TOPIC_INFRA_ERRORS,
        }.get(category, schemas.TOPIC_INFRA_ERRORS)

        body = {
            "correlationId": correlation_id,
            "severity": severity,
            "topic": topic,
            "source": self._source,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": {"code": error_code, "message": message, "category": category},
            "context": context or {},
        }
        _log({**body, "message": message})

        if not self.enabled():
            return False
        try:  # pragma: no cover - live Azure
            client = self._get_client()
            with client.get_topic_sender(topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(body, default=str),
                        content_type="application/json",
                        subject=error_code,
                        correlation_id=correlation_id,
                    )
                )
            return True
        except Exception:  # noqa: BLE001 - never raise from the error path
            return False

    def close(self) -> None:  # pragma: no cover - lifecycle
        if self._client is not None:
            try:
                self._client.close()
            finally:
                self._client = None
