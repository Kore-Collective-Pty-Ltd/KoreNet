"""
KoreAcademy Event Bus Publisher
================================
Self-contained Azure Service Bus REST + SAS publisher for KoreAcademy domain
events. Wraps domain payloads in a structured, correlated envelope and POSTs
them to Service Bus topics over the REST API using a SAS token computed from
the connection string.

Design contract (AGENTS.md):
  - correlationId on every event; structured JSON envelopes.
  - No secrets/PII logged or returned.
  - Heartbeats go to topic ``sentinel-events`` with subject ``agent.heartbeat``.
  - Domain/error/event topics use the ``korenet-*`` namespace.
  - FAIL-OPEN: publish never raises. Failures return a structured result with
    ``published: False`` and a ``reason``.

Importing this module with no Service Bus connection string configured is a
no-op: ``publish_event`` / ``publish_heartbeat`` return
``{"published": False, "reason": "no-connection"}``.

Public API:
  - publish_event(event_type, payload, *, correlation_id=None, topic=None)
  - publish_heartbeat(*, correlation_id=None, status="healthy")
  - eventbus_status()
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

try:  # Guarded -- the module must import even without `requests` installed.
    import requests as _requests
except Exception:  # pragma: no cover - environment without requests
    _requests = None  # type: ignore[assignment]

__all__ = [
    "publish_event",
    "publish_heartbeat",
    "eventbus_status",
    "EVENT_SOURCE",
    "DEFAULT_TOPIC",
    "HEARTBEAT_TOPIC",
    "HEARTBEAT_SUBJECT",
    "AGENT_ID",
    "RECOGNISED_EVENT_TYPES",
]

# --- Constants --------------------------------------------------------------
EVENT_SOURCE = "koreacademy"
DEFAULT_TOPIC = "korenet-academy-events"
HEARTBEAT_TOPIC = "sentinel-events"
HEARTBEAT_SUBJECT = "agent.heartbeat"
AGENT_ID = "mcp-koreacademy"

# Recognised KoreAcademy domain event types. Unrecognised types are still
# published (fail-open posture) but flagged in the returned result.
RECOGNISED_EVENT_TYPES = frozenset(
    {
        "enrollment",
        "exam.passed",
        "exam.failed",
        "credential.issued",
        "credential.anchored",
    }
)

_SAS_TTL_SECONDS = 300
_HTTP_TIMEOUT_SECONDS = 5


# --- Connection string handling ---------------------------------------------
def _connection_string() -> Optional[str]:
    """Resolve the Service Bus connection string from the environment."""
    return os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING") or os.getenv(
        "KORENET_SERVICEBUS_CONNECTION_STRING"
    )


def _parse_connection_string(conn: str) -> Dict[str, str]:
    """Parse a Service Bus connection string into its components."""
    return dict(p.split("=", 1) for p in conn.split(";") if "=" in p)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id(correlation_id: Optional[str]) -> str:
    return correlation_id or uuid.uuid4().hex


# --- SAS token computation --------------------------------------------------
def _build_sas_token(uri: str, sas_name: str, sas_key: str) -> str:
    """Compute a Service Bus SAS token for the given resource URI.

    base64-decoded key -> HMAC-SHA256 over ``url-encoded(uri) + "\\n" + expiry``
    -> base64-encoded signature, assembled into a SharedAccessSignature token.
    """
    expiry = int(time.time()) + _SAS_TTL_SECONDS
    encoded_uri = urllib.parse.quote_plus(uri)
    string_to_sign = f"{encoded_uri}\n{expiry}"
    key_bytes = base64.b64decode(sas_key)
    signature = base64.b64encode(
        hmac.new(key_bytes, string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")
    return (
        "SharedAccessSignature "
        f"sr={encoded_uri}"
        f"&sig={urllib.parse.quote_plus(signature)}"
        f"&se={expiry}"
        f"&skn={sas_name}"
    )


# --- Core publish -----------------------------------------------------------
def _send_to_servicebus(topic: str, envelope: Dict[str, Any]) -> Dict[str, Any]:
    """Fire-and-forget Service Bus REST publish. Never raises (fail-open)."""
    if _requests is None:
        return {"published": False, "topic": topic, "reason": "requests-unavailable"}

    conn = _connection_string()
    if not conn:
        return {"published": False, "topic": topic, "reason": "no-connection"}

    try:
        parts = _parse_connection_string(conn)
        namespace = parts.get("Endpoint", "").replace("sb://", "").rstrip("/")
        sas_name = parts.get("SharedAccessKeyName", "")
        sas_key = parts.get("SharedAccessKey", "")
        if not all([namespace, sas_name, sas_key]):
            return {
                "published": False,
                "topic": topic,
                "reason": "invalid-connection",
            }

        uri = f"https://{namespace}/{topic}/messages"
        token = _build_sas_token(uri, sas_name, sas_key)
        response = _requests.post(
            uri,
            data=json.dumps(envelope),
            headers={
                "Authorization": token,
                "Content-Type": "application/json",
                "BrokerProperties": json.dumps(
                    {"CorrelationId": envelope.get("correlationId")}
                ),
            },
            timeout=_HTTP_TIMEOUT_SECONDS,
        )
        status = getattr(response, "status_code", 0)
        if 200 <= status < 300:
            return {"published": True, "topic": topic, "status": status}
        return {
            "published": False,
            "topic": topic,
            "reason": "http-error",
            "status": status,
        }
    except Exception as exc:  # Never throw -- publishing must not break callers.
        return {
            "published": False,
            "topic": topic,
            "reason": "exception",
            "error": type(exc).__name__,
        }


# --- Public API -------------------------------------------------------------
def publish_event(
    event_type: str,
    payload: Dict[str, Any],
    *,
    correlation_id: Optional[str] = None,
    topic: Optional[str] = None,
) -> Dict[str, Any]:
    """Publish a KoreAcademy domain event to Service Bus.

    Wraps ``payload`` in a structured envelope and POSTs it to ``topic``
    (default ``korenet-academy-events``). Returns a result dict with
    ``published`` (bool), ``topic``, and a ``reason`` when not published.
    Never raises.
    """
    target_topic = topic or DEFAULT_TOPIC
    cid = _correlation_id(correlation_id)
    envelope = {
        "eventType": event_type,
        "source": EVENT_SOURCE,
        "correlationId": cid,
        "timestamp": _now_iso(),
        "payload": payload if isinstance(payload, dict) else {"value": payload},
    }
    result = _send_to_servicebus(target_topic, envelope)
    result.setdefault("topic", target_topic)
    result["correlationId"] = cid
    if event_type not in RECOGNISED_EVENT_TYPES:
        result["unrecognizedEventType"] = True
    return result


def publish_heartbeat(
    *,
    correlation_id: Optional[str] = None,
    status: str = "healthy",
) -> Dict[str, Any]:
    """Publish an ``agent.heartbeat`` envelope to the ``sentinel-events`` topic.

    Returns a result dict with ``published`` (bool), ``topic``, and a ``reason``
    when not published. Never raises.
    """
    cid = _correlation_id(correlation_id)
    agent_id = os.getenv("KORENET_AGENT_ID") or AGENT_ID
    envelope = {
        "agentId": agent_id,
        "subject": HEARTBEAT_SUBJECT,
        "status": status,
        "timestamp": _now_iso(),
        "correlationId": cid,
    }
    result = _send_to_servicebus(HEARTBEAT_TOPIC, envelope)
    result.setdefault("topic", HEARTBEAT_TOPIC)
    result["correlationId"] = cid
    return result


def eventbus_status() -> Dict[str, Any]:
    """Report whether the event bus is configured and its default topic."""
    return {
        "configured": bool(_connection_string()) and _requests is not None,
        "default_topic": DEFAULT_TOPIC,
    }
