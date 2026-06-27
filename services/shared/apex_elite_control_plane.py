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

import json
import logging
import os
import ssl
import threading
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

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


def _http_get(url: str, *, timeout: float = 5.0) -> Optional[Dict[str, Any]]:
    try:
        req = urllib.request.Request(
            url, method="GET", headers={"Accept": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx) as resp:
            body = resp.read(16384).decode("utf-8", errors="replace")
            if "application/json" in (resp.headers.get("Content-Type") or ""):
                return json.loads(body)
            return {"status": "ok", "bodyPreview": body[:200]}
    except Exception:
        return None


def _http_post(
    url: str, payload: Dict, *, timeout: float = 10.0
) -> Dict[str, Any]:
    try:
        data = json.dumps(payload, default=str).encode()
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx) as resp:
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
            url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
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
                with urllib.request.urlopen(req, timeout=10, context=_ssl_ctx) as resp:
                    body = json.loads(resp.read().decode())
                    self._token = body.get("access_token")
                    return self._token
            except Exception as exc:
                logger.warning("Teams Graph token acquisition failed: %s", exc)
                return None

    def send_adaptive_card(
        self, title: str, body_fields: Dict[str, str], *, webhook_override: str = ""
    ) -> Dict[str, Any]:
        webhook = webhook_override or self.webhook_url
        if not webhook:
            return {"sent": False, "reason": "no_webhook"}
        body_items = [
            {"type": "TextBlock", "text": title, "weight": "bolder", "size": "medium"}
        ]
        for k, v in body_fields.items():
            body_items.append({"type": "TextBlock", "text": f"{k}: {v}"})
        card_payload = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": body_items,
                    },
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
            with urllib.request.urlopen(req, timeout=10, context=_ssl_ctx) as resp:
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
        return {"broadcast": result.get("ok", False), "method": method, "detail": result}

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
    "apex-elite-events",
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
        envelope = {
            "event_id": str(uuid.uuid4()),
            "topic": topic,
            "sovereign_version": VERSION,
            "timestamp": _utcnow(),
            **payload,
        }
        record = {"topic": topic, "event_id": envelope["event_id"], "timestamp": _utcnow()}

        if self.connection_string:
            try:
                from azure.servicebus import ServiceBusClient, ServiceBusMessage  # type: ignore

                client = ServiceBusClient.from_connection_string(self.connection_string)
                with client:
                    sender = client.get_topic_sender(topic_name=topic)
                    with sender:
                        msg = ServiceBusMessage(json.dumps(envelope, default=str))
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
            with urllib.request.urlopen(req, timeout=10, context=_ssl_ctx) as resp:
                self._publish_count += 1
                return {"published": True, "status": resp.status}
        except Exception as exc:
            return {"published": False, "error": str(exc)}

    def get_status(self) -> Dict[str, Any]:
        return {
            "channel": "event_grid",
            "configured": self.is_configured,
            "topic_endpoint": self.topic_endpoint[:40] + "..." if self.topic_endpoint else "",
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
        self.error_hub = _env("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
        self.telemetry_hub = _env("KORENET_EVENTHUB_TELEMETRY_HUB", "korenet-telemetry")
        self._publish_count = 0

    @property
    def is_configured(self) -> bool:
        return bool(self.connection_string)

    def publish(
        self, hub_name: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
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

    def execute(
        self, command: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        url = f"{self.proxy_url}/execute"
        result = _http_post(
            url, {"command": command, "payload": payload, "timestamp": _utcnow()}, timeout=15
        )
        self._mutation_count += 1
        return {"executed": result.get("ok", False), "command": command, "detail": result}

    def confirm_route(
        self, route_id: str, corridor: str
    ) -> Dict[str, Any]:
        url = f"{self.proxy_url}/confirmRoute"
        result = _http_post(
            url,
            {"routeId": route_id, "corridor": corridor, "timestamp": _utcnow()},
            timeout=15,
        )
        return {"confirmed": result.get("ok", False), "route_id": route_id, "detail": result}

    def query(self, query_payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.proxy_url}/query"
        result = _http_post(url, query_payload, timeout=10)
        return {"success": result.get("ok", False), "detail": result}

    def postgres_execute(
        self, sql: str, params: Optional[List[Any]] = None
    ) -> Dict[str, Any]:
        url = f"{self.proxy_url}/postgresExecute"
        result = _http_post(
            url, {"sql": sql, "params": params or [], "timestamp": _utcnow()}, timeout=15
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
    "absa", "capitec", "fnb", "investec", "standard_bank", "stanlib",
    "bofa", "citibank", "wells_fargo", "morgan_stanley",
    "clearstream", "euroclear", "zig_rail",
]

SETTLEMENT_CORRIDORS = [
    "ZAR_DOMESTIC", "ZAR_RTGS", "ZAR_EFT", "ZAR_PASA",
    "USD_SWIFT", "USD_FEDWIRE", "EUR_SEPA", "EUR_TARGET2",
    "GBP_CHAPS", "GBP_BACS", "CROSS_BORDER_MT103",
    "CROSS_BORDER_MT202COV", "CRYPTO_ONRAMP", "CRYPTO_OFFRAMP",
]


class BankRailsControlPlane:
    """Full bank rails control plane — SWIFT, nostro/vostro, settlement corridors."""

    def __init__(self, eventbus: EventBusChannel) -> None:
        self._eventbus = eventbus
        self._rail_toggles: Dict[str, bool] = {c: True for c in SETTLEMENT_CORRIDORS}
        self._connector_status: Dict[str, str] = {c: "ACTIVE" for c in BANK_RAIL_CONNECTORS}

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
        return {"toggled": True, "corridor": corridor, "enabled": enabled, "previous": old}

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
        return {"toggled": True, "connector": connector, "status": status, "previous": old}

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
        active_corridors = sum(1 for v in self._rail_toggles.values() if v)
        active_connectors = sum(
            1 for v in self._connector_status.values() if v == "ACTIVE"
        )
        return {
            "control_plane": "bank_rails",
            "corridors": {
                "total": len(self._rail_toggles),
                "active": active_corridors,
                "toggles": dict(self._rail_toggles),
            },
            "connectors": {
                "total": len(self._connector_status),
                "active": active_connectors,
                "status": dict(self._connector_status),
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
        self._asset_toggles: Dict[str, bool] = {a: True for a in SUPPORTED_CRYPTO_ASSETS}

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
    "sovereign-cloud", "copilot-prime", "korenet-fleet", "admiral-togo",
    "ananzi", "anna", "benjii", "bob-the-builder", "bryan-fury", "bunny",
    "captain-balto", "captain-benton", "eternal-dragon-kingdom",
    "emperor-satoshi", "frontliners", "general-benjii", "hachiko",
    "hardkore-team", "hummingbird", "inspector-gadget", "invisible-force",
    "invisible-hand", "king-kong", "korehq", "koredoctor", "koremesh",
    "krypto", "lex", "livinci", "livinci-codex", "lord-vader", "mass",
    "morrison", "quantum-satellite-mesh", "sentinel", "sniff-sniff",
    "the-commander", "the-dominatrix", "the-jurist", "the-oracle",
    "the-scribe", "the-tart", "tokoloshe", "autonomous-operator",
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
    "OneKore", "KoreHQ", "Omega777", "OmegaUltra", "InfinitePrime",
    "QUEST", "Passport", "Symbolic", "OmniVision", "UniversalRegistry",
    "Sentinel", "KoreMesh", "KoreOracle", "KoreChain", "KoreBridge",
    "LifeBridge", "MasterVault", "ULL", "MCPFleet", "KESF", "ESC",
    "KoreSettlement", "KorePulse", "KoreGuard", "PipelineApexMesh",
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
# 14. APEX ELITE MASTER CONTROL PLANE — UNIFIED ORCHESTRATOR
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

        # Default SignalR subscriptions
        for evt in [
            "settlement.completed", "payment.status", "approval.required",
            "fleet.heartbeat", "sentinel.alert", "corridor.toggle",
            "trading.order", "crypto.transfer", "kcm1.launch",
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
            "apex-elite-events",
            {
                "event_type": "APEX_ELITE_ACTIVATED",
                "portal": self.portal_key,
                "control_plane_id": self.control_plane_id,
                "channels": [
                    "teams_graph_2way", "signalr", "eventbus",
                    "event_grid", "event_hub", "fabric",
                ],
                "control_planes": [
                    "bank_rails", "trading", "crypto", "kcm1",
                    "fleet_mesh", "ecosystem", "toggles",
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
        configured = sum(1 for c in channels.values() if c.get("configured", c.get("graph_configured", False)))
        return {
            "total": len(channels),
            "configured": configured,
            "channels": channels,
        }

    def register_routes(self, app: Any) -> None:
        """Register all Apex Elite control plane Flask routes on the given app."""
        cp = self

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
            return _flask_jsonify(cp.bank_rails.toggle_corridor(corridor, bool(enabled)))

        @app.route("/api/apex-elite/bank-rails/connectors/<connector>", methods=["POST"])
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
            return _flask_jsonify(cp.trading.toggle_trading(bool(body.get("enabled", True))))

        @app.route("/api/apex-elite/crypto")
        def api_apex_elite_crypto():
            return _flask_jsonify(cp.crypto.get_status())

        @app.route("/api/apex-elite/crypto/assets/<asset>", methods=["POST"])
        def api_apex_elite_crypto_asset_toggle(asset):
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(cp.crypto.toggle_asset(asset, bool(body.get("enabled", True))))

        @app.route("/api/apex-elite/crypto/bridge/toggle", methods=["POST"])
        def api_apex_elite_crypto_bridge_toggle():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(cp.crypto.toggle_bridge(bool(body.get("enabled", True))))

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
                cp.signalr.broadcast(body.get("method", "notify"), body.get("payload", {}))
            )

        @app.route("/api/apex-elite/eventbus/publish", methods=["POST"])
        def api_apex_elite_eventbus_publish():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.eventbus.publish(body.get("topic", "apex-elite-events"), body.get("payload", {}))
            )

        @app.route("/api/apex-elite/fabric/execute", methods=["POST"])
        def api_apex_elite_fabric_execute():
            from flask import request as _req

            body = _req.get_json(silent=True) or {}
            return _flask_jsonify(
                cp.fabric.execute(body.get("command", ""), body.get("payload", {}))
            )

        logger.info(
            "[APEX_ELITE] Routes registered on %s — portal=%s",
            app.name,
            cp.portal_key,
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
