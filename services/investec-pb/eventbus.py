"""Service Bus error routing for the Investec PB integration.

Per KoreNet doctrine, every caught error is logged as structured JSON AND
published to the mapped Service Bus topic (``korenet-infrastructure-errors``)
with correlationId + severity. Publishing is best-effort and fail-safe: it
NEVER raises into the request path. Auth uses Microsoft Entra Workload Identity
(``DefaultAzureCredential``); the namespace comes from
``SERVICE_BUS_NAMESPACE_FQDN``. When the namespace is unset or the Azure SDK is
unavailable, this degrades to log-only (the structured log line still carries
the full error), so local/dev runs work without Service Bus.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

ERROR_TOPIC = "korenet-infrastructure-errors"
_NAMESPACE = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip()

# Optional dependencies — the service runs (log-only) without them.
try:  # pragma: no cover - import guard
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    _SDK_AVAILABLE = True
except Exception:  # pragma: no cover - import guard
    _SDK_AVAILABLE = False

_client: Optional[Any] = None


def enabled() -> bool:
    """True when error events can actually be published to Service Bus."""
    return bool(_NAMESPACE) and _SDK_AVAILABLE


def _get_client() -> Optional[Any]:
    global _client
    if not enabled():
        return None
    if _client is None:  # pragma: no cover - requires live Azure
        _client = ServiceBusClient(_NAMESPACE, DefaultAzureCredential())
    return _client


def publish_error(
    correlation_id: str,
    error_code: str,
    message: str,
    *,
    severity: str = "HIGH",
    context: Optional[Dict[str, Any]] = None,
) -> bool:
    """Publish an error event to ``korenet-infrastructure-errors``.

    Returns True if published, False if degraded to log-only. Never raises.
    """
    import json

    try:
        client = _get_client()
        if client is None:
            return False
        body = {
            "correlationId": correlation_id,
            "severity": severity,
            "source": "investec-pb",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": {
                "code": error_code,
                "message": message,
                "category": "infrastructure",
            },
            "context": context or {},
        }
        with client.get_topic_sender(ERROR_TOPIC) as sender:  # pragma: no cover
            msg = ServiceBusMessage(
                json.dumps(body),
                content_type="application/json",
                correlation_id=correlation_id,
                application_properties={
                    "severity": severity,
                    "source": "investec-pb",
                    "errorCode": error_code,
                },
            )
            sender.send_messages(msg)
        return True
    except Exception:  # fail-safe: never break the caller
        return False
