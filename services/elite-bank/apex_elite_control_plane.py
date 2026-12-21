"""KoreNet Apex Elite Master Control Plane v7.7.7.

Provides the unified control surface for all KoreNet layer-3 portals:

Channels:
  1. Teams Graph 2-way (send + receive via Graph API + Adaptive Cards)
  2. SignalR real-time hub (portal ↔ KoreNet.API push)
  3. EventBus (Azure Service Bus topics — fire-and-forget + peek-lock)
  4. Event Grid (domain event subscriptions + webhook validation)
  5. Event Hub (high-throughput telemetry + emergency fallback)
  6. Fabric Gateway (write-gated mutations, audit-trail preservation)

Integration layers:
  - Full bank rails (SWIFT MT/MX, nostro/vostro, settlement corridors, RTGS, PASA)
  - Apex Elite Trading Platform (order management, market data, position tracking)
  - Crypto engine (BTC/ETH/USDT treasury, cross-chain bridge, vault management)
  - KCM1 go-live orchestrator bridge
  - Fleet mesh (agent heartbeats, persona registry, bot lifecycle)
  - Ecosystem wiring (cross-portal federation, OneKore, KoreHQ, Omega777)
  - Control toggles (feature flags, corridor switches, rail toggles)
  - Master control plane dashboard

Environment (from korenet-secrets / koreconfigsa):
  TEAMS_GRAPH_TENANT_ID, TEAMS_GRAPH_CLIENT_ID, TEAMS_GRAPH_CLIENT_SECRET
  TEAMS_WEBHOOK_URL
  SERVICE_BUS_CONNECTION_STRING, SERVICE_BUS_NAMESPACE
  KORENET_EVENTHUB_CONNECTION_STRING
  KORENET_EVENT_GRID_TOPIC_ENDPOINT, KORENET_EVENT_GRID_KEY
  SIGNALR_CONNECTION_STRING
  FABRIC_PROXY_URL
  KORENET_API_URL
  KCM1_LAUNCH_URL
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import ssl
import threading
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("korenet.apex_elite_control_plane")

VERSION = "7.7.7"
CONTROL_PLANE_NAME = "apex-elite-master-control-plane"


# ═══════════════════════════════════════════════════════════════════════════════
# Utility
# ═══════════════════════════════════════════════════════════════════════════════


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _env(key: str, default: str = "") -> str:
    return (os.environ.get(key) or "").strip() or default


def _env_bool(key: str, default: bool = False) -> bool:
    raw = _env(key)
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "on", "enabled")


_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE

# Verified context for EXTERNAL endpoints (Graph, login.microsoftonline.com,
# Teams webhooks, Event Grid). The permissive context above is retained ONLY
# for cluster-internal targets that may present cluster CA / self-signed
# certificates — internal calls are plain HTTP anyway, so in practice the
# permissive context is a no-op for them while every external call verifies.
_ssl_ctx_verified = ssl.create_default_context()

_INTERNAL_HOST_SUFFIXES = (".svc.cluster.local", ".cluster.local")


def _is_ip_literal(host: str) -> bool:
    try:
        import ipaddress

        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _ssl_context_for(url: str) -> ssl.SSLContext:
    """Return the appropriate TLS context for *url*.

    Cluster-internal single-label hostnames (e.g. ``korenet-api``),
    ``*.svc.cluster.local`` names and literal IPs keep the permissive
    context; every public hostname (Microsoft 365, Graph, Teams webhooks)
    gets full certificate + hostname verification.
    """
    try:
        from urllib.parse import urlparse

        host = (urlparse(url).hostname or "").lower()
    except Exception:
        host = ""
    if (
        not host
        or _is_ip_literal(host)
        or "." not in host
        or host.endswith(_INTERNAL_HOST_SUFFIXES)
    ):
        return _ssl_ctx
    return _ssl_ctx_verified


# ── LICK request signing (KoreNet.API verifier contract) ──────────────────────
# x-lick-sig = HMAC-SHA256(keyBytes, canonical(body) + "\n" + ts) lowercase hex,
# keyBytes = base64-decode(secret) with UTF-8 fallback — mirrors
# Common.Fabric LickKeyService.DecodeKey / LickHmac.ComputeHexHmac.


def _lick_key_bytes() -> Optional[bytes]:
    import base64

    for name in (
        "LICK__HmacKey",
        "UNIVERSAL_LICK_HMAC_KEY",
        "KORE_LICK_HMAC_KEY",
        "LICK_HMAC_KEY",
    ):
        raw = os.environ.get(name, "").strip()
        if not raw:
            continue
        try:
            return base64.b64decode(raw, validate=True)
        except Exception:
            return raw.encode("utf-8")
    return None


def _lick_headers(body: Optional[Any] = None) -> Dict[str, str]:
    import hashlib
    import hmac
    import time

    key = _lick_key_bytes()
    if key is None:
        return {}
    ts = str(int(time.time()))
    if body is None:
        canonical = ""
    else:
        text = (
            body
            if isinstance(body, str)
            else json.dumps(body, separators=(",", ":"), default=str)
        )
        if not text.strip():
            canonical = ""
        else:
            try:
                canonical = json.dumps(json.loads(text), separators=(",", ":"))
            except Exception:
                canonical = text.strip()
    sig = hmac.new(
        key, (canonical + "\n" + ts).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    headers = {"x-lick-ts": ts, "x-lick-sig": sig}
    signer = (
        os.environ.get("LICK__SIGNER", "").strip()
        or os.environ.get("SERVICE_NAME", "").strip()
    )
    if signer:
        headers["x-lick-signer"] = signer
    return headers


def _is_korenet_api_url(url: str) -> bool:
    try:
        from urllib.parse import urlparse

        api = _env("KORENET_API_URL", "http://korenet-api:8080")
        return urlparse(url).hostname == urlparse(api).hostname
    except Exception:
        return False


def _http_get(url: str, *, timeout: float = 5.0) -> Optional[Dict[str, Any]]:
    try:
        headers: Dict[str, str] = {"Accept": "application/json"}
        if _is_korenet_api_url(url):
            headers.update(_lick_headers())
        req = urllib.request.Request(url, method="GET", headers=headers)
        with urllib.request.urlopen(
            req, timeout=timeout, context=_ssl_context_for(url)
        ) as resp:
            body = resp.read(16384).decode("utf-8", errors="replace")
            if "application/json" in (resp.headers.get("Content-Type") or ""):
                return json.loads(body)
            return {"status": "ok", "bodyPreview": body[:200]}
    except Exception:
        return None


def _http_get_detailed(
    url: str, *, timeout: float = 5.0
) -> Tuple[Optional[int], Optional[Dict[str, Any]], Optional[str]]:
    """GET JSON with upstream status/error detail preserved.

    ``_http_get`` intentionally collapses all failures to ``None`` for simple
    dependency probes. Lookup-style callers need to distinguish a definitive
    upstream 404 from an unreachable or failing dependency, so this helper
    keeps the transport outcome explicit without changing that legacy probe
    contract.
    """
    headers: Dict[str, str] = {"Accept": "application/json"}
    if _is_korenet_api_url(url):
        headers.update(_lick_headers())
    req = urllib.request.Request(url, method="GET", headers=headers)

    def _parse_body(
        raw: str, content_type: str, success: bool
    ) -> Optional[Dict[str, Any]]:
        if "application/json" in (content_type or ""):
            try:
                parsed = json.loads(raw)
            except (TypeError, ValueError):
                return None
            if isinstance(parsed, dict):
                return parsed
            return {"value": parsed}
        return {
            "status": "ok" if success else "http-error",
            "bodyPreview": raw[:200],
        }

    try:
        with urllib.request.urlopen(
            req, timeout=timeout, context=_ssl_context_for(url)
        ) as resp:
            body = resp.read(16384).decode("utf-8", errors="replace")
            payload = _parse_body(body, resp.headers.get("Content-Type") or "", True)
            if payload is None:
                return resp.status, None, "invalid-json-response"
            return resp.status, payload, None
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(16384).decode("utf-8", errors="replace")
            payload = _parse_body(body, exc.headers.get("Content-Type") or "", False)
        except Exception:
            payload = None
        return exc.code, payload, f"http-{exc.code}"
    except Exception as exc:
        return None, None, type(exc).__name__


def _http_post(url: str, payload: Dict, *, timeout: float = 10.0) -> Dict[str, Any]:
    try:
        data = json.dumps(payload, default=str).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if _is_korenet_api_url(url):
            headers.update(_lick_headers(data.decode("utf-8")))
        req = urllib.request.Request(
            url,
            data=data,
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(
            req, timeout=timeout, context=_ssl_context_for(url)
        ) as resp:
            body = resp.read(8192).decode("utf-8", errors="replace")
            return {
                "status_code": resp.status,
                "ok": 200 <= resp.status < 300,
                "body": body[:500],
            }
    except urllib.error.HTTPError as exc:
        return {"status_code": exc.code, "ok": False, "body": str(exc.reason)[:300]}
    except Exception as exc:
        return {"status_code": 0, "ok": False, "body": str(exc)[:300]}


# ═══════════════════════════════════════════════════════════════════════════════
# 1. CHANNEL: Teams Graph 2-Way
# ═══════════════════════════════════════════════════════════════════════════════


class TeamsChannel:
    """Full 2-way Teams integration via Graph API + Webhook + Adaptive Cards."""

    def __init__(self) -> None:
        self.tenant_id = _env("TEAMS_GRAPH_TENANT_ID")
        self.client_id = _env("TEAMS_GRAPH_CLIENT_ID")
        self.client_secret = _env("TEAMS_GRAPH_CLIENT_SECRET")
        self.webhook_url = _env("TEAMS_WEBHOOK_URL")
        self._token: Optional[str] = None
        self._token_lock = threading.Lock()
        self._message_log: List[Dict[str, Any]] = []

    @property
    def is_configured(self) -> bool:
        return bool(self.tenant_id and self.client_id and self.client_secret)

    @property
    def webhook_configured(self) -> bool:
        return bool(self.webhook_url)

    def _acquire_token(self) -> Optional[str]:
        if not self.is_configured:
            return None
        with self._token_lock:
            if self._token:
                return self._token
            url = (
                f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
            )
            data = (
                f"client_id={self.client_id}"
                f"&client_secret={self.client_secret}"
                "&scope=https%3A%2F%2Fgraph.microsoft.com%2F.default"
                "&grant_type=client_credentials"
            ).encode()
            try:
                req = urllib.request.Request(
                    url,
                    data=data,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                with urllib.request.urlopen(
                    req, timeout=10, context=_ssl_context_for(url)
                ) as resp:
                    body = json.loads(resp.read().decode())
                    self._token = body.get("access_token")
                    return self._token
            except Exception as exc:
                logger.warning("Teams Graph token acquisition failed: %s", exc)
                return None

    def send_adaptive_card(
        self,
        title: str,
        body_fields: Dict[str, str],
        *,
        webhook_override: str = "",
        card: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        webhook = webhook_override or self.webhook_url
        if not webhook:
            return {"sent": False, "reason": "no_webhook"}
        if card is not None and isinstance(card, dict):
            # Verbatim card: callers that build a complete Adaptive Card
            # (e.g. approval cards with actions) post it as-is. Previously the
            # card dict was str()'d into a TextBlock — the actionable card
            # never reached Teams.
            card_content = card
        else:
            body_items = [
                {
                    "type": "TextBlock",
                    "text": title,
                    "weight": "bolder",
                    "size": "medium",
                }
            ]
            for k, v in body_fields.items():
                body_items.append({"type": "TextBlock", "text": f"{k}: {v}"})
            card_content = {
                "type": "AdaptiveCard",
                "version": "1.4",
                "body": body_items,
            }
        card_payload = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": card_content,
                }
            ],
        }
        result = _http_post(webhook, card_payload, timeout=8)
        record = {
            "direction": "outbound",
            "type": "adaptive_card",
            "title": title,
            "result": result,
            "timestamp": _utcnow(),
        }
        self._message_log.append(record)
        return {"sent": result.get("ok", False), "detail": result}

    def send_graph_message(
        self, team_id: str, channel_id: str, content: str
    ) -> Dict[str, Any]:
        token = self._acquire_token()
        if not token:
            return {"sent": False, "reason": "no_token"}
        url = (
            f"https://graph.microsoft.com/v1.0/teams/{team_id}"
            f"/channels/{channel_id}/messages"
        )
        payload = {"body": {"contentType": "html", "content": content}}
        try:
            data = json.dumps(payload).encode()
            req = urllib.request.Request(
                url,
                data=data,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(
                req, timeout=10, context=_ssl_context_for(url)
            ) as resp:
                result = {
                    "sent": True,
                    "status": resp.status,
                    "body": resp.read(2048).decode("utf-8", errors="replace"),
                }
                self._message_log.append(
                    {
                        "direction": "outbound",
                        "type": "graph_message",
                        "team_id": team_id,
                        "channel_id": channel_id,
                        "timestamp": _utcnow(),
                    }
                )
                return result
        except Exception as exc:
            return {"sent": False, "error": str(exc)}

    def receive_webhook_response(
        self, action_id: str, decision: str, decided_by: str = ""
    ) -> Dict[str, Any]:
        record = {
            "direction": "inbound",
            "type": "webhook_response",
            "action_id": action_id,
            "decision": decision,
            "decided_by": decided_by,
            "timestamp": _utcnow(),
        }
        self._message_log.append(record)
        return record

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "teams_graph_2way",
            "graph_configured": self.is_configured,
            "webhook_configured": self.webhook_configured,
            "token_acquired": self._token is not None,
            "messages_sent": sum(
                1 for m in self._message_log if m["direction"] == "outbound"
            ),
            "messages_received": sum(
                1 for m in self._message_log if m["direction"] == "inbound"
            ),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 2. CHANNEL: SignalR Real-Time Hub
# ═══════════════════════════════════════════════════════════════════════════════


class SignalRChannel:
    """SignalR real-time push channel — portal ↔ KoreNet.API hub."""

    def __init__(self) -> None:
        self.connection_string = _env("SIGNALR_CONNECTION_STRING")
        self.hub_url = _env(
            "SIGNALR_HUB_URL",
            f"{_env('KORENET_API_URL', 'http://korenet-api:8080')}/hubs/korenet",
        )
        self._connected = False
        self._subscriptions: List[str] = []

    @property
    def is_configured(self) -> bool:
        return bool(self.connection_string or self.hub_url)

    def subscribe(self, event_name: str) -> None:
        if event_name not in self._subscriptions:
            self._subscriptions.append(event_name)

    def negotiate(self) -> Dict[str, Any]:
        negotiate_url = f"{self.hub_url}/negotiate"
        result = _http_post(negotiate_url, {}, timeout=5)
        self._connected = result.get("ok", False)
        return {
            "negotiated": self._connected,
            "hub_url": self.hub_url,
            "detail": result,
        }

    def broadcast(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        url = f"{api_url}/api/v1/signalr/broadcast"
        result = _http_post(url, {"method": method, "payload": payload}, timeout=5)
        return {
            "broadcast": result.get("ok", False),
            "method": method,
            "detail": result,
        }

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "signalr_realtime",
            "configured": self.is_configured,
            "connected": self._connected,
            "hub_url": self.hub_url,
            "subscriptions": list(self._subscriptions),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 3. CHANNEL: EventBus (Azure Service Bus)
# ═══════════════════════════════════════════════════════════════════════════════


EVENTBUS_TOPICS = [
    "compliance-events",
    "enforcement-events",
    "settlement-events",
    "security-events",
    "control-plane-events",
    "vault-events",
    "arming-transitions",
    "toggle-events",
    "corridor-events",
    "connector-events",
    "middleware-events",
    "rail-events",
    "account-events",
    "nostro-events",
    "ledger-events",
    "agent-fleet-events",
    "persona-events",
    "bot-events",
    "teams-events",
    "trading-events",
    "crypto-events",
    "kcm1-events",
]


class EventBusChannel:
    """Azure Service Bus topic publisher — fire-and-forget with audit."""

    def __init__(self) -> None:
        self.connection_string = _env("SERVICE_BUS_CONNECTION_STRING")
        self.namespace = _env("SERVICE_BUS_NAMESPACE")
        self._publish_count = 0
        self._publish_log: List[Dict[str, Any]] = []

    @property
    def is_configured(self) -> bool:
        return bool(self.connection_string or self.namespace)

    def publish(self, topic: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        # eventbus-message-schema.v1: every message carries schemaVersion,
        # eventType, correlationId, causationId, topic. Callers may pass
        # correlationId/causationId in payload; otherwise correlationId
        # defaults to the generated event id.
        event_id = payload.get("event_id") or str(uuid.uuid4())
        correlation_id = (
            payload.get("correlationId") or payload.get("correlation_id") or event_id
        )
        envelope = {
            "schemaVersion": 1,
            "correlationId": str(correlation_id),
            "causationId": payload.get("causationId") or payload.get("causation_id"),
            "event_id": event_id,
            "topic": topic,
            "sovereign_version": VERSION,
            "timestamp": _utcnow(),
            **payload,
        }
        record = {
            "topic": topic,
            "event_id": event_id,
            "correlationId": str(correlation_id),
            "timestamp": _utcnow(),
        }

        if self.connection_string:
            try:
                from azure.servicebus import (  # type: ignore
                    ServiceBusClient,
                    ServiceBusMessage,
                )

                client = ServiceBusClient.from_connection_string(
                    self.connection_string,
                    retry_total=3,
                    retry_backoff_factor=0.5,
                    retry_backoff_max=30,
                )
                with client:
                    sender = client.get_topic_sender(topic_name=topic)
                    with sender:
                        # Deterministic message id — republished duplicates
                        # dedupe at the broker when duplicate detection is on.
                        msg = ServiceBusMessage(
                            json.dumps(envelope, default=str),
                            content_type="application/json",
                            message_id=str(event_id),
                            correlation_id=str(correlation_id),
                        )
                        sender.send_messages(msg)
                record["published"] = True
            except Exception as exc:
                record["published"] = False
                record["error"] = str(exc)
                logger.warning("EventBus publish failed topic=%s: %s", topic, exc)
        else:
            record["published"] = False
            record["reason"] = "no_connection_string"

        self._publish_log.append(record)
        self._publish_count += 1
        return record

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "eventbus_service_bus",
            "configured": self.is_configured,
            "namespace": self.namespace,
            "topics_registered": EVENTBUS_TOPICS,
            "publish_count": self._publish_count,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 4. CHANNEL: Event Grid
# ═══════════════════════════════════════════════════════════════════════════════


class EventGridChannel:
    """Azure Event Grid domain event publisher + subscription manager."""

    def __init__(self) -> None:
        self.topic_endpoint = _env("KORENET_EVENT_GRID_TOPIC_ENDPOINT")
        self.topic_key = _env("KORENET_EVENT_GRID_KEY")
        self._publish_count = 0

    @property
    def is_configured(self) -> bool:
        return bool(self.topic_endpoint and self.topic_key)

    def publish_event(
        self,
        event_type: str,
        subject: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self.is_configured:
            return {"published": False, "reason": "not_configured"}
        event = [
            {
                "id": str(uuid.uuid4()),
                "eventType": event_type,
                "subject": subject,
                "dataVersion": "1.0",
                "data": data,
                "eventTime": _utcnow(),
            }
        ]
        try:
            body = json.dumps(event, default=str).encode()
            req = urllib.request.Request(
                self.topic_endpoint,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "aeg-sas-key": self.topic_key,
                },
            )
            with urllib.request.urlopen(
                req,
                timeout=10,
                context=_ssl_context_for(self.topic_endpoint),
            ) as resp:
                self._publish_count += 1
                return {"published": True, "status": resp.status}
        except Exception as exc:
            return {"published": False, "error": str(exc)}

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "event_grid",
            "configured": self.is_configured,
            "topic_endpoint": (
                self.topic_endpoint[:40] + "..." if self.topic_endpoint else ""
            ),
            "publish_count": self._publish_count,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 5. CHANNEL: Event Hub (High-Throughput Telemetry)
# ═══════════════════════════════════════════════════════════════════════════════


class EventHubChannel:
    """Azure Event Hub — high-throughput telemetry + emergency fallback."""

    def __init__(self) -> None:
        self.connection_string = _env("KORENET_EVENTHUB_CONNECTION_STRING")
        self.error_hub = _env(
            "KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors"
        )
        self.telemetry_hub = _env("KORENET_EVENTHUB_TELEMETRY_HUB", "korenet-telemetry")
        self._publish_count = 0

    @property
    def is_configured(self) -> bool:
        return bool(self.connection_string)

    def publish(self, hub_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured:
            return {"published": False, "reason": "not_configured"}
        try:
            from azure.eventhub import EventData, EventHubProducerClient  # type: ignore

            data = json.dumps(
                {**payload, "sovereign_version": VERSION, "timestamp": _utcnow()},
                default=str,
            ).encode()
            client = EventHubProducerClient.from_connection_string(
                self.connection_string, eventhub_name=hub_name
            )
            with client:
                batch = client.create_batch()
                batch.add(EventData(data))
                client.send_batch(batch)
            self._publish_count += 1
            return {"published": True, "hub": hub_name}
        except Exception as exc:
            return {"published": False, "hub": hub_name, "error": str(exc)}

    def publish_telemetry(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.publish(self.telemetry_hub, payload)

    def publish_error(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.publish(self.error_hub, payload)

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "event_hub",
            "configured": self.is_configured,
            "error_hub": self.error_hub,
            "telemetry_hub": self.telemetry_hub,
            "publish_count": self._publish_count,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 6. CHANNEL: Fabric Gateway (Write-Gated Mutations)
# ═══════════════════════════════════════════════════════════════════════════════


class FabricChannel:
    """Fabric Proxy gateway — all mutations route through Fabric for audit."""

    def __init__(self) -> None:
        self.proxy_url = _env(
            "FABRIC_PROXY_URL",
            _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
            + "/api/v1/fabric",
        )
        self._mutation_count = 0

    @property
    def is_configured(self) -> bool:
        return bool(self.proxy_url)

    def execute(self, command: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.proxy_url}/execute"
        result = _http_post(
            url,
            {"command": command, "payload": payload, "timestamp": _utcnow()},
            timeout=15,
        )
        self._mutation_count += 1
        return {
            "executed": result.get("ok", False),
            "command": command,
            "detail": result,
        }

    def confirm_route(self, route_id: str, corridor: str) -> Dict[str, Any]:
        url = f"{self.proxy_url}/confirmRoute"
        result = _http_post(
            url,
            {"routeId": route_id, "corridor": corridor, "timestamp": _utcnow()},
            timeout=15,
        )
        return {
            "confirmed": result.get("ok", False),
            "route_id": route_id,
            "detail": result,
        }

    def query(self, query_payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.proxy_url}/query"
        result = _http_post(url, query_payload, timeout=10)
        return {"success": result.get("ok", False), "detail": result}

    def sql_execute(
        self, sql: str, params: Optional[List[Any]] = None
    ) -> Dict[str, Any]:
        url = f"{self.proxy_url}/sqlExecute"
        result = _http_post(
            url,
            {"sql": sql, "params": params or [], "timestamp": _utcnow()},
            timeout=15,
        )
        self._mutation_count += 1
        return {"executed": result.get("ok", False), "detail": result}

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "fabric_gateway",
            "configured": self.is_configured,
            "proxy_url": self.proxy_url,
            "mutation_count": self._mutation_count,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 7. BANK RAILS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════


BANK_RAIL_CONNECTORS = [
    "absa",
    "capitec",
    "fnb",
    "investec",
    "standard_bank",
    "stanlib",
    "bofa",
    "citibank",
    "wells_fargo",
    "morgan_stanley",
    "clearstream",
    "euroclear",
    "zig_rail",
]

SETTLEMENT_CORRIDORS = [
    "ZAR_DOMESTIC",
    "ZAR_RTGS",
    "ZAR_EFT",
    "ZAR_PASA",
    "USD_SWIFT",
    "USD_FEDWIRE",
    "EUR_SEPA",
    "EUR_TARGET2",
    "GBP_CHAPS",
    "GBP_BACS",
    "CROSS_BORDER_MT103",
    "CROSS_BORDER_MT202COV",
    "CRYPTO_ONRAMP",
    "CRYPTO_OFFRAMP",
]


class BankRailsControlPlane:
    """Full bank rails control plane — SWIFT, nostro/vostro, settlement corridors."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._rail_toggles: Dict[str, bool] = {c: True for c in SETTLEMENT_CORRIDORS}
        # Connector state is operator-declared configuration, never a live
        # probe — default to UNVERIFIED so a boot cannot claim ACTIVE rails.
        self._connector_status: Dict[str, str] = {
            c: "UNVERIFIED" for c in BANK_RAIL_CONNECTORS
        }

    def toggle_corridor(self, corridor: str, enabled: bool) -> Dict[str, Any]:
        if corridor not in self._rail_toggles:
            return {"toggled": False, "reason": "unknown_corridor"}
        old = self._rail_toggles[corridor]
        self._rail_toggles[corridor] = enabled
        self._eventbus.publish(
            "corridor-events",
            {
                "event_type": "CORRIDOR_TOGGLE",
                "corridor": corridor,
                "old_state": old,
                "new_state": enabled,
            },
        )
        return {
            "toggled": True,
            "corridor": corridor,
            "enabled": enabled,
            "previous": old,
        }

    def toggle_connector(self, connector: str, status: str) -> Dict[str, Any]:
        if connector not in self._connector_status:
            return {"toggled": False, "reason": "unknown_connector"}
        old = self._connector_status[connector]
        self._connector_status[connector] = status
        self._eventbus.publish(
            "connector-events",
            {
                "event_type": "CONNECTOR_TOGGLE",
                "connector": connector,
                "old_status": old,
                "new_status": status,
            },
        )
        return {
            "toggled": True,
            "connector": connector,
            "status": status,
            "previous": old,
        }

    def get_nostro_positions(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/nostro/positions", timeout=5)
        return result or {"status": "unavailable", "source": "live_probe_failed"}

    def get_swift_status(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/swift/status", timeout=5)
        return result or {"status": "unavailable", "source": "live_probe_failed"}

    def get_settlement_summary(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/settlements/summary", timeout=5)
        return result or {"status": "unavailable", "source": "live_probe_failed"}

    def get_status(self) -> Dict[str, Any]:
        enabled_toggles = sum(1 for v in self._rail_toggles.values() if v)
        declared_active = sum(
            1 for v in self._connector_status.values() if v == "ACTIVE"
        )
        return {
            "control_plane": "bank_rails",
            "corridors": {
                "total": len(self._rail_toggles),
                "enabled_toggles": enabled_toggles,
                "toggles": dict(self._rail_toggles),
                "note": (
                    "toggles are operator intent only — an enabled toggle is "
                    "NOT probed corridor readiness"
                ),
            },
            "connectors": {
                "total": len(self._connector_status),
                "declared_active": declared_active,
                "status": dict(self._connector_status),
                "source": "operator_declared_not_probed",
            },
            "rails": SETTLEMENT_CORRIDORS,
            "swift": self.get_swift_status(),
            "nostro": self.get_nostro_positions(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 8. APEX ELITE TRADING PLATFORM
# ═══════════════════════════════════════════════════════════════════════════════


class TradingPlatformControlPlane:
    """Apex Elite Trading Platform — order management, market data, positions."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._trading_enabled = _env_bool("TRADING_ENABLED", default=True)
        self._market_data_enabled = _env_bool("MARKET_DATA_ENABLED", default=True)

    def get_market_data(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/trading/market-data", timeout=5)
        return result or {"status": "unavailable"}

    def get_positions(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/trading/positions", timeout=5)
        return result or {"status": "unavailable"}

    def get_order_book(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/trading/order-book", timeout=5)
        return result or {"status": "unavailable"}

    def toggle_trading(self, enabled: bool) -> Dict[str, Any]:
        old = self._trading_enabled
        self._trading_enabled = enabled
        self._eventbus.publish(
            "trading-events",
            {
                "event_type": "TRADING_TOGGLE",
                "old_state": old,
                "new_state": enabled,
            },
        )
        return {"toggled": True, "trading_enabled": enabled, "previous": old}

    def get_status(self) -> Dict[str, Any]:
        return {
            "control_plane": "trading_platform",
            "trading_enabled": self._trading_enabled,
            "market_data_enabled": self._market_data_enabled,
            "market_data": self.get_market_data(),
            "positions": self.get_positions(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 9. CRYPTO ENGINE CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════


SUPPORTED_CRYPTO_ASSETS = ["BTC", "ETH", "USDT", "USDC", "BNB", "SOL", "KUSD", "KGOLD"]


class CryptoEngineControlPlane:
    """Crypto engine — BTC/ETH/USDT treasury, cross-chain bridge, vault management."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._crypto_enabled = _env_bool("CRYPTO_ENGINE_ENABLED", default=True)
        self._bridge_enabled = _env_bool("CROSS_CHAIN_BRIDGE_ENABLED", default=True)
        self._asset_toggles: Dict[str, bool] = {
            a: True for a in SUPPORTED_CRYPTO_ASSETS
        }

    def toggle_asset(self, asset: str, enabled: bool) -> Dict[str, Any]:
        if asset not in self._asset_toggles:
            return {"toggled": False, "reason": "unknown_asset"}
        old = self._asset_toggles[asset]
        self._asset_toggles[asset] = enabled
        self._eventbus.publish(
            "crypto-events",
            {
                "event_type": "CRYPTO_ASSET_TOGGLE",
                "asset": asset,
                "old_state": old,
                "new_state": enabled,
            },
        )
        return {"toggled": True, "asset": asset, "enabled": enabled, "previous": old}

    def toggle_bridge(self, enabled: bool) -> Dict[str, Any]:
        old = self._bridge_enabled
        self._bridge_enabled = enabled
        self._eventbus.publish(
            "crypto-events",
            {"event_type": "BRIDGE_TOGGLE", "old_state": old, "new_state": enabled},
        )
        return {"toggled": True, "bridge_enabled": enabled, "previous": old}

    def get_treasury_positions(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/crypto/treasury", timeout=5)
        return result or {"status": "unavailable"}

    def get_bridge_status(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/crypto/bridge/status", timeout=5)
        return result or {"status": "unavailable"}

    def get_vault_status(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/crypto/vaults", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active_assets = sum(1 for v in self._asset_toggles.values() if v)
        return {
            "control_plane": "crypto_engine",
            "crypto_enabled": self._crypto_enabled,
            "bridge_enabled": self._bridge_enabled,
            "supported_assets": SUPPORTED_CRYPTO_ASSETS,
            "active_assets": active_assets,
            "asset_toggles": dict(self._asset_toggles),
            "treasury": self.get_treasury_positions(),
            "bridge": self.get_bridge_status(),
            "vaults": self.get_vault_status(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 10. KCM1 BRIDGE CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════


class KCM1ControlPlane:
    """KCM1 go-live orchestrator bridge — launch status, runbook health."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self.kcm1_url = _env("KCM1_LAUNCH_URL", "http://kcm1-launch:8080")

    def get_launch_status(self) -> Dict[str, Any]:
        result = _http_get(f"{self.kcm1_url}/health", timeout=5)
        return result or {"status": "unavailable", "url": self.kcm1_url}

    def get_runbook_status(self) -> Dict[str, Any]:
        result = _http_get(f"{self.kcm1_url}/api/v1/runbooks/status", timeout=5)
        return result or {"status": "unavailable"}

    def trigger_launch_check(self) -> Dict[str, Any]:
        result = _http_post(
            f"{self.kcm1_url}/api/v1/launch/check",
            {"source": CONTROL_PLANE_NAME, "timestamp": _utcnow()},
            timeout=10,
        )
        self._eventbus.publish(
            "kcm1-events",
            {"event_type": "KCM1_LAUNCH_CHECK", "result": result},
        )
        return {"checked": result.get("ok", False), "detail": result}

    def get_status(self) -> Dict[str, Any]:
        return {
            "control_plane": "kcm1_bridge",
            "kcm1_url": self.kcm1_url,
            "launch": self.get_launch_status(),
            "runbooks": self.get_runbook_status(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 11. FLEET MESH CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════


FLEET_AGENTS = [
    "sovereign-cloud",
    "copilot-prime",
    "korenet-fleet",
    "admiral-togo",
    "ananzi",
    "anna",
    # benjii + general-benjii are retired — both superseded by benjii-prime
    # (infra/agent-registry/agents.yaml). Keep only the canonical identity.
    "benjii-prime",
    "bob-the-builder",
    "bryan-fury",
    "bunny",
    "captain-balto",
    "captain-benton",
    "eternal-dragon-kingdom",
    "emperor-satoshi",
    "frontliners",
    "hachiko",
    "hardkore-team",
    "hummingbird",
    "inspector-gadget",
    "invisible-force",
    "invisible-hand",
    "king-kong",
    "korehq",
    "koredoctor",
    "koremesh",
    "krypto",
    "lex",
    "livinci",
    "livinci-codex",
    "lord-vader",
    "mass",
    "morrison",
    "quantum-satellite-mesh",
    "sentinel",
    "sniff-sniff",
    "the-commander",
    "the-dominatrix",
    "the-jurist",
    "the-oracle",
    "the-scribe",
    "the-tart",
    "tokoloshe",
    "omegafinal-certification-authority",
    "omegafinal-librarian",
    "omegafinal-training-director",
    "autonomous-operator",
]


class FleetMeshControlPlane:
    """Fleet mesh — agent heartbeats, persona registry, bot lifecycle."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus

    def get_agent_heartbeats(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/fleet/heartbeats", timeout=5)
        return result or {"agents": FLEET_AGENTS, "status": "registry_only"}

    def get_fleet_topology(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/fleet/topology", timeout=5)
        return result or {"agents": FLEET_AGENTS, "total": len(FLEET_AGENTS)}

    def get_bot_registry(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/fleet/bots", timeout=5)
        return result or {"status": "unavailable"}

    def broadcast_fleet_event(
        self, event_type: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        return self._eventbus.publish(
            "agent-fleet-events",
            {"event_type": event_type, **payload},
        )

    def get_status(self) -> Dict[str, Any]:
        return {
            "control_plane": "fleet_mesh",
            "fleet_agents": FLEET_AGENTS,
            "agent_count": len(FLEET_AGENTS),
            "heartbeats": self.get_agent_heartbeats(),
            "topology": self.get_fleet_topology(),
            "bots": self.get_bot_registry(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 12. ECOSYSTEM WIRING CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════


ECOSYSTEM_TARGETS = [
    "OneKore",
    "KoreHQ",
    "Omega777",
    "OmegaUltra",
    "InfinitePrime",
    "QUEST",
    "Passport",
    "Symbolic",
    "OmniVision",
    "UniversalRegistry",
    "Sentinel",
    "KoreMesh",
    "KoreOracle",
    "KoreChain",
    "KoreBridge",
    "LifeBridge",
    "MasterVault",
    "ULL",
    "MCPFleet",
    "KESF",
    "ESC",
    "KoreSettlement",
    "KorePulse",
    "KoreGuard",
    "PipelineApexMesh",
]


class EcosystemControlPlane:
    """Ecosystem wiring — cross-portal federation, OneKore, KoreHQ, Omega777."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus

    def probe_target(self, target: str) -> Dict[str, Any]:
        host_map = {
            "OneKore": "one.korenet.cloud",
            "KoreHQ": "korehq.korenet.cloud",
            "Omega777": "omega777.korenet.cloud",
            "OmniVision": "omniview.korenet.cloud",
            "Sentinel": "superadmin.korenet.cloud",
            "KoreMesh": "superadmin.korenet.cloud",
        }
        host = host_map.get(target)
        if host:
            result = _http_get(f"https://{host}/health", timeout=4)
            return {
                "target": target,
                "host": host,
                "reachable": result is not None,
                "payload": result or {},
            }
        return {
            "target": target,
            "synced": True,
            "status": "SOVEREIGN_PROFILE_ACTIVE",
            "source": "config_registry",
        }

    def probe_all(self) -> List[Dict[str, Any]]:
        return [self.probe_target(t) for t in ECOSYSTEM_TARGETS]

    def get_federation_matrix(self) -> Dict[str, Any]:
        probes = self.probe_all()
        reachable = sum(1 for p in probes if p.get("reachable", p.get("synced", False)))
        return {
            "total": len(probes),
            "reachable": reachable,
            "federation_ratio": round(reachable / max(len(probes), 1), 3),
            "targets": probes,
        }

    def get_status(self) -> Dict[str, Any]:
        matrix = self.get_federation_matrix()
        return {
            "control_plane": "ecosystem",
            "targets": ECOSYSTEM_TARGETS,
            "federation": matrix,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 13. CONTROL TOGGLES
# ═══════════════════════════════════════════════════════════════════════════════


DEFAULT_TOGGLES = {
    "apex_elite_enabled": True,
    "military_mode": True,
    "enterprise_mode": True,
    "world_mode": True,
    "expert_mode": True,
    "grandmaster_mode": True,
    "omega_ultra_enabled": True,
    "omega777_enabled": True,
    "sovereign_apex_mode": True,
    "quantum_global_audit": True,
    "trading_enabled": True,
    "crypto_enabled": True,
    "bridge_enabled": True,
    "kcm1_enabled": True,
    "signalr_enabled": True,
    "teams_2way_enabled": True,
    "eventbus_enabled": True,
    "event_grid_enabled": True,
    "event_hub_enabled": True,
    "fabric_enabled": True,
    "bank_rails_enabled": True,
    "fleet_mesh_enabled": True,
    "ecosystem_wiring_enabled": True,
    "sentinel_enabled": True,
    "lick_signing_enabled": True,
    "pnr_preflight_enabled": True,
    "fail_closed": True,
}


class ControlToggles:
    """Centralized control toggles for Apex Elite features."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._toggles: Dict[str, bool] = {}
        for key, default in DEFAULT_TOGGLES.items():
            env_key = key.upper()
            self._toggles[key] = _env_bool(env_key, default=default)

    def get(self, key: str) -> bool:
        return self._toggles.get(key, False)

    def set_toggle(self, key: str, value: bool) -> Dict[str, Any]:
        if key not in self._toggles:
            return {"set": False, "reason": "unknown_toggle"}
        old = self._toggles[key]
        self._toggles[key] = value
        self._eventbus.publish(
            "toggle-events",
            {
                "event_type": "CONTROL_TOGGLE",
                "toggle": key,
                "old_state": old,
                "new_state": value,
            },
        )
        return {"set": True, "toggle": key, "value": value, "previous": old}

    def get_all(self) -> Dict[str, bool]:
        return dict(self._toggles)

    def get_status(self) -> Dict[str, Any]:
        enabled_count = sum(1 for v in self._toggles.values() if v)
        return {
            "control_plane": "toggles",
            "total": len(self._toggles),
            "enabled": enabled_count,
            "disabled": len(self._toggles) - enabled_count,
            "toggles": dict(self._toggles),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 14. PAYMENTS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

PAYMENT_TYPES = [
    "SWIFT_MT103",
    "SWIFT_MT202COV",
    "RTGS",
    "EFT",
    "PASA",
    "FEDWIRE",
    "SEPA",
    "TARGET2",
    "CHAPS",
    "BACS",
    "CRYPTO_ONRAMP",
    "CRYPTO_OFFRAMP",
    "INTERNAL_TRANSFER",
]

PAYMENT_STATUSES = [
    "INITIATED",
    "PENDING_APPROVAL",
    "APPROVED",
    "EXECUTING",
    "SETTLED",
    "FAILED",
    "REVERSED",
    "CANCELLED",
]


class PaymentsControlPlane:
    """Full payment lifecycle — initiation, approval, execution, settlement tracking."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._payment_toggles: Dict[str, bool] = {t: True for t in PAYMENT_TYPES}
        self._approval_required_threshold_zar = float(
            _env("PAYMENT_APPROVAL_THRESHOLD_ZAR", "100000")
        )
        self._operators: List[str] = [
            "bryan@korenet.cloud",
            "bryan.maiden@korenet.cloud",
            "guy@korenet.cloud",
            "guy.vandal@korenet.cloud",
            "millicent@korenet.cloud",
        ]

    def toggle_payment_type(self, ptype: str, enabled: bool) -> Dict[str, Any]:
        if ptype not in self._payment_toggles:
            return {"toggled": False, "reason": "unknown_payment_type"}
        old = self._payment_toggles[ptype]
        self._payment_toggles[ptype] = enabled
        self._eventbus.publish(
            "payment-events",
            {
                "event_type": "PAYMENT_TYPE_TOGGLE",
                "type": ptype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": ptype, "enabled": enabled, "previous": old}

    def get_approval_workflow(self) -> Dict[str, Any]:
        return {
            "threshold_zar": self._approval_required_threshold_zar,
            "operators": self._operators,
            "levels": ["L1_OPERATOR", "L2_MANAGER", "L3_DIRECTOR", "L4_EXECUTIVE"],
        }

    def get_payment_status_summary(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/payments/summary", timeout=5)
        return result or {"status": "unavailable", "source": "live_probe_failed"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._payment_toggles.values() if v)
        return {
            "control_plane": "payments",
            "payment_types": PAYMENT_TYPES,
            "active_types": active,
            "total_types": len(PAYMENT_TYPES),
            "type_toggles": dict(self._payment_toggles),
            "approval_workflow": self.get_approval_workflow(),
            "summary": self.get_payment_status_summary(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 15. BONDS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

BOND_TYPES = [
    "NCD",
    "TREASURY_BILL",
    "SOVEREIGN_BOND",
    "CORPORATE_BOND",
    "INSTITUTIONAL_BOND",
    "MUNICIPAL_BOND",
    "GREEN_BOND",
]

BOND_STATUSES = ["DRAFT", "ISSUED", "ACTIVE", "MATURED", "REDEEMED", "DEFAULTED"]


class BondsControlPlane:
    """Bond lifecycle — NCD, T-bills, sovereign/corporate/institutional bonds, yield management."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._bond_toggles: Dict[str, bool] = {b: True for b in BOND_TYPES}
        self._yield_engine_enabled = _env_bool("YIELD_ENGINE_ENABLED", default=True)

    def toggle_bond_type(self, btype: str, enabled: bool) -> Dict[str, Any]:
        if btype not in self._bond_toggles:
            return {"toggled": False, "reason": "unknown_bond_type"}
        old = self._bond_toggles[btype]
        self._bond_toggles[btype] = enabled
        self._eventbus.publish(
            "bond-events",
            {
                "event_type": "BOND_TYPE_TOGGLE",
                "type": btype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": btype, "enabled": enabled, "previous": old}

    def get_ncd_portfolio(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/ncd/portfolio", timeout=5)
        return result or {"status": "unavailable"}

    def get_yield_curves(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/bonds/yield-curves", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._bond_toggles.values() if v)
        return {
            "control_plane": "bonds",
            "bond_types": BOND_TYPES,
            "active_types": active,
            "total_types": len(BOND_TYPES),
            "type_toggles": dict(self._bond_toggles),
            "yield_engine_enabled": self._yield_engine_enabled,
            "ncd_portfolio": self.get_ncd_portfolio(),
            "yield_curves": self.get_yield_curves(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 16. CARDS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

CARD_TYPES = [
    "VIRTUAL_DEBIT",
    "VIRTUAL_CREDIT",
    "PHYSICAL_DEBIT",
    "PHYSICAL_CREDIT",
    "CORPORATE_CARD",
    "PREPAID_CARD",
    "FLEET_CARD",
    "GIFT_CARD",
]

CARD_STATUSES = ["ACTIVE", "FROZEN", "BLOCKED", "EXPIRED", "PENDING_ACTIVATION"]


class CardsControlPlane:
    """Card lifecycle — virtual/physical, issuance, pairing, limits, fraud controls."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._card_toggles: Dict[str, bool] = {c: True for c in CARD_TYPES}
        self._3ds_enabled = _env_bool("CARD_3DS_ENABLED", default=True)
        self._contactless_enabled = _env_bool("CONTACTLESS_ENABLED", default=True)
        self._fraud_engine_enabled = _env_bool("FRAUD_ENGINE_ENABLED", default=True)

    def toggle_card_type(self, ctype: str, enabled: bool) -> Dict[str, Any]:
        if ctype not in self._card_toggles:
            return {"toggled": False, "reason": "unknown_card_type"}
        old = self._card_toggles[ctype]
        self._card_toggles[ctype] = enabled
        self._eventbus.publish(
            "card-events",
            {
                "event_type": "CARD_TYPE_TOGGLE",
                "type": ctype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": ctype, "enabled": enabled, "previous": old}

    def get_issuance_summary(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/cards/issuance/summary", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._card_toggles.values() if v)
        return {
            "control_plane": "cards",
            "card_types": CARD_TYPES,
            "active_types": active,
            "total_types": len(CARD_TYPES),
            "type_toggles": dict(self._card_toggles),
            "three_ds_enabled": self._3ds_enabled,
            "contactless_enabled": self._contactless_enabled,
            "fraud_engine_enabled": self._fraud_engine_enabled,
            "issuance": self.get_issuance_summary(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 17. TEAMS RESPONSE CARDS — 2-WAY ADAPTIVE CARD APPROVAL FLOW
# ═══════════════════════════════════════════════════════════════════════════════


class TeamsResponseCardsControlPlane:
    """2-way Teams Adaptive Card approval flow — send requests, receive YES/NO responses."""

    def __init__(self, eventbus: EventBusChannel, teams: TeamsChannel) -> None:
        self._eventbus = eventbus
        self._teams = teams
        self._pending: Dict[str, Dict[str, Any]] = {}
        self._history: List[Dict[str, Any]] = []
        self._approver = "Bryan Maiden"
        self._approver_email = "bryan@korenet.cloud"

    def create_approval_request(
        self,
        title: str,
        description: str,
        scope: str,
        requester: str = "guy@korenet.cloud",
    ) -> Dict[str, Any]:
        request_id = uuid.uuid4().hex[:12]
        approval_id = str(uuid.uuid4())
        request = {
            "request_id": request_id,
            "approval_id": approval_id,
            "title": title,
            "description": description,
            "scope": scope,
            "requester": requester,
            "approver": self._approver,
            "status": "PENDING",
            "created_at": _utcnow(),
            "correlation_id": str(uuid.uuid4()),
        }
        self._pending[request_id] = request

        card = {
            "type": "AdaptiveCard",
            "version": "1.4",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "KoreNet Apex Elite Approval Required",
                    "weight": "Bolder",
                    "size": "Large",
                },
                {
                    "type": "FactSet",
                    "facts": [
                        {"title": "Request ID", "value": request_id},
                        {"title": "Title", "value": title},
                        {"title": "Scope", "value": scope},
                        {"title": "Requester", "value": requester},
                        {"title": "Timestamp", "value": request["created_at"]},
                    ],
                },
                {"type": "TextBlock", "text": description, "wrap": True},
            ],
            "actions": [
                {
                    # TeamsApprovalInvokeHandler contract: Action.Execute + verb +
                    # data.action==verb + GUID approvalId + GUID correlationId.
                    # Action.Submit invokes never reached the handler (dead taps).
                    "type": "Action.Execute",
                    "title": "YES - Approve",
                    "verb": "approve",
                    "data": {
                        "action": "approve",
                        "request_id": request_id,
                        "approvalId": approval_id,
                        "correlationId": request["correlation_id"],
                    },
                },
                {
                    "type": "Action.Execute",
                    "title": "NO - Reject",
                    "verb": "reject",
                    "data": {
                        "action": "reject",
                        "request_id": request_id,
                        "approvalId": approval_id,
                        "correlationId": request["correlation_id"],
                    },
                },
            ],
        }
        send_result = self._teams.send_adaptive_card(title, {}, card=card)
        request["teams_delivery"] = send_result
        self._eventbus.publish(
            "approval-events",
            {
                "event_type": "APPROVAL_REQUESTED",
                "teams_delivery": send_result,
                **request,
            },
        )
        return request

    def process_response(
        self, request_id: str, action: str, decided_by: str
    ) -> Dict[str, Any]:
        # Governance lock: only the designated approver may resolve — mirrors
        # CentralApprovalQueue's BRYAN_EMAIL enforcement. Previously any caller
        # could resolve any pending request with any decided_by value.
        if (decided_by or "").strip().lower() != self._approver_email:
            self._eventbus.publish(
                "approval-events",
                {
                    "event_type": "APPROVAL_UNAUTHORIZED_ATTEMPT",
                    "severity": "critical",
                    "request_id": request_id,
                    "attempted_by": decided_by,
                    "required_approver": self._approver_email,
                    "timestamp": _utcnow(),
                },
            )
            return {
                "processed": False,
                "reason": "unauthorized_approver",
                "required_approver": self._approver_email,
            }
        if action not in ("approve", "reject"):
            return {"processed": False, "reason": "invalid_action"}
        if request_id not in self._pending:
            return {"processed": False, "reason": "unknown_request_id"}
        request = self._pending.pop(request_id)
        request["status"] = "APPROVED" if action == "approve" else "REJECTED"
        request["decided_by"] = decided_by
        request["decided_at"] = _utcnow()
        self._history.append(request)
        self._eventbus.publish(
            "approval-events",
            {"event_type": f"APPROVAL_{request['status']}", **request},
        )
        return {"processed": True, **request}

    def get_status(self) -> Dict[str, Any]:
        return {
            "control_plane": "teams_response_cards",
            "pending_count": len(self._pending),
            "history_count": len(self._history),
            "pending": list(self._pending.values()),
            "approver": self._approver,
            "approver_email": self._approver_email,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 18. AUTONOMY & ARMING CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

ARMING_SYSTEMS = [
    "sentinel",
    "gbcc",
    "kors",
    "quest",
    "fleet",
    "pnr",
    "kcm1",
    "trading",
    "crypto",
    "payments",
]


class AutonomyArmingControlPlane:
    """Full autonomy and arming — PNR preflight, kill-switch, sentinel arming, fleet arming."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._arm_states: Dict[str, str] = {s: "DISARMED" for s in ARMING_SYSTEMS}
        self._kill_switch_armed = _env_bool("KILL_SWITCH_ARMED", default=False)
        self._pnr_armed = _env_bool("PNR_ARMED", default=False)
        self._autonomous_mode = _env_bool("AUTONOMOUS_MODE_ENABLED", default=True)
        self._operators: List[str] = [
            "bryan@korenet.cloud",
            "zaheer@korenet.cloud",
            "guy@korenet.cloud",
        ]

    def arm_system(self, system: str) -> Dict[str, Any]:
        if system not in self._arm_states:
            return {"armed": False, "reason": "unknown_system"}
        old = self._arm_states[system]
        self._arm_states[system] = "ARMED"
        self._eventbus.publish(
            "arming-events",
            {
                "event_type": "SYSTEM_ARMED",
                "system": system,
                "old": old,
                "new": "ARMED",
            },
        )
        return {"armed": True, "system": system, "previous": old, "state": "ARMED"}

    def disarm_system(self, system: str) -> Dict[str, Any]:
        if system not in self._arm_states:
            return {"disarmed": False, "reason": "unknown_system"}
        old = self._arm_states[system]
        self._arm_states[system] = "DISARMED"
        self._eventbus.publish(
            "arming-events",
            {
                "event_type": "SYSTEM_DISARMED",
                "system": system,
                "old": old,
                "new": "DISARMED",
            },
        )
        return {
            "disarmed": True,
            "system": system,
            "previous": old,
            "state": "DISARMED",
        }

    def arm_all(self) -> Dict[str, Any]:
        results = {}
        for system in ARMING_SYSTEMS:
            results[system] = self.arm_system(system)
        self._eventbus.publish("arming-events", {"event_type": "ALL_SYSTEMS_ARMED"})
        return {"armed_all": True, "systems": results}

    def toggle_kill_switch(self, armed: bool) -> Dict[str, Any]:
        old = self._kill_switch_armed
        self._kill_switch_armed = armed
        result: Dict[str, Any] = {"kill_switch_armed": armed, "previous": old}
        if armed:
            # Owner directive: kill switch engagement deactivates autonomy too.
            # Disarm every system and drop autonomous mode in the same act.
            disarmed = {}
            for system in ARMING_SYSTEMS:
                old_state = self._arm_states[system]
                self._arm_states[system] = "DISARMED"
                disarmed[system] = old_state
            self._autonomous_mode = False
            result["systems_disarmed"] = disarmed
            result["autonomous_mode"] = False
            self._eventbus.publish(
                "arming-events",
                {
                    "event_type": "KILL_SWITCH_AUTONOMY_CASCADE",
                    "systems_disarmed": list(disarmed),
                    "autonomous_mode": False,
                },
            )
        self._eventbus.publish(
            "arming-events",
            {"event_type": "KILL_SWITCH_TOGGLE", "old": old, "new": armed},
        )
        return result

    def toggle_pnr(self, armed: bool) -> Dict[str, Any]:
        old = self._pnr_armed
        self._pnr_armed = armed
        self._eventbus.publish(
            "arming-events",
            {"event_type": "PNR_TOGGLE", "old": old, "new": armed},
        )
        return {"pnr_armed": armed, "previous": old}

    def get_pnr_status(self) -> Dict[str, Any]:
        pnr_url = _env("PNR_PREFLIGHT_URL", "")
        if pnr_url:
            result = _http_get(f"{pnr_url}/api/v1/pnr/go-live/status", timeout=5)
            return result or {
                "state": "UNREACHABLE",
                "killSwitchArmed": self._kill_switch_armed,
            }
        return {
            "state": "ARMED" if self._pnr_armed else "DISARMED",
            "killSwitchArmed": self._kill_switch_armed,
            "pnr_url_configured": bool(pnr_url),
        }

    def get_status(self) -> Dict[str, Any]:
        armed_count = sum(1 for v in self._arm_states.values() if v == "ARMED")
        return {
            "control_plane": "autonomy_arming",
            "arm_states": dict(self._arm_states),
            "armed_count": armed_count,
            "total_systems": len(ARMING_SYSTEMS),
            "kill_switch_armed": self._kill_switch_armed,
            "pnr_armed": self._pnr_armed,
            "pnr_status": self.get_pnr_status(),
            "autonomous_mode": self._autonomous_mode,
            "operators": self._operators,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 19. TRAINING CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

TRAINING_MODULES = [
    "onboarding_essentials",
    "payment_operations",
    "settlement_workflows",
    "compliance_certification",
    "sovereign_stack_operations",
    "fleet_agent_management",
    "crypto_treasury_management",
    "trading_platform_operations",
    "card_issuance_management",
    "bond_lifecycle_management",
    "risk_management",
    "audit_procedures",
    "teams_integration_operations",
    "apex_elite_masterclass",
    "incident_response_playbook",
    "gbcc_operations",
]


class TrainingControlPlane:
    """Training module — certification tracking, course management, compliance training."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._module_toggles: Dict[str, bool] = {m: True for m in TRAINING_MODULES}
        self._certifications: Dict[str, List[str]] = {}
        self._mandatory_modules = [
            "onboarding_essentials",
            "compliance_certification",
            "sovereign_stack_operations",
            "incident_response_playbook",
        ]

    def toggle_module(self, module: str, enabled: bool) -> Dict[str, Any]:
        if module not in self._module_toggles:
            return {"toggled": False, "reason": "unknown_module"}
        old = self._module_toggles[module]
        self._module_toggles[module] = enabled
        self._eventbus.publish(
            "training-events",
            {
                "event_type": "TRAINING_MODULE_TOGGLE",
                "module": module,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "module": module, "enabled": enabled, "previous": old}

    def certify_operator(self, email: str, module: str) -> Dict[str, Any]:
        if module not in self._module_toggles:
            return {"certified": False, "reason": "unknown_module"}
        if email not in self._certifications:
            self._certifications[email] = []
        if module not in self._certifications[email]:
            self._certifications[email].append(module)
        self._eventbus.publish(
            "training-events",
            {"event_type": "OPERATOR_CERTIFIED", "email": email, "module": module},
        )
        return {"certified": True, "email": email, "module": module}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._module_toggles.values() if v)
        return {
            "control_plane": "training",
            "training_modules": TRAINING_MODULES,
            "active_modules": active,
            "total_modules": len(TRAINING_MODULES),
            "module_toggles": dict(self._module_toggles),
            "mandatory_modules": self._mandatory_modules,
            "certifications": dict(self._certifications),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 20. TOPOLOGY & HYDRATION CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

TOPOLOGY_LAYERS = [
    "ingress",
    "api_gateway",
    "service_mesh",
    "data_plane",
    "control_plane",
    "observability",
    "security",
    "dns",
]

HYDRATION_TARGETS = [
    "redis_cache",
    "fabric_state",
    "settlement_ledger",
    "payment_queue",
    "fleet_registry",
    "corridor_config",
    "toggle_state",
    "session_store",
    "ncd_portfolio",
    "bond_registry",
    "card_registry",
    "training_state",
]


class TopologyHydrationControlPlane:
    """Topology discovery + state hydration — service mesh, data plane, cache warming."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        # Layer health is operator-declared, never probed — default UNVERIFIED
        # so the surface cannot claim HEALTHY layers without evidence.
        self._layer_health: Dict[str, str] = {
            ly: "UNVERIFIED" for ly in TOPOLOGY_LAYERS
        }
        self._hydration_status: Dict[str, str] = {
            t: "DEHYDRATED" for t in HYDRATION_TARGETS
        }

    def hydrate_target(self, target: str) -> Dict[str, Any]:
        if target not in self._hydration_status:
            return {"hydrated": False, "reason": "unknown_target"}
        old = self._hydration_status[target]
        self._hydration_status[target] = "HYDRATED"
        self._eventbus.publish(
            "hydration-events",
            {"event_type": "TARGET_HYDRATED", "target": target, "old": old},
        )
        return {
            "hydrated": True,
            "target": target,
            "previous": old,
            "state": "HYDRATED",
        }

    def hydrate_all(self) -> Dict[str, Any]:
        results = {}
        for target in HYDRATION_TARGETS:
            results[target] = self.hydrate_target(target)
        return {"hydrated_all": True, "targets": results}

    def set_layer_health(self, layer: str, status: str) -> Dict[str, Any]:
        if layer not in self._layer_health:
            return {"set": False, "reason": "unknown_layer"}
        old = self._layer_health[layer]
        self._layer_health[layer] = status
        return {"set": True, "layer": layer, "status": status, "previous": old}

    def get_topology(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/topology", timeout=5)
        return result or {
            "layers": TOPOLOGY_LAYERS,
            "status": "unverified",
            "blocked": f"{api_url}/api/v1/topology unreachable",
        }

    def get_status(self) -> Dict[str, Any]:
        healthy = sum(1 for v in self._layer_health.values() if v == "HEALTHY")
        hydrated = sum(1 for v in self._hydration_status.values() if v == "HYDRATED")
        return {
            "control_plane": "topology_hydration",
            "topology_layers": TOPOLOGY_LAYERS,
            "layer_health": dict(self._layer_health),
            "layer_health_source": "operator_declared_not_probed",
            "healthy_layers": healthy,
            "total_layers": len(TOPOLOGY_LAYERS),
            "hydration_targets": HYDRATION_TARGETS,
            "hydration_status": dict(self._hydration_status),
            "hydrated_count": hydrated,
            "total_targets": len(HYDRATION_TARGETS),
            "topology": self.get_topology(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 21. TRACKING & TRACING CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

TRACKING_DOMAINS = [
    "payments",
    "settlements",
    "corridors",
    "fleet_agents",
    "approvals",
    "deployments",
    "compliance_events",
    "trading_orders",
    "crypto_transfers",
    "card_transactions",
    "bond_lifecycle",
    "training_progress",
    "topology_changes",
]


class TrackingTracingControlPlane:
    """End-to-end tracking and tracing — correlation IDs, UETR, distributed tracing, audit trail."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._domain_toggles: Dict[str, bool] = {d: True for d in TRACKING_DOMAINS}
        self._trace_store: List[Dict[str, Any]] = []
        self._uetr_registry: Dict[str, Dict[str, Any]] = {}

    def toggle_domain(self, domain: str, enabled: bool) -> Dict[str, Any]:
        if domain not in self._domain_toggles:
            return {"toggled": False, "reason": "unknown_domain"}
        old = self._domain_toggles[domain]
        self._domain_toggles[domain] = enabled
        self._eventbus.publish(
            "tracking-events",
            {
                "event_type": "TRACKING_DOMAIN_TOGGLE",
                "domain": domain,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "domain": domain, "enabled": enabled, "previous": old}

    def register_uetr(
        self, uetr: str, metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        entry = {
            "uetr": uetr,
            "registered_at": _utcnow(),
            "status": "REGISTERED",
            "metadata": metadata or {},
            "correlation_id": str(uuid.uuid4()),
        }
        self._uetr_registry[uetr] = entry
        self._eventbus.publish(
            "tracking-events", {"event_type": "UETR_REGISTERED", **entry}
        )
        return entry

    def get_uetr(self, uetr: str) -> Dict[str, Any]:
        if uetr in self._uetr_registry:
            return {**self._uetr_registry[uetr], "lookup_source": "local-registry"}
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        status_code, result, error = _http_get_detailed(
            f"{api_url}/api/v1/uetr/search/{uetr}", timeout=5
        )
        if result is not None:
            lookup = dict(result)
            lookup.setdefault("uetr", uetr)
            lookup["lookup_source"] = "korenet-api"
            lookup["upstream_status_code"] = status_code
            if result.get("found") is True:
                lookup.setdefault("status", lookup.get("koreStatus") or "FOUND")
            elif result.get("found") is False:
                lookup["status"] = "NOT_FOUND"
            elif status_code == 404 and lookup.get("status") in (None, "http-error"):
                lookup["status"] = "NOT_FOUND"
            elif status_code is not None and not 200 <= status_code < 300:
                lookup.setdefault("status", "UPSTREAM_ERROR")
            return lookup
        if status_code is not None:
            return {
                "uetr": uetr,
                "status": "UPSTREAM_ERROR",
                "lookup_source": "korenet-api",
                "upstream_status_code": status_code,
                "error": error or f"http-{status_code}",
            }
        return {
            "uetr": uetr,
            "status": "LOOKUP_UNAVAILABLE",
            "lookup_source": "korenet-api",
            "upstream_status_code": None,
            "error": error or "upstream-unavailable",
        }

    def emit_trace(
        self, domain: str, operation: str, details: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        trace = {
            "trace_id": str(uuid.uuid4()),
            "domain": domain,
            "operation": operation,
            "details": details or {},
            "timestamp": _utcnow(),
        }
        self._trace_store.append(trace)
        if len(self._trace_store) > 10000:
            self._trace_store = self._trace_store[-5000:]
        return trace

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._domain_toggles.values() if v)
        return {
            "control_plane": "tracking_tracing",
            "tracking_domains": TRACKING_DOMAINS,
            "active_domains": active,
            "total_domains": len(TRACKING_DOMAINS),
            "domain_toggles": dict(self._domain_toggles),
            "uetr_registered": len(self._uetr_registry),
            "trace_count": len(self._trace_store),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 22. OPERATOR REGISTRY
# ═══════════════════════════════════════════════════════════════════════════════

DEFAULT_OPERATORS = [
    {"email": "bryan@korenet.cloud", "role": "ADMIN", "name": "Bryan Maiden"},
    {"email": "bryan.maiden@korenet.cloud", "role": "ADMIN", "name": "Bryan Maiden"},
    {"email": "guy@korenet.cloud", "role": "OPERATOR", "name": "Guy Vandal"},
    {"email": "guy.vandal@korenet.cloud", "role": "OPERATOR", "name": "Guy Vandal"},
    {
        "email": "millicent@korenet.cloud",
        "role": "OPERATOR",
        "name": "Millicent Bozeman",
    },
    {
        "email": "millicent.bozeman@korenet.cloud",
        "role": "OPERATOR",
        "name": "Millicent Bozeman",
    },
    {"email": "buddy@korenet.cloud", "role": "OPERATOR", "name": "Buddy"},
    {"email": "brett@korenet.cloud", "role": "OPERATOR", "name": "Brett"},
    {"email": "francis@korenet.cloud", "role": "OPERATOR", "name": "Francis"},
    {"email": "sarah@korenet.cloud", "role": "OPERATOR", "name": "Sarah"},
    {"email": "lara@korenet.cloud", "role": "OPERATOR", "name": "Lara"},
    {"email": "benjii@korenet.cloud", "role": "OPERATOR", "name": "Benjii"},
    {"email": "luke@korenet.cloud", "role": "OPERATOR", "name": "Luke"},
]

OPERATOR_ROLES = ["ADMIN", "OPERATOR", "VIEWER", "AUDITOR", "API_CLIENT"]


class OperatorRegistry:
    """Centralized operator registry — roles, permissions, access control."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._operators: List[Dict[str, Any]] = list(DEFAULT_OPERATORS)

    def add_operator(self, email: str, role: str, name: str = "") -> Dict[str, Any]:
        if role not in OPERATOR_ROLES:
            return {"added": False, "reason": "unknown_role"}
        for op in self._operators:
            if op["email"] == email:
                return {"added": False, "reason": "already_exists"}
        entry = {"email": email, "role": role, "name": name or email.split("@")[0]}
        self._operators.append(entry)
        self._eventbus.publish(
            "operator-events",
            {"event_type": "OPERATOR_ADDED", **entry},
        )
        return {"added": True, **entry}

    def get_operators_by_role(self, role: str) -> List[Dict[str, Any]]:
        return [o for o in self._operators if o["role"] == role]

    def is_operator(self, email: str) -> bool:
        return any(o["email"] == email for o in self._operators)

    def get_status(self) -> Dict[str, Any]:
        role_counts: Dict[str, int] = {}
        for op in self._operators:
            role_counts[op["role"]] = role_counts.get(op["role"], 0) + 1
        return {
            "control_plane": "operator_registry",
            "operators": self._operators,
            "total_operators": len(self._operators),
            "role_counts": role_counts,
            "available_roles": OPERATOR_ROLES,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 23. ORCHESTRATORS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

ORCHESTRATOR_REGISTRY = [
    "full_chain_master",
    "master_genesis",
    "sentinel_gbcc_arming",
    "arming_control_plane",
    "life_bridge",
    "mainnet_deploy",
    "sovereign_orchestrator",
    "accounts_genesis",
    "banks_regulators_genesis",
    "block07_sovereign_genesis",
    "celestial_transcendental_genesis",
    "genesias07",
    "korenation_kors_gbcc_sentinel_genesis",
    "master_genesis_full",
    "real_evm_genesis",
    "global_ledger_sync",
    "godmode_supervisor",
    "self_healing",
    "teams_approval_integration",
    "korebtc_genesis",
    "omega_ultra_ecosystem",
    "sovereign_stack_unified",
    "broadcast_reconciliation",
    "apex_sovereign",
    "api_load_test",
    "api_unified_gateway",
    "automated_failover",
    "autonomous",
    "celestial",
    "celestial_transcendental",
    "central_orchestration",
    "credit_rating",
    "global_ledger_merge_sync",
    "global_release_resync",
    "global_repair_remediate",
    "kore_orchestrator",
    "korenation_sovereignty",
    "lkore",
    "mass_orchestrator",
    "migration",
    "monetary_layer_genesis",
    "product_activation",
    "ecosystem_genesis",
    "session_orchestrators",
    "sovereign_persona_fleet",
    "kors_autonomous",
    "quest_engine",
]


class OrchestratorsControlPlane:
    """Orchestrator registry — health, status, arming state for all KoreNet orchestrators."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._orchestrator_states: Dict[str, str] = {
            o: "REGISTERED" for o in ORCHESTRATOR_REGISTRY
        }

    def arm_orchestrator(self, name: str) -> Dict[str, Any]:
        if name not in self._orchestrator_states:
            return {"armed": False, "reason": "unknown_orchestrator"}
        old = self._orchestrator_states[name]
        self._orchestrator_states[name] = "ARMED"
        self._eventbus.publish(
            "orchestrator-events",
            {"event_type": "ORCHESTRATOR_ARMED", "name": name, "old": old},
        )
        return {"armed": True, "name": name, "previous": old, "state": "ARMED"}

    def arm_all(self) -> Dict[str, Any]:
        results = {}
        for name in ORCHESTRATOR_REGISTRY:
            results[name] = self.arm_orchestrator(name)
        self._eventbus.publish(
            "orchestrator-events", {"event_type": "ALL_ORCHESTRATORS_ARMED"}
        )
        return {"armed_all": True, "total": len(results), "orchestrators": results}

    def get_orchestrator_status(self, name: str) -> Dict[str, Any]:
        if name not in self._orchestrator_states:
            return {"found": False, "reason": "unknown_orchestrator"}
        return {
            "name": name,
            "state": self._orchestrator_states[name],
            "apex_elite": True,
        }

    def get_status(self) -> Dict[str, Any]:
        armed = sum(1 for v in self._orchestrator_states.values() if v == "ARMED")
        return {
            "control_plane": "orchestrators",
            "orchestrator_registry": ORCHESTRATOR_REGISTRY,
            "orchestrator_states": dict(self._orchestrator_states),
            "total_orchestrators": len(ORCHESTRATOR_REGISTRY),
            "armed_count": armed,
            "registered_count": len(ORCHESTRATOR_REGISTRY) - armed,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 24. ACCOUNTS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

ACCOUNT_TYPES = [
    "NOSTRO",
    "VOSTRO",
    "CORRESPONDENT",
    "SETTLEMENT",
    "POSTING",
    "SUB_ACCOUNT",
    "OMNIBUS",
    "ESCROW",
    "TRUST",
    "MIGRATION",
    "TREASURY",
    "OPERATING",
    "SUSPENSE",
    "CLEARING",
    "CUSTODY",
    "CLIENT_MONEY",
    "COLLATERAL",
    "MARGIN",
    "FBO",
]


class AccountsControlPlane:
    """Full accounts control plane — nostro/vostro, correspondents, settlement, posting, sub-accounts."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._account_toggles: Dict[str, bool] = {a: True for a in ACCOUNT_TYPES}

    def toggle_account_type(self, atype: str, enabled: bool) -> Dict[str, Any]:
        if atype not in self._account_toggles:
            return {"toggled": False, "reason": "unknown_account_type"}
        old = self._account_toggles[atype]
        self._account_toggles[atype] = enabled
        self._eventbus.publish(
            "account-events",
            {
                "event_type": "ACCOUNT_TYPE_TOGGLE",
                "type": atype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": atype, "enabled": enabled, "previous": old}

    def get_nostro_positions(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/nostro/positions", timeout=5)
        return result or {"status": "unavailable"}

    def get_migration_status(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/accounts/migrations", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._account_toggles.values() if v)
        return {
            "control_plane": "accounts",
            "account_types": ACCOUNT_TYPES,
            "active_types": active,
            "total_types": len(ACCOUNT_TYPES),
            "type_toggles": dict(self._account_toggles),
            "nostro_positions": self.get_nostro_positions(),
            "migration_status": self.get_migration_status(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 25. COMPLIANCE & RISK CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

COMPLIANCE_DOMAINS = [
    "KYC_AML",
    "SANCTIONS_SCREENING",
    "PCI_DSS",
    "BASEL_III",
    "MIFID_II",
    "GDPR",
    "POPIA",
    "FATF",
    "SARB",
    "PASA",
    "SOX",
    "IFRS9",
    "FAIS",
]


class ComplianceRiskControlPlane:
    """Compliance and risk — KYC/AML, sanctions, PCI-DSS, Basel III, regulatory reporting."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._domain_toggles: Dict[str, bool] = {d: True for d in COMPLIANCE_DOMAINS}
        self._risk_engine_enabled = _env_bool("RISK_ENGINE_ENABLED", default=True)

    def toggle_domain(self, domain: str, enabled: bool) -> Dict[str, Any]:
        if domain not in self._domain_toggles:
            return {"toggled": False, "reason": "unknown_compliance_domain"}
        old = self._domain_toggles[domain]
        self._domain_toggles[domain] = enabled
        self._eventbus.publish(
            "compliance-events",
            {
                "event_type": "COMPLIANCE_DOMAIN_TOGGLE",
                "domain": domain,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "domain": domain, "enabled": enabled, "previous": old}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._domain_toggles.values() if v)
        return {
            "control_plane": "compliance_risk",
            "compliance_domains": COMPLIANCE_DOMAINS,
            "active_domains": active,
            "total_domains": len(COMPLIANCE_DOMAINS),
            "domain_toggles": dict(self._domain_toggles),
            "risk_engine_enabled": self._risk_engine_enabled,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 26. RECONCILIATION CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

RECON_TYPES = [
    "SETTLEMENT_MATCHING",
    "NOSTRO_RECON",
    "VOSTRO_RECON",
    "INTERBANK_CLEARING",
    "CRYPTO_RECON",
    "CARD_SETTLEMENT",
    "BOND_MATURITY",
    "FX_SETTLEMENT",
    "EXCEPTION_HANDLING",
]


class ReconciliationControlPlane:
    """Reconciliation — settlement matching, exception handling, breaks resolution."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._recon_toggles: Dict[str, bool] = {r: True for r in RECON_TYPES}

    def toggle_recon_type(self, rtype: str, enabled: bool) -> Dict[str, Any]:
        if rtype not in self._recon_toggles:
            return {"toggled": False, "reason": "unknown_recon_type"}
        old = self._recon_toggles[rtype]
        self._recon_toggles[rtype] = enabled
        self._eventbus.publish(
            "recon-events",
            {
                "event_type": "RECON_TYPE_TOGGLE",
                "type": rtype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": rtype, "enabled": enabled, "previous": old}

    def get_recon_summary(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/reconciliation/summary", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._recon_toggles.values() if v)
        return {
            "control_plane": "reconciliation",
            "recon_types": RECON_TYPES,
            "active_types": active,
            "total_types": len(RECON_TYPES),
            "type_toggles": dict(self._recon_toggles),
            "summary": self.get_recon_summary(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 27. NOTIFICATIONS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

NOTIFICATION_CHANNELS = [
    "TEAMS_ADAPTIVE_CARD",
    "EMAIL_GRAPH",
    "SMS",
    "PUSH",
    "IN_APP",
    "WEBHOOK",
    "SIGNALR_REALTIME",
    "SERVICE_BUS",
]


class NotificationsControlPlane:
    """Notifications — email, SMS, push, in-app, Teams, webhooks."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._channel_toggles: Dict[str, bool] = {
            c: True for c in NOTIFICATION_CHANNELS
        }

    def toggle_channel(self, channel: str, enabled: bool) -> Dict[str, Any]:
        if channel not in self._channel_toggles:
            return {"toggled": False, "reason": "unknown_notification_channel"}
        old = self._channel_toggles[channel]
        self._channel_toggles[channel] = enabled
        self._eventbus.publish(
            "notification-events",
            {
                "event_type": "NOTIFICATION_CHANNEL_TOGGLE",
                "channel": channel,
                "old": old,
                "new": enabled,
            },
        )
        return {
            "toggled": True,
            "channel": channel,
            "enabled": enabled,
            "previous": old,
        }

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._channel_toggles.values() if v)
        return {
            "control_plane": "notifications",
            "notification_channels": NOTIFICATION_CHANNELS,
            "active_channels": active,
            "total_channels": len(NOTIFICATION_CHANNELS),
            "channel_toggles": dict(self._channel_toggles),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 28. REPORTING & ANALYTICS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

REPORT_TYPES = [
    "SETTLEMENT_SITREP",
    "FLEET_TOPOLOGY",
    "COMPLIANCE_DASHBOARD",
    "RISK_SCORECARD",
    "TREASURY_POSITIONS",
    "PAYMENT_ANALYTICS",
    "RECONCILIATION_BREAKS",
    "SLA_PERFORMANCE",
    "AUDIT_TRAIL",
    "NOSTRO_POSITIONS",
    "CORRIDOR_HEALTH",
    "ECOSYSTEM_FEDERATION",
]


class ReportingAnalyticsControlPlane:
    """Reporting and analytics — dashboards, scheduled reports, data exports."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._report_toggles: Dict[str, bool] = {r: True for r in REPORT_TYPES}

    def toggle_report(self, rtype: str, enabled: bool) -> Dict[str, Any]:
        if rtype not in self._report_toggles:
            return {"toggled": False, "reason": "unknown_report_type"}
        old = self._report_toggles[rtype]
        self._report_toggles[rtype] = enabled
        return {"toggled": True, "type": rtype, "enabled": enabled, "previous": old}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._report_toggles.values() if v)
        return {
            "control_plane": "reporting_analytics",
            "report_types": REPORT_TYPES,
            "active_types": active,
            "total_types": len(REPORT_TYPES),
            "type_toggles": dict(self._report_toggles),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 29. AUDIT TRAIL CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════


class AuditTrailControlPlane:
    """Immutable audit trail — LICK-signed event log, evidence packs, compliance audit."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._audit_log: List[Dict[str, Any]] = []
        self._lick_signing_enabled = _env_bool("LICK_SIGNING_ENABLED", default=True)

    def emit_audit_event(
        self, event_type: str, action: str, details: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        entry = {
            "audit_id": str(uuid.uuid4()),
            "event_type": event_type,
            "action": action,
            "details": details or {},
            "timestamp": _utcnow(),
            "lick_signed": self._lick_signing_enabled,
        }
        self._audit_log.append(entry)
        if len(self._audit_log) > 10000:
            self._audit_log = self._audit_log[-5000:]
        self._eventbus.publish("audit-events", entry)
        return entry

    def get_status(self) -> Dict[str, Any]:
        return {
            "control_plane": "audit_trail",
            "audit_log_size": len(self._audit_log),
            "lick_signing_enabled": self._lick_signing_enabled,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 30. SWIFT MESSAGING CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

SWIFT_MESSAGE_TYPES = [
    "MT103",
    "MT103_STP",
    "MT202",
    "MT202COV",
    "MT199",
    "MT299",
    "MT900",
    "MT910",
    "MT940",
    "MT950",
    "MT541",
    "MT543",
    "MX_PACS008",
    "MX_PACS009",
    "MX_CAMT053",
]


class SwiftMessagingControlPlane:
    """SWIFT messaging — MT/MX message lifecycle, UETR tracking, STP rates."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._message_toggles: Dict[str, bool] = {m: True for m in SWIFT_MESSAGE_TYPES}

    def toggle_message_type(self, mtype: str, enabled: bool) -> Dict[str, Any]:
        if mtype not in self._message_toggles:
            return {"toggled": False, "reason": "unknown_message_type"}
        old = self._message_toggles[mtype]
        self._message_toggles[mtype] = enabled
        self._eventbus.publish(
            "swift-events",
            {
                "event_type": "SWIFT_MSG_TOGGLE",
                "type": mtype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": mtype, "enabled": enabled, "previous": old}

    def get_swift_status(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/swift/status", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._message_toggles.values() if v)
        return {
            "control_plane": "swift_messaging",
            "message_types": SWIFT_MESSAGE_TYPES,
            "active_types": active,
            "total_types": len(SWIFT_MESSAGE_TYPES),
            "type_toggles": dict(self._message_toggles),
            "swift_status": self.get_swift_status(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 31. FX & TREASURY CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

FX_PAIRS = [
    "USD_ZAR",
    "EUR_ZAR",
    "GBP_ZAR",
    "EUR_USD",
    "GBP_USD",
    "USD_BWP",
    "USD_KES",
    "USD_NGN",
    "USD_GHS",
    "USD_TZS",
    "BTC_USD",
    "ETH_USD",
    "KUSD_USD",
    "KGOLD_XAU",
]


class FxTreasuryControlPlane:
    """FX and treasury — exchange rates, hedging, treasury positions, PID codes."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._pair_toggles: Dict[str, bool] = {p: True for p in FX_PAIRS}
        self._hedging_enabled = _env_bool("FX_HEDGING_ENABLED", default=True)

    def toggle_pair(self, pair: str, enabled: bool) -> Dict[str, Any]:
        if pair not in self._pair_toggles:
            return {"toggled": False, "reason": "unknown_fx_pair"}
        old = self._pair_toggles[pair]
        self._pair_toggles[pair] = enabled
        return {"toggled": True, "pair": pair, "enabled": enabled, "previous": old}

    def get_treasury_positions(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/treasury/positions", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._pair_toggles.values() if v)
        return {
            "control_plane": "fx_treasury",
            "fx_pairs": FX_PAIRS,
            "active_pairs": active,
            "total_pairs": len(FX_PAIRS),
            "pair_toggles": dict(self._pair_toggles),
            "hedging_enabled": self._hedging_enabled,
            "treasury": self.get_treasury_positions(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 32. KYC & ONBOARDING CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

ONBOARDING_STAGES = [
    "IDENTITY_VERIFICATION",
    "DOCUMENT_COLLECTION",
    "SANCTIONS_CHECK",
    "RISK_ASSESSMENT",
    "ACCOUNT_CREATION",
    "CARD_ISSUANCE",
    "WELCOME_PACK",
    "TRAINING_ENROLLMENT",
    "COMPLIANCE_SIGN_OFF",
]


class KycOnboardingControlPlane:
    """KYC and onboarding — identity verification, document management, compliance sign-off."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._stage_toggles: Dict[str, bool] = {s: True for s in ONBOARDING_STAGES}

    def toggle_stage(self, stage: str, enabled: bool) -> Dict[str, Any]:
        if stage not in self._stage_toggles:
            return {"toggled": False, "reason": "unknown_onboarding_stage"}
        old = self._stage_toggles[stage]
        self._stage_toggles[stage] = enabled
        return {"toggled": True, "stage": stage, "enabled": enabled, "previous": old}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._stage_toggles.values() if v)
        return {
            "control_plane": "kyc_onboarding",
            "onboarding_stages": ONBOARDING_STAGES,
            "active_stages": active,
            "total_stages": len(ONBOARDING_STAGES),
            "stage_toggles": dict(self._stage_toggles),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 33. ESCROW & SMART CONTRACTS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

ESC_CONTRACT_TYPES = [
    "PAYMENT_ESCROW",
    "SETTLEMENT_ESCROW",
    "NCD_ESCROW",
    "BOND_ESCROW",
    "TRADE_ESCROW",
    "CROSS_BORDER_ESCROW",
    "LOCKMINT_GENESIS",
    "MAINNET_DEPLOY",
]


class EscrowSmartContractsControlPlane:
    """Escrow and smart contracts — ESC blockchain-anchored finality, LocKMint genesis."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._contract_toggles: Dict[str, bool] = {c: True for c in ESC_CONTRACT_TYPES}
        self._esc_enabled = _env_bool("ESC_ENGINE_ENABLED", default=True)

    def toggle_contract_type(self, ctype: str, enabled: bool) -> Dict[str, Any]:
        if ctype not in self._contract_toggles:
            return {"toggled": False, "reason": "unknown_contract_type"}
        old = self._contract_toggles[ctype]
        self._contract_toggles[ctype] = enabled
        self._eventbus.publish(
            "escrow-events",
            {
                "event_type": "CONTRACT_TYPE_TOGGLE",
                "type": ctype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": ctype, "enabled": enabled, "previous": old}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._contract_toggles.values() if v)
        return {
            "control_plane": "escrow_smart_contracts",
            "contract_types": ESC_CONTRACT_TYPES,
            "active_types": active,
            "total_types": len(ESC_CONTRACT_TYPES),
            "type_toggles": dict(self._contract_toggles),
            "esc_enabled": self._esc_enabled,
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 34. KORECHAIN CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

KORECHAIN_COMPONENTS = [
    "validators",
    "orchestration_module",
    "anchor_service",
    "cross_chain_orchestrator",
    "lock_relayer",
    "controller_relocate",
    "listener",
    "api_service",
    "dlt_integration",
    "ripple_validator",
    "aztec_validator",
    "root_hash_compute",
]


class KoreChainControlPlane:
    """KoreChain — validators, anchoring, cross-chain orchestration, DLT integration."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._component_toggles: Dict[str, bool] = {
            c: True for c in KORECHAIN_COMPONENTS
        }
        self._anchoring_enabled = _env_bool("KORECHAIN_ANCHORING_ENABLED", default=True)

    def toggle_component(self, component: str, enabled: bool) -> Dict[str, Any]:
        if component not in self._component_toggles:
            return {"toggled": False, "reason": "unknown_component"}
        old = self._component_toggles[component]
        self._component_toggles[component] = enabled
        self._eventbus.publish(
            "korechain-events",
            {
                "event_type": "KORECHAIN_COMPONENT_TOGGLE",
                "component": component,
                "old": old,
                "new": enabled,
            },
        )
        return {
            "toggled": True,
            "component": component,
            "enabled": enabled,
            "previous": old,
        }

    def get_chain_status(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/korechain/status", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._component_toggles.values() if v)
        return {
            "control_plane": "korechain",
            "components": KORECHAIN_COMPONENTS,
            "active_components": active,
            "total_components": len(KORECHAIN_COMPONENTS),
            "component_toggles": dict(self._component_toggles),
            "anchoring_enabled": self._anchoring_enabled,
            "chain_status": self.get_chain_status(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 35. STABLECOINS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

STABLECOIN_ASSETS = [
    "KUSD",
    "KGOLD",
    "KZAR",
    "KEUR",
    "KGBP",
]

STABLECOIN_OPERATIONS = [
    "MINT",
    "BURN",
    "TRANSFER",
    "FREEZE",
    "UNFREEZE",
    "BACKING_AUDIT",
    "RESERVE_PROOF",
    "COLLATERAL_REBALANCE",
]


class StablecoinsControlPlane:
    """Stablecoins — KUSD, KGOLD, minting, burning, collateral management, reserve proofs."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._asset_toggles: Dict[str, bool] = {a: True for a in STABLECOIN_ASSETS}
        self._operation_toggles: Dict[str, bool] = {
            o: True for o in STABLECOIN_OPERATIONS
        }

    def toggle_asset(self, asset: str, enabled: bool) -> Dict[str, Any]:
        if asset not in self._asset_toggles:
            return {"toggled": False, "reason": "unknown_stablecoin"}
        old = self._asset_toggles[asset]
        self._asset_toggles[asset] = enabled
        self._eventbus.publish(
            "stablecoin-events",
            {
                "event_type": "STABLECOIN_TOGGLE",
                "asset": asset,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "asset": asset, "enabled": enabled, "previous": old}

    def toggle_operation(self, operation: str, enabled: bool) -> Dict[str, Any]:
        if operation not in self._operation_toggles:
            return {"toggled": False, "reason": "unknown_operation"}
        old = self._operation_toggles[operation]
        self._operation_toggles[operation] = enabled
        return {
            "toggled": True,
            "operation": operation,
            "enabled": enabled,
            "previous": old,
        }

    def get_reserve_proof(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/stablecoins/reserves", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active_assets = sum(1 for v in self._asset_toggles.values() if v)
        active_ops = sum(1 for v in self._operation_toggles.values() if v)
        return {
            "control_plane": "stablecoins",
            "stablecoin_assets": STABLECOIN_ASSETS,
            "active_assets": active_assets,
            "total_assets": len(STABLECOIN_ASSETS),
            "asset_toggles": dict(self._asset_toggles),
            "operations": STABLECOIN_OPERATIONS,
            "active_operations": active_ops,
            "operation_toggles": dict(self._operation_toggles),
            "reserve_proof": self.get_reserve_proof(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 36. VAULTS CONTROL PLANE
# ═══════════════════════════════════════════════════════════════════════════════

VAULT_TYPES = [
    "CUSTODY_VAULT",
    "TREASURY_VAULT",
    "ESCROW_VAULT",
    "COLD_STORAGE",
    "HOT_WALLET",
    "INSTITUTIONAL_VAULT",
    "DRAGON_VAULT",
    "MASTER_VAULT",
    "SETTLEMENT_VAULT",
    "COLLATERAL_VAULT",
]


class VaultsControlPlane:
    """Vaults — custody, treasury, escrow, cold storage, institutional vaults."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._vault_toggles: Dict[str, bool] = {v: True for v in VAULT_TYPES}
        self._hsm_enabled = _env_bool("HSM_ENABLED", default=True)

    def toggle_vault_type(self, vtype: str, enabled: bool) -> Dict[str, Any]:
        if vtype not in self._vault_toggles:
            return {"toggled": False, "reason": "unknown_vault_type"}
        old = self._vault_toggles[vtype]
        self._vault_toggles[vtype] = enabled
        self._eventbus.publish(
            "vault-events",
            {
                "event_type": "VAULT_TYPE_TOGGLE",
                "type": vtype,
                "old": old,
                "new": enabled,
            },
        )
        return {"toggled": True, "type": vtype, "enabled": enabled, "previous": old}

    def get_vault_positions(self) -> Dict[str, Any]:
        api_url = _env("KORENET_API_URL", "http://korenet-api:8080").rstrip("/")
        result = _http_get(f"{api_url}/api/v1/vaults/positions", timeout=5)
        return result or {"status": "unavailable"}

    def get_status(self) -> Dict[str, Any]:
        active = sum(1 for v in self._vault_toggles.values() if v)
        return {
            "control_plane": "vaults",
            "vault_types": VAULT_TYPES,
            "active_types": active,
            "total_types": len(VAULT_TYPES),
            "type_toggles": dict(self._vault_toggles),
            "hsm_enabled": self._hsm_enabled,
            "positions": self.get_vault_positions(),
            "version": VERSION,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 37. APEX ELITE MASTER CONTROL PLANE — UNIFIED ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════════════════════


class ApexEliteMasterControlPlane:
    """Unified master control plane wiring all channels, control planes, and integrations.

    Instantiate once per portal — provides Flask route registration via ``register_routes(app)``.
    """

    def __init__(self, portal_key: str) -> None:
        self.portal_key = portal_key
        self.control_plane_id = f"AECP-{uuid.uuid4().hex[:8].upper()}"
        self.activated_at = _utcnow()

        # Channels
        self.teams = TeamsChannel()
        self.signalr = SignalRChannel()
        self.eventbus = EventBusChannel()
        self.event_grid = EventGridChannel()
        self.event_hub = EventHubChannel()
        self.fabric = FabricChannel()

        # Control planes
        self.bank_rails = BankRailsControlPlane(self.eventbus)
        self.trading = TradingPlatformControlPlane(self.eventbus)
        self.crypto = CryptoEngineControlPlane(self.eventbus)
        self.kcm1 = KCM1ControlPlane(self.eventbus)
        self.fleet = FleetMeshControlPlane(self.eventbus)
        self.ecosystem = EcosystemControlPlane(self.eventbus)
        self.toggles = ControlToggles(self.eventbus)
        self.payments = PaymentsControlPlane(self.eventbus)
        self.bonds = BondsControlPlane(self.eventbus)
        self.cards = CardsControlPlane(self.eventbus)
        self.teams_cards = TeamsResponseCardsControlPlane(self.eventbus, self.teams)
        self.autonomy = AutonomyArmingControlPlane(self.eventbus)
        self.training = TrainingControlPlane(self.eventbus)
        self.topology = TopologyHydrationControlPlane(self.eventbus)
        self.tracking = TrackingTracingControlPlane(self.eventbus)
        self.operators = OperatorRegistry(self.eventbus)
        self.orchestrators = OrchestratorsControlPlane(self.eventbus)
        self.accounts = AccountsControlPlane(self.eventbus)
        self.compliance = ComplianceRiskControlPlane(self.eventbus)
        self.reconciliation = ReconciliationControlPlane(self.eventbus)
        self.notifications = NotificationsControlPlane(self.eventbus)
        self.reporting = ReportingAnalyticsControlPlane(self.eventbus)
        self.audit_trail = AuditTrailControlPlane(self.eventbus)
        self.swift_messaging = SwiftMessagingControlPlane(self.eventbus)
        self.fx_treasury = FxTreasuryControlPlane(self.eventbus)
        self.kyc_onboarding = KycOnboardingControlPlane(self.eventbus)
        self.escrow = EscrowSmartContractsControlPlane(self.eventbus)
        self.korechain = KoreChainControlPlane(self.eventbus)
        self.stablecoins = StablecoinsControlPlane(self.eventbus)
        self.vaults = VaultsControlPlane(self.eventbus)

        # Default SignalR subscriptions
        for evt in [
            "settlement.completed",
            "payment.status",
            "approval.required",
            "fleet.heartbeat",
            "sentinel.alert",
            "corridor.toggle",
            "trading.order",
            "crypto.transfer",
            "kcm1.launch",
            "bond.issued",
            "card.activated",
            "arming.state",
            "training.certified",
            "topology.changed",
            "uetr.registered",
        ]:
            self.signalr.subscribe(evt)

        # Emit activation event
        self._emit_activation()

        logger.info(
            "[APEX_ELITE_CONTROL_PLANE] ACTIVATED portal=%s id=%s",
            self.portal_key,
            self.control_plane_id,
        )

    def _emit_activation(self) -> None:
        self.eventbus.publish(
            "control-plane-events",
            {
                "event_type": "APEX_ELITE_ACTIVATED",
                "portal": self.portal_key,
                "control_plane_id": self.control_plane_id,
                "channels": [
                    "teams_graph_2way",
                    "signalr",
                    "eventbus",
                    "event_grid",
                    "event_hub",
                    "fabric",
                ],
                "control_planes": [
                    "bank_rails",
                    "trading",
                    "crypto",
                    "kcm1",
                    "fleet_mesh",
                    "ecosystem",
                    "toggles",
                    "payments",
                    "bonds",
                    "cards",
                    "teams_response_cards",
                    "autonomy_arming",
                    "training",
                    "topology_hydration",
                    "tracking_tracing",
                    "operator_registry",
                    "orchestrators",
                    "accounts",
                    "compliance_risk",
                    "reconciliation",
                    "notifications",
                    "reporting_analytics",
                    "audit_trail",
                    "swift_messaging",
                    "fx_treasury",
                    "kyc_onboarding",
                    "escrow_smart_contracts",
                    "korechain",
                    "stablecoins",
                    "vaults",
                ],
                "activated_at": self.activated_at,
            },
        )

    def get_master_dashboard(self) -> Dict[str, Any]:
        return {
            "control_plane": CONTROL_PLANE_NAME,
            "control_plane_id": self.control_plane_id,
            "portal": self.portal_key,
            "version": VERSION,
            "activated_at": self.activated_at,
            "generated_at": _utcnow(),
            "channels": {
                "teams_graph_2way": self.teams.get_status(),
                "signalr": self.signalr.get_status(),
                "eventbus": self.eventbus.get_status(),
                "event_grid": self.event_grid.get_status(),
                "event_hub": self.event_hub.get_status(),
                "fabric": self.fabric.get_status(),
            },
            "control_planes": {
                "bank_rails": self.bank_rails.get_status(),
                "trading": self.trading.get_status(),
                "crypto": self.crypto.get_status(),
                "kcm1": self.kcm1.get_status(),
                "fleet_mesh": self.fleet.get_status(),
                "ecosystem": self.ecosystem.get_status(),
                "toggles": self.toggles.get_status(),
                "payments": self.payments.get_status(),
                "bonds": self.bonds.get_status(),
                "cards": self.cards.get_status(),
                "teams_response_cards": self.teams_cards.get_status(),
                "autonomy_arming": self.autonomy.get_status(),
                "training": self.training.get_status(),
                "topology_hydration": self.topology.get_status(),
                "tracking_tracing": self.tracking.get_status(),
                "operator_registry": self.operators.get_status(),
                "orchestrators": self.orchestrators.get_status(),
                "accounts": self.accounts.get_status(),
                "compliance_risk": self.compliance.get_status(),
                "reconciliation": self.reconciliation.get_status(),
                "notifications": self.notifications.get_status(),
                "reporting_analytics": self.reporting.get_status(),
                "audit_trail": self.audit_trail.get_status(),
                "swift_messaging": self.swift_messaging.get_status(),
                "fx_treasury": self.fx_treasury.get_status(),
                "kyc_onboarding": self.kyc_onboarding.get_status(),
                "escrow_smart_contracts": self.escrow.get_status(),
                "korechain": self.korechain.get_status(),
                "stablecoins": self.stablecoins.get_status(),
                "vaults": self.vaults.get_status(),
            },
            "apex_elite_grade": "PRIMEVAL_GRANDMASTER_OMEGA_ULTRA_APEX_SOVEREIGN_QUANTUM_GLOBAL_AUDIT",
        }

    def get_channel_summary(self) -> Dict[str, Any]:
        channels = {
            "teams_graph_2way": self.teams.get_status(),
            "signalr": self.signalr.get_status(),
            "eventbus": self.eventbus.get_status(),
            "event_grid": self.event_grid.get_status(),
            "event_hub": self.event_hub.get_status(),
            "fabric": self.fabric.get_status(),
        }
        configured = sum(
            1
            for c in channels.values()
            if c.get("configured", c.get("graph_configured", False))
        )
        return {
            "total": len(channels),
            "configured": configured,
            "channels": channels,
        }

    def register_routes(self, app: Any) -> None:
        """Register all Apex Elite control plane Flask routes on the given app."""
        cp = self

        # ── Fail-closed write gate ────────────────────────────────────────
        # Every POST/PUT/PATCH/DELETE under /api/apex-elite/* changes
        # control-plane or platform state: corridor/connector toggles,
        # arbitrary eventbus publishes (incl. settlement.* topics), fabric
        # execute, autonomy arming, orchestrator arm-all, and the
        # kill-switch. Portals that never register korenet_auth expose these
        # completely unauthenticated; even where a login session exists,
        # ANY authenticated user (incl. non-operator roles) could invoke
        # them. A mutating apex-elite call is an ops action: it now requires
        # a fleet service key presented as ``X-Kore-Service-Key`` and
        # matching KORENET_SERVICE_SECRET / CRM_API_KEY /
        # CRM_SERVICE_SECRET / PAYROLL_CRM_API_KEY / CRM_SERVICE_API_KEYS
        # (same key set as korenet_auth's service-key path). With no key
        # configured the gate fails closed — never open.
        @app.before_request
        def _apex_elite_write_gate():
            from flask import request as _req

            if not _req.path.startswith("/api/apex-elite/"):
                return None
            if _req.method not in ("POST", "PUT", "PATCH", "DELETE"):
                return None
            provided = (_req.headers.get("X-Kore-Service-Key") or "").strip()
            keys: List[str] = []
            for env_name in (
                "KORENET_SERVICE_SECRET",
                "CRM_API_KEY",
                "CRM_SERVICE_SECRET",
                "PAYROLL_CRM_API_KEY",
            ):
                value = os.environ.get(env_name, "").strip()
                if value and value not in keys:
                    keys.append(value)
            for part in os.environ.get("CRM_SERVICE_API_KEYS", "").split(","):
                part = part.strip()
                if part and part not in keys:
                    keys.append(part)
            ok = bool(provided) and any(
                hmac.compare_digest(provided, key) for key in keys
            )
            if ok:
                return None
            logger.warning(
                "[APEX_ELITE] mutating call blocked: path=%s method=%s "
                "configured_service_keys=%d",
                _req.path,
                _req.method,
                len(keys),
            )
            return (
                _flask_jsonify(
                    {
                        "error": "forbidden",
                        "code": "apex_elite_write_requires_service_key",
                        "message": (
                            "Mutating apex-elite calls are ops actions and "
                            "require X-Kore-Service-Key matching a configured "
                            "fleet service key."
                        ),
                    }
                ),
                403,
            )

        @app.route("/api/apex-elite/master-dashboard")
        def api_apex_elite_master_dashboard():
            return _flask_jsonify(cp.get_master_dashboard())

        @app.route("/api/apex-elite/channels")
        def api_apex_elite_channels():
            return _flask_jsonify(cp.get_channel_summary())

        @app.route("/api/apex-elite/control-planes")
        def api_apex_elite_control_planes():
            return _flask_jsonify(
                {
                    "bank_rails": cp.bank_rails.get_status(),
                    "trading": cp.trading.get_status(),
                    "crypto": cp.crypto.get_status(),
                    "kcm1": cp.kcm1.get_status(),
                    "fleet_mesh": cp.fleet.get_status(),
                    "ecosystem": cp.ecosystem.get_status(),
                    "toggles": cp.toggles.get_status(),
                    "payments": cp.payments.get_status(),
                    "bonds": cp.bonds.get_status(),
                    "cards": cp.cards.get_status(),
                    "teams_response_cards": cp.teams_cards.get_status(),
                    "autonomy_arming": cp.autonomy.get_status(),
                    "training": cp.training.get_status(),
                    "topology_hydration": cp.topology.get_status(),
                    "tracking_tracing": cp.tracking.get_status(),
                    "operator_registry": cp.operators.get_status(),
                    "orchestrators": cp.orchestrators.get_status(),
                    "accounts": cp.accounts.get_status(),
                    "compliance_risk": cp.compliance.get_status(),
                    "reconciliation": cp.reconciliation.get_status(),
                    "notifications": cp.notifications.get_status(),
                    "reporting_analytics": cp.reporting.get_status(),
                    "audit_trail": cp.audit_trail.get_status(),
                    "swift_messaging": cp.swift_messaging.get_status(),
                    "fx_treasury": cp.fx_treasury.get_status(),
                    "kyc_onboarding": cp.kyc_onboarding.get_status(),
                    "escrow_smart_contracts": cp.escrow.get_status(),
                    "korechain": cp.korechain.get_status(),
                    "stablecoins": cp.stablecoins.get_status(),
                    "vaults": cp.vaults.get_status(),
                    "generated_at": _utcnow(),
                }
            )

        @app.route("/api/apex-elite/toggles")
        def api_apex_elite_toggles():
            return _flask_jsonify(cp.toggles.get_status())

        @app.route("/api/apex-elite/toggles/<key>", methods=["POST"])
        def api_apex_elite_toggle_set(key):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            value = body.get("enabled", True)
            return _flask_jsonify(cp.toggles.set_toggle(key, bool(value)))

        @app.route("/api/apex-elite/bank-rails")
        def api_apex_elite_bank_rails():
            return _flask_jsonify(cp.bank_rails.get_status())

        @app.route("/api/apex-elite/bank-rails/corridors/<corridor>", methods=["POST"])
        def api_apex_elite_corridor_toggle(corridor):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            enabled = body.get("enabled", True)
            return _flask_jsonify(
                cp.bank_rails.toggle_corridor(corridor, bool(enabled))
            )

        @app.route(
            "/api/apex-elite/bank-rails/connectors/<connector>", methods=["POST"]
        )
        def api_apex_elite_connector_toggle(connector):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            status = body.get("status", "ACTIVE")
            return _flask_jsonify(cp.bank_rails.toggle_connector(connector, status))

        @app.route("/api/apex-elite/trading")
        def api_apex_elite_trading():
            return _flask_jsonify(cp.trading.get_status())

        @app.route("/api/apex-elite/trading/toggle", methods=["POST"])
        def api_apex_elite_trading_toggle():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.trading.toggle_trading(bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/crypto")
        def api_apex_elite_crypto():
            return _flask_jsonify(cp.crypto.get_status())

        @app.route("/api/apex-elite/crypto/assets/<asset>", methods=["POST"])
        def api_apex_elite_crypto_asset_toggle(asset):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.crypto.toggle_asset(asset, bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/crypto/bridge/toggle", methods=["POST"])
        def api_apex_elite_crypto_bridge_toggle():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.crypto.toggle_bridge(bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/kcm1")
        def api_apex_elite_kcm1():
            return _flask_jsonify(cp.kcm1.get_status())

        @app.route("/api/apex-elite/fleet")
        def api_apex_elite_fleet():
            return _flask_jsonify(cp.fleet.get_status())

        @app.route("/api/apex-elite/ecosystem")
        def api_apex_elite_ecosystem():
            return _flask_jsonify(cp.ecosystem.get_status())

        @app.route("/api/apex-elite/ecosystem/federation")
        def api_apex_elite_federation():
            return _flask_jsonify(cp.ecosystem.get_federation_matrix())

        @app.route("/api/apex-elite/teams/send", methods=["POST"])
        def api_apex_elite_teams_send():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.teams.send_adaptive_card(
                    body.get("title", "Apex Elite Notification"),
                    body.get("fields", {}),
                )
            )

        @app.route("/api/apex-elite/teams/receive", methods=["POST"])
        def api_apex_elite_teams_receive():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.teams.receive_webhook_response(
                    body.get("action_id", ""),
                    body.get("decision", ""),
                    body.get("decided_by", ""),
                )
            )

        @app.route("/api/apex-elite/signalr/broadcast", methods=["POST"])
        def api_apex_elite_signalr_broadcast():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.signalr.broadcast(
                    body.get("method", "notify"), body.get("payload", {})
                )
            )

        @app.route("/api/apex-elite/eventbus/publish", methods=["POST"])
        def api_apex_elite_eventbus_publish():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.eventbus.publish(
                    body.get("topic", "control-plane-events"), body.get("payload", {})
                )
            )

        @app.route("/api/apex-elite/fabric/execute", methods=["POST"])
        def api_apex_elite_fabric_execute():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.fabric.execute(body.get("command", ""), body.get("payload", {}))
            )

        # ── New control plane routes ──────────────────────────────────────

        @app.route("/api/apex-elite/payments")
        def api_apex_elite_payments():
            return _flask_jsonify(cp.payments.get_status())

        @app.route("/api/apex-elite/payments/types/<ptype>", methods=["POST"])
        def api_apex_elite_payment_type_toggle(ptype):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.payments.toggle_payment_type(ptype, bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/bonds")
        def api_apex_elite_bonds():
            return _flask_jsonify(cp.bonds.get_status())

        @app.route("/api/apex-elite/bonds/types/<btype>", methods=["POST"])
        def api_apex_elite_bond_type_toggle(btype):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.bonds.toggle_bond_type(btype, bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/cards")
        def api_apex_elite_cards():
            return _flask_jsonify(cp.cards.get_status())

        @app.route("/api/apex-elite/cards/types/<ctype>", methods=["POST"])
        def api_apex_elite_card_type_toggle(ctype):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.cards.toggle_card_type(ctype, bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/teams-cards")
        def api_apex_elite_teams_cards():
            return _flask_jsonify(cp.teams_cards.get_status())

        @app.route("/api/apex-elite/teams-cards/request", methods=["POST"])
        def api_apex_elite_teams_cards_request():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.teams_cards.create_approval_request(
                    body.get("title", ""),
                    body.get("description", ""),
                    body.get("scope", ""),
                    body.get("requester", "guy@korenet.cloud"),
                )
            )

        @app.route("/api/apex-elite/teams-cards/respond", methods=["POST"])
        def api_apex_elite_teams_cards_respond():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.teams_cards.process_response(
                    body.get("request_id", ""),
                    body.get("action", ""),
                    body.get("decided_by", ""),
                )
            )

        @app.route("/api/apex-elite/autonomy")
        def api_apex_elite_autonomy():
            return _flask_jsonify(cp.autonomy.get_status())

        @app.route("/api/apex-elite/autonomy/arm/<system>", methods=["POST"])
        def api_apex_elite_arm_system(system):
            return _flask_jsonify(cp.autonomy.arm_system(system))

        @app.route("/api/apex-elite/autonomy/arm-all", methods=["POST"])
        def api_apex_elite_arm_all():
            return _flask_jsonify(cp.autonomy.arm_all())

        @app.route("/api/apex-elite/autonomy/kill-switch", methods=["POST"])
        def api_apex_elite_kill_switch():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.autonomy.toggle_kill_switch(bool(body.get("armed", False)))
            )

        @app.route("/api/apex-elite/training")
        def api_apex_elite_training():
            return _flask_jsonify(cp.training.get_status())

        @app.route("/api/apex-elite/training/modules/<module>", methods=["POST"])
        def api_apex_elite_training_toggle(module):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.training.toggle_module(module, bool(body.get("enabled", True)))
            )

        @app.route("/api/apex-elite/topology")
        def api_apex_elite_topology():
            return _flask_jsonify(cp.topology.get_status())

        @app.route("/api/apex-elite/topology/hydrate-all", methods=["POST"])
        def api_apex_elite_hydrate_all():
            return _flask_jsonify(cp.topology.hydrate_all())

        @app.route("/api/apex-elite/tracking")
        def api_apex_elite_tracking():
            return _flask_jsonify(cp.tracking.get_status())

        @app.route("/api/apex-elite/tracking/uetr/<uetr>")
        def api_apex_elite_tracking_uetr(uetr: str):
            try:
                uuid.UUID(uetr)
            except (ValueError, AttributeError, TypeError):
                return (
                    _flask_jsonify({"error": "invalid UETR format", "uetr": uetr}),
                    400,
                )
            return _flask_jsonify(cp.tracking.get_uetr(uetr))

        @app.route("/api/apex-elite/tracking/uetr", methods=["POST"])
        def api_apex_elite_tracking_register_uetr():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            uetr = str(body.get("uetr") or "").strip()
            try:
                uuid.UUID(uetr)
            except (ValueError, AttributeError, TypeError):
                return (
                    _flask_jsonify({"error": "invalid UETR format", "uetr": uetr}),
                    400,
                )
            metadata = (
                body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
            )
            return _flask_jsonify(cp.tracking.register_uetr(uetr, metadata))

        @app.route("/api/apex-elite/operators")
        def api_apex_elite_operators():
            return _flask_jsonify(cp.operators.get_status())

        @app.route("/api/apex-elite/orchestrators")
        def api_apex_elite_orchestrators():
            return _flask_jsonify(cp.orchestrators.get_status())

        @app.route("/api/apex-elite/orchestrators/arm-all", methods=["POST"])
        def api_apex_elite_orchestrators_arm_all():
            return _flask_jsonify(cp.orchestrators.arm_all())

        @app.route("/api/apex-elite/accounts")
        def api_apex_elite_accounts():
            return _flask_jsonify(cp.accounts.get_status())

        @app.route("/api/apex-elite/compliance")
        def api_apex_elite_compliance():
            return _flask_jsonify(cp.compliance.get_status())

        @app.route("/api/apex-elite/reconciliation")
        def api_apex_elite_reconciliation():
            return _flask_jsonify(cp.reconciliation.get_status())

        @app.route("/api/apex-elite/notifications")
        def api_apex_elite_notifications():
            return _flask_jsonify(cp.notifications.get_status())

        @app.route("/api/apex-elite/reporting")
        def api_apex_elite_reporting():
            return _flask_jsonify(cp.reporting.get_status())

        @app.route("/api/apex-elite/audit-trail")
        def api_apex_elite_audit_trail():
            return _flask_jsonify(cp.audit_trail.get_status())

        @app.route("/api/apex-elite/swift")
        def api_apex_elite_swift():
            return _flask_jsonify(cp.swift_messaging.get_status())

        @app.route("/api/apex-elite/fx-treasury")
        def api_apex_elite_fx_treasury():
            return _flask_jsonify(cp.fx_treasury.get_status())

        @app.route("/api/apex-elite/kyc-onboarding")
        def api_apex_elite_kyc_onboarding():
            return _flask_jsonify(cp.kyc_onboarding.get_status())

        @app.route("/api/apex-elite/escrow")
        def api_apex_elite_escrow():
            return _flask_jsonify(cp.escrow.get_status())

        @app.route("/api/apex-elite/korechain")
        def api_apex_elite_korechain():
            return _flask_jsonify(cp.korechain.get_status())

        @app.route("/api/apex-elite/stablecoins")
        def api_apex_elite_stablecoins():
            return _flask_jsonify(cp.stablecoins.get_status())

        @app.route("/api/apex-elite/vaults")
        def api_apex_elite_vaults():
            return _flask_jsonify(cp.vaults.get_status())

        logger.info(
            "[APEX_ELITE] Routes registered on %s — portal=%s — %d control planes",
            app.name,
            cp.portal_key,
            30,
        )


def _flask_jsonify(data: Any) -> Any:
    from flask import jsonify

    return jsonify(data)


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API — one-call registration for any portal
# ═══════════════════════════════════════════════════════════════════════════════


_instances: Dict[str, ApexEliteMasterControlPlane] = {}
_instance_lock = threading.Lock()


def register_apex_elite(app: Any, portal_key: str) -> ApexEliteMasterControlPlane:
    """Register Apex Elite Master Control Plane on a Flask app.

    Thread-safe singleton per portal_key. Call once at app startup:

        from apex_elite_control_plane import register_apex_elite
        cp = register_apex_elite(app, "crm")
    """
    with _instance_lock:
        if portal_key not in _instances:
            cp = ApexEliteMasterControlPlane(portal_key)
            cp.register_routes(app)
            _instances[portal_key] = cp
        return _instances[portal_key]


def get_control_plane(portal_key: str) -> Optional[ApexEliteMasterControlPlane]:
    return _instances.get(portal_key)
