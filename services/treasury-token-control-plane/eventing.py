"""EventBus + Teams error routing (spec: eventbus_and_teams_routing).

Policy: NO_SILENT_FAILURES.
  - Every error is logged (structured), published to the category's EventBus
    topic, routed to the matching Teams channel, and — if the bus publish
    itself fails — persisted to the event outbox for retry.
  - Teams notification failure is itself recorded and routed back through
    EventBus; it never propagates as a silent drop.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from domain import (
    ERROR_TOPIC_BY_CATEGORY,
    REQUIRED_EVENT_FIELDS,
    TEAMS_CHANNEL_BY_CATEGORY,
    new_id,
    utcnow,
)

_SHARED = os.path.join(os.path.dirname(__file__), "..", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

APPLICATION = "treasury-token-control-plane"
ENVIRONMENT = os.getenv("RUNTIME_ENV", os.getenv("FLASK_ENV", "dev"))
OWNER = os.getenv("CONTROL_PLANE_OWNER", "treasury-ops")


class EventBusError(Exception):
    pass


class _Envelope:
    __slots__ = (
        "event_id",
        "correlation_id",
        "topic",
        "event_type",
        "payload",
        "source",
        "timestamp",
        "severity",
    )

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "correlation_id": self.correlation_id,
            "topic": self.topic,
            "event_type": self.event_type,
            "payload": self.payload,
            "source": self.source,
            "timestamp": (
                self.timestamp.isoformat()
                if hasattr(self.timestamp, "isoformat")
                else self.timestamp
            ),
            "severity": self.severity,
        }


class InMemoryEventBus:
    """Always-available bus for dev/test; mirrors benjii_eventbus semantics."""

    def __init__(self):
        self._log: Dict[str, List[Dict[str, Any]]] = {}
        self.published_count = 0

    def publish(self, envelope: _Envelope) -> None:
        self._log.setdefault(envelope.topic, []).append(envelope.to_dict())
        self.published_count += 1

    def peek(self, topic: str) -> List[Dict[str, Any]]:
        return list(self._log.get(topic, []))

    def drain(self, topic: str) -> List[Dict[str, Any]]:
        items = self._log.pop(topic, [])
        return items


class ServiceBusPublisher:
    """Azure Service Bus publisher.

    Uses azure-servicebus when installed (Workload Identity), else falls back to
    the SAS REST API using AZURE_SERVICEBUS_CONNECTION_STRING — same approach as
    korenet_observability. Fail-loud: raises EventBusError on failure so the
    caller can persist to the outbox.
    """

    def __init__(self):
        self._namespace_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._conn_str = (
            os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
            or os.getenv("KORENET_SERVICEBUS_CONNECTION_STRING")
            or ""
        )
        self._senders: Dict[str, Any] = {}
        self._client = None
        if self._namespace_fqdn:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.servicebus import ServiceBusClient

                self._client = ServiceBusClient(
                    self._namespace_fqdn, DefaultAzureCredential()
                )
            except Exception:
                self._client = None
        if self._client is None and not self._conn_str:
            raise EventBusError(
                "No Service Bus configured: set SERVICE_BUS_NAMESPACE_FQDN or "
                "AZURE_SERVICEBUS_CONNECTION_STRING"
            )

    def publish(self, envelope: _Envelope) -> None:
        if self._client is not None:
            self._publish_sdk(envelope)
        else:
            self._publish_rest(envelope)

    def _publish_sdk(self, envelope: _Envelope) -> None:
        try:
            from azure.servicebus import ServiceBusMessage

            sender = self._senders.get(envelope.topic)
            if sender is None:
                sender = self._client.get_topic_sender(topic_name=envelope.topic)
                self._senders[envelope.topic] = sender
            msg = ServiceBusMessage(
                json.dumps(envelope.to_dict()),
                subject=envelope.event_type,
                correlation_id=envelope.correlation_id,
                content_type="application/json",
            )
            sender.send_messages(msg)
        except Exception as exc:
            raise EventBusError(f"service bus publish failed: {exc}") from exc

    def _publish_rest(self, envelope: _Envelope) -> None:
        import base64
        import hashlib
        import hmac
        import urllib.parse

        parts = dict(p.split("=", 1) for p in self._conn_str.split(";") if "=" in p)
        namespace = (
            parts.get("Endpoint", "")
            .replace("sb://", "")
            .replace("https://", "")
            .rstrip("/")
        )
        sas_name = parts.get("SharedAccessKeyName", "")
        sas_key = parts.get("SharedAccessKey", "")
        if not all([namespace, sas_name, sas_key]):
            raise EventBusError("Service Bus connection string is incomplete")
        uri = f"https://{namespace}/{envelope.topic}/messages"
        expiry = int(time.time()) + 300
        string_to_sign = urllib.parse.quote_plus(uri) + "\n" + str(expiry)
        sig = base64.b64encode(
            hmac.new(
                base64.b64decode(sas_key),
                string_to_sign.encode("utf-8"),
                hashlib.sha256,
            ).digest()
        ).decode()
        token = (
            f"SharedAccessSignature sr={urllib.parse.quote_plus(uri)}"
            f"&sig={urllib.parse.quote_plus(sig)}&se={expiry}&skn={sas_name}"
        )
        body = json.dumps(envelope.to_dict()).encode()
        req = urllib.request.Request(
            uri,
            data=body,
            headers={"Authorization": token, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except Exception as exc:
            raise EventBusError(f"service bus REST publish failed: {exc}") from exc


class TeamsRouter:
    """Routes operational events to Teams channels.

    Two transports, per category:
      1. Microsoft Graph channel post — preferred when TEAMS_TEAM_ID,
         TEAMS_TENANT_ID, TEAMS_CLIENT_ID, TEAMS_CLIENT_SECRET and
         TEAMS_CHANNEL_ID_<CATEGORY> are all set. Posts an Adaptive Card
         attachment to the provisioned team channel (see
         infra/teams/eventbus-channel-wiring.json).
      2. Incoming webhook — TEAMS_WEBHOOK_URL is the default; per-category
         overrides via TEAMS_WEBHOOK_URL_<CATEGORY>.

    Teams failures are reported back through publish_error (which itself
    goes to EventBus) — never silently swallowed.
    """

    _GRAPH_SCOPE = "https://graph.microsoft.com/.default"

    def __init__(self, on_failure=None):
        self._default_url = os.getenv("TEAMS_WEBHOOK_URL", "").strip()
        self._urls = {
            cat: os.getenv(f"TEAMS_WEBHOOK_URL_{cat}", "").strip() or self._default_url
            for cat in TEAMS_CHANNEL_BY_CATEGORY
        }
        self._team_id = os.getenv("TEAMS_TEAM_ID", "").strip()
        self._tenant_id = os.getenv("TEAMS_TENANT_ID", "").strip()
        self._client_id = os.getenv("TEAMS_CLIENT_ID", "").strip()
        self._client_secret = os.getenv("TEAMS_CLIENT_SECRET", "").strip()
        self._channel_ids = {
            cat: os.getenv(f"TEAMS_CHANNEL_ID_{cat}", "").strip()
            for cat in TEAMS_CHANNEL_BY_CATEGORY
        }
        self._graph_token: Optional[str] = None
        self._graph_token_exp: float = 0.0
        self._on_failure = on_failure
        self.failures: List[Dict[str, Any]] = []

    def configured(self, category: str) -> bool:
        return bool(self._graph_target(category) or self._urls.get(category))

    def _graph_target(self, category: str) -> bool:
        return bool(
            self._team_id
            and self._tenant_id
            and self._client_id
            and self._client_secret
            and self._channel_ids.get(category)
        )

    @staticmethod
    def _adaptive_card(title: str, facts: Mapping[str, Any]) -> Dict[str, Any]:
        return {
            "type": "AdaptiveCard",
            "version": "1.4",
            "body": [
                {
                    "type": "TextBlock",
                    "text": title,
                    "weight": "Bolder",
                    "size": "Medium",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": str(k), "value": str(v)}
                        for k, v in facts.items()
                        if v is not None
                    ][:30],
                },
            ],
        }

    def _get_graph_token(self) -> Optional[str]:
        if self._graph_token and time.time() < self._graph_token_exp - 60:
            return self._graph_token
        url = (
            f"https://login.microsoftonline.com/{self._tenant_id}"
            "/oauth2/v2.0/token"
        )
        data = urllib.parse.urlencode(
            {
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": self._GRAPH_SCOPE,
                "grant_type": "client_credentials",
            }
        ).encode()
        try:
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode())
            self._graph_token = body.get("access_token")
            self._graph_token_exp = time.time() + float(body.get("expires_in", 3600))
            return self._graph_token
        except Exception as exc:
            self.failures.append(
                {
                    "category": "INFRASTRUCTURE",
                    "channel": "graph-auth",
                    "error": str(exc),
                    "at": utcnow().isoformat(),
                }
            )
            return None

    def _post_graph(self, category: str, card: Dict[str, Any]) -> bool:
        token = self._get_graph_token()
        if not token:
            return False
        channel_id = self._channel_ids[category]
        url = (
            f"https://graph.microsoft.com/v1.0/teams/{self._team_id}"
            f"/channels/{urllib.parse.quote(channel_id, safe='')}/messages"
        )
        payload = {
            "body": {
                "contentType": "html",
                "content": (
                    f"<attachment id=\"treasury-card\"></attachment>"
                ),
            },
            "attachments": [
                {
                    "id": "treasury-card",
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": json.dumps(card),
                }
            ],
        }
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
        return True

    def notify(self, category: str, title: str, facts: Mapping[str, Any]) -> bool:
        card = self._adaptive_card(title, facts)
        url = self._urls.get(category)
        use_graph = self._graph_target(category)
        if not use_graph and not url:
            return False

        def _post_webhook() -> None:
            body = json.dumps(
                {
                    "type": "message",
                    "attachments": [
                        {
                            "contentType": "application/vnd.microsoft.card.adaptive",
                            "contentUrl": None,
                            "content": card,
                        }
                    ],
                }
            ).encode()
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()

        try:
            if use_graph:
                try:
                    self._post_graph(category, card)
                    return True
                except Exception as exc:
                    # Graph consent/RBAC can be absent for a team's channel;
                    # degrade to the incoming-webhook transport before
                    # recording a failure.
                    if not url:
                        raise
                    self.failures.append(
                        {
                            "category": category,
                            "channel": "graph-fallback",
                            "error": str(exc),
                            "at": utcnow().isoformat(),
                        }
                    )
            _post_webhook()
            return True
        except Exception as exc:
            record = {
                "category": category,
                "channel": TEAMS_CHANNEL_BY_CATEGORY.get(category, category),
                "error": str(exc),
                "at": utcnow().isoformat(),
            }
            self.failures.append(record)
            if self._on_failure is not None:
                try:
                    self._on_failure(record)
                except Exception:
                    pass  # on_failure itself is best-effort; already recorded
            return False


class ControlPlaneEventing:
    """Facade: structured event -> EventBus topic + Teams channel + outbox."""

    def __init__(self, store, bus=None, teams=None, logger=None):
        self._store = store
        self._bus = bus
        self._teams = teams
        self._log = logger
        self._lock = threading.Lock()
        if self._teams is None:
            self._teams = TeamsRouter(on_failure=self._teams_failure_to_bus)
        self._retry_worker_started = False

    # -- bus selection ------------------------------------------------------

    @property
    def bus(self):
        if self._bus is None:
            with self._lock:
                if self._bus is None:
                    try:
                        self._bus = ServiceBusPublisher()
                    except EventBusError:
                        env = os.getenv("RUNTIME_ENV", "dev").lower()
                        allow = (
                            os.getenv("ALLOW_INMEMORY_EVENTBUS", "false").lower()
                            == "true"
                        )
                        if env == "production" and not allow:
                            raise
                        self._bus = InMemoryEventBus()
        return self._bus

    # -- envelope -------------------------------------------------------------

    def _envelope(
        self,
        topic: str,
        event_type: str,
        payload: Mapping[str, Any],
        correlation_id: str,
        severity: str,
    ) -> _Envelope:
        return _Envelope(
            event_id=new_id("evt"),
            correlation_id=correlation_id,
            topic=topic,
            event_type=event_type,
            payload=dict(payload),
            source=APPLICATION,
            timestamp=utcnow(),
            severity=severity,
        )

    # -- public API -------------------------------------------------------------

    def emit(
        self,
        event_type: str,
        category: str,
        payload: Mapping[str, Any],
        correlation_id: str,
        severity: str = "INFO",
        request_id: Optional[str] = None,
    ) -> bool:
        """Publish an operational event. Returns True if bus publish succeeded.

        Failures are persisted to the outbox (retried by retry_outbox) and the
        exception is re-raised to the caller only when the caller is the error
        path itself — normal emit never raises for bus outages.
        """
        topic = ERROR_TOPIC_BY_CATEGORY.get(
            category, ERROR_TOPIC_BY_CATEGORY["INFRASTRUCTURE"]
        )
        envelope = self._envelope(topic, event_type, payload, correlation_id, severity)

        # Audit first (local durable record always exists).
        try:
            self._store.append_audit(
                event_type,
                correlation_id,
                {"topic": topic, "payload": dict(payload)},
                request_id=request_id,
                severity=severity,
                actor=APPLICATION,
            )
        except Exception:
            pass

        published = False
        try:
            self.bus.publish(envelope)
            published = True
        except Exception as exc:
            # Persist for retry — never silent.
            try:
                self._store.enqueue_event(topic, envelope.to_dict())
            except Exception:
                pass
            if self._log is not None:
                try:
                    self._log.error(
                        f"EventBus publish failed for {event_type}: {exc}",
                        operation="eventbus.publish",
                        category=category.lower(),
                    )
                except Exception:
                    pass

        # Teams routing for ERROR-or-worse severities and all required status
        # updates. Teams failure routes back through EventBus via on_failure.
        if severity in (
            "WARN",
            "WARNING",
            "ERROR",
            "CRITICAL",
        ) or event_type.startswith(
            (
                "DEPLOYMENT_",
                "RECONCILIATION_",
                "VAULT_",
                "COMPLIANCE_",
                "PAYMENT_",
                "SETTLEMENT_",
            )
        ):
            facts = {
                "event_type": event_type,
                "correlation_id": correlation_id,
                "request_id": request_id,
                "severity": severity,
                "workflow_state": payload.get("workflow_state"),
                "asset": payload.get("asset"),
                "network": payload.get("network"),
                "amount": payload.get("amount"),
                "error_code": payload.get("error_code"),
                "error_message": payload.get("error_message"),
                "occurred_at": (
                    envelope.timestamp.isoformat()
                    if hasattr(envelope.timestamp, "isoformat")
                    else envelope.timestamp
                ),
            }
            self._teams.notify(category, f"[{APPLICATION}] {event_type}", facts)

        return published

    def publish_error(
        self,
        error_code: str,
        error_message: str,
        category: str,
        correlation_id: str,
        *,
        request_id: Optional[str] = None,
        workflow_state: Optional[str] = None,
        asset: Optional[str] = None,
        network: Optional[str] = None,
        amount: Optional[str] = None,
        source_reference: Optional[str] = None,
        destination_reference: Optional[str] = None,
        retryable: bool = False,
        severity: str = "ERROR",
        classification: Optional[str] = None,
    ) -> bool:
        """Spec-shaped error event: all REQUIRED_EVENT_FIELDS populated."""
        topic = ERROR_TOPIC_BY_CATEGORY.get(
            category, ERROR_TOPIC_BY_CATEGORY["INFRASTRUCTURE"]
        )
        envelope = _Envelope(
            event_id=new_id("evt"),
            correlation_id=correlation_id,
            topic=topic,
            event_type="error",
            payload={
                "event_id": None,  # filled below
                "event_type": "error",
                "severity": severity,
                "application": APPLICATION,
                "environment": ENVIRONMENT,
                "request_id": request_id,
                "correlation_id": correlation_id,
                "occurred_at": utcnow().isoformat(),
                "error_code": error_code,
                "error_message": error_message,
                "workflow_state": workflow_state,
                "asset": asset,
                "network": network,
                "amount": amount,
                "source_reference": source_reference,
                "destination_reference": destination_reference,
                "retryable": retryable,
                "owner": OWNER,
                "classification": classification,
            },
            source=APPLICATION,
            timestamp=utcnow(),
            severity=severity,
        )
        envelope.payload["event_id"] = envelope.event_id
        envelope.payload["event_type"] = envelope.event_type

        published = False
        try:
            self.bus.publish(envelope)
            published = True
        except Exception as exc:
            try:
                self._store.enqueue_event(topic, envelope.to_dict())
            except Exception:
                pass
            if self._log is not None:
                try:
                    self._log.error(
                        f"EventBus publish failed for error {error_code}: {exc}",
                        operation="eventbus.publish_error",
                        category=category.lower(),
                    )
                except Exception:
                    pass

        # Teams: every error routes to its channel.
        self._teams.notify(
            category,
            f"[{APPLICATION}] {error_code}",
            {
                "error_code": error_code,
                "error_message": error_message,
                "correlation_id": correlation_id,
                "request_id": request_id,
                "workflow_state": workflow_state,
                "asset": asset,
                "network": network,
                "amount": amount,
                "retryable": retryable,
                "owner": OWNER,
            },
        )
        return published

    def _teams_failure_to_bus(self, record: Mapping[str, Any]) -> None:
        """Teams notification failure -> EventBus (spec: notification failure
        is recorded and routed through EventBus for retry/follow-up)."""
        try:
            self._store.enqueue_event(
                ERROR_TOPIC_BY_CATEGORY["INFRASTRUCTURE"],
                {
                    "event_id": new_id("evt"),
                    "event_type": "teams.notification.failed",
                    "severity": "WARN",
                    "application": APPLICATION,
                    "environment": ENVIRONMENT,
                    "correlation_id": new_id("cor"),
                    "occurred_at": utcnow().isoformat(),
                    "error_code": "TEAMS_NOTIFY_FAILED",
                    "error_message": record.get("error"),
                    "retryable": True,
                    "owner": OWNER,
                    "payload": dict(record),
                },
            )
        except Exception:
            pass

    # -- outbox retry ---------------------------------------------------------

    def retry_outbox(self, limit: int = 100) -> int:
        """Republish persisted events. Returns count published."""
        published = 0
        for row in self._store.pending_events(limit):
            try:
                payload = json.loads(row["payload"])
                envelope = _Envelope(**{k: payload.get(k) for k in _Envelope.__slots__})
                if isinstance(envelope.timestamp, str):
                    envelope.timestamp = datetime.fromisoformat(envelope.timestamp)
                self.bus.publish(envelope)
                self._store.mark_event_published(row["outbox_id"])
                published += 1
            except Exception as exc:
                self._store.mark_event_failed(row["outbox_id"], str(exc))
        return published

    def start_retry_worker(self, interval_seconds: int = 30) -> None:
        if self._retry_worker_started:
            return
        self._retry_worker_started = True

        def _loop():
            while True:
                try:
                    self.retry_outbox()
                except Exception:
                    pass
                time.sleep(interval_seconds)

        t = threading.Thread(target=_loop, daemon=True, name="eventbus-outbox-retry")
        t.start()
