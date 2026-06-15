"""
KoreNet Real-time WebSocket Event Push Service

Push payment events, state changes, and alerts to connected
WebSocket clients in real time.

Features:
- Channel-based subscriptions (payments, alerts, state_changes, system)
- Per-client subscription management
- Event filtering by type, kore_id, tenant
- Broadcast to all subscribers or targeted push
- Connection health monitoring with heartbeat
- Event history buffer for late joiners
- Metrics on connected clients and message throughput
"""

import logging
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Deque, Dict, List, Optional, Set

logger = logging.getLogger("KoreNet.WSEventPush")


class WSChannel(Enum):
    """WebSocket subscription channels."""
    PAYMENTS = "payments"
    ALERTS = "alerts"
    STATE_CHANGES = "state_changes"
    SYSTEM = "system"
    COMPLIANCE = "compliance"
    SETTLEMENTS = "settlements"
    ALL = "all"


class WSClientState(Enum):
    """State of a WebSocket client."""
    CONNECTED = "CONNECTED"
    SUBSCRIBED = "SUBSCRIBED"
    DISCONNECTED = "DISCONNECTED"
    IDLE = "IDLE"


@dataclass
class WSEvent:
    """An event to push via WebSocket."""
    event_id: str = field(default_factory=lambda: f"WSE-{uuid.uuid4().hex[:10]}")
    channel: WSChannel = WSChannel.PAYMENTS
    event_type: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    kore_id: str = ""
    tenant_id: str = ""
    broadcast: bool = True
    target_clients: List[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "channel": self.channel.value,
            "event_type": self.event_type,
            "payload": self.payload,
            "kore_id": self.kore_id,
            "tenant_id": self.tenant_id,
            "broadcast": self.broadcast,
            "target_clients": self.target_clients,
            "timestamp": self.timestamp,
        }


@dataclass
class WSClient:
    """A connected WebSocket client."""
    client_id: str = field(default_factory=lambda: f"WSC-{uuid.uuid4().hex[:10]}")
    state: WSClientState = WSClientState.CONNECTED
    subscriptions: Set[str] = field(default_factory=set)
    filters: Dict[str, str] = field(default_factory=dict)
    tenant_id: str = ""
    connected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_heartbeat: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    messages_received: int = 0
    messages_sent: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "client_id": self.client_id,
            "state": self.state.value,
            "subscriptions": sorted(self.subscriptions),
            "filters": self.filters,
            "tenant_id": self.tenant_id,
            "connected_at": self.connected_at,
            "last_heartbeat": self.last_heartbeat,
            "messages_received": self.messages_received,
            "messages_sent": self.messages_sent,
        }


class WSEventPushManager:
    """Manages real-time WebSocket event push to connected clients."""

    def __init__(self, history_buffer_size: int = 500) -> None:
        self._clients: Dict[str, WSClient] = {}
        self._event_history: Deque[WSEvent] = deque(maxlen=history_buffer_size)
        self._callbacks: Dict[str, List[Callable]] = {}
        self._total_events_pushed: int = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        logger.info("WSEventPushManager initialized (buffer=%d)", history_buffer_size)

    def connect_client(self, tenant_id: str = "", filters: Optional[Dict[str, str]] = None) -> WSClient:
        """Register a new WebSocket client connection."""
        client = WSClient(tenant_id=tenant_id, filters=filters or {})
        self._clients[client.client_id] = client
        logger.info("Client %s connected (tenant=%s)", client.client_id, tenant_id)
        return client

    def disconnect_client(self, client_id: str) -> WSClient:
        """Disconnect a WebSocket client."""
        client = self._clients.get(client_id)
        if not client:
            raise ValueError(f"Client {client_id} not found")
        client.state = WSClientState.DISCONNECTED
        logger.info("Client %s disconnected", client_id)
        return client

    def subscribe(self, client_id: str, channels: List[str]) -> WSClient:
        """Subscribe a client to one or more channels."""
        client = self._clients.get(client_id)
        if not client:
            raise ValueError(f"Client {client_id} not found")
        for ch in channels:
            client.subscriptions.add(ch)
        client.state = WSClientState.SUBSCRIBED
        logger.info("Client %s subscribed to %s", client_id, channels)
        return client

    def unsubscribe(self, client_id: str, channels: List[str]) -> WSClient:
        """Unsubscribe a client from channels."""
        client = self._clients.get(client_id)
        if not client:
            raise ValueError(f"Client {client_id} not found")
        for ch in channels:
            client.subscriptions.discard(ch)
        if not client.subscriptions:
            client.state = WSClientState.CONNECTED
        return client

    def push_event(
        self,
        channel: str = "payments",
        event_type: str = "PAYMENT_CREATED",
        payload: Optional[Dict[str, Any]] = None,
        kore_id: str = "",
        tenant_id: str = "",
        target_clients: Optional[List[str]] = None,
    ) -> WSEvent:
        """Push an event to subscribed WebSocket clients."""
        try:
            ch = WSChannel(channel)
        except ValueError:
            ch = WSChannel.SYSTEM

        event = WSEvent(
            channel=ch,
            event_type=event_type,
            payload=payload or {"event": event_type},
            kore_id=kore_id,
            tenant_id=tenant_id,
            broadcast=target_clients is None,
            target_clients=target_clients or [],
        )

        # Determine which clients receive this event
        recipients = 0
        for client in self._clients.values():
            if client.state == WSClientState.DISCONNECTED:
                continue
            if target_clients and client.client_id not in target_clients:
                continue
            if channel not in client.subscriptions and "all" not in client.subscriptions:
                continue
            if tenant_id and client.tenant_id and client.tenant_id != tenant_id:
                continue
            # Apply client filters
            if client.filters:
                if "kore_id" in client.filters and kore_id != client.filters["kore_id"]:
                    continue
                if "event_type" in client.filters and event_type != client.filters["event_type"]:
                    continue
            client.messages_sent += 1
            recipients += 1

        self._event_history.append(event)
        self._total_events_pushed += 1
        logger.info("Pushed event %s to %d clients (channel=%s)", event.event_id, recipients, channel)
        return event

    def heartbeat(self, client_id: str) -> WSClient:
        """Update client heartbeat timestamp."""
        client = self._clients.get(client_id)
        if not client:
            raise ValueError(f"Client {client_id} not found")
        client.last_heartbeat = datetime.now(timezone.utc).isoformat()
        return client

    def get_event_history(self, channel: Optional[str] = None, limit: int = 50) -> List[WSEvent]:
        """Get recent event history, optionally filtered by channel."""
        events = list(self._event_history)
        if channel:
            try:
                ch = WSChannel(channel)
                events = [e for e in events if e.channel == ch]
            except ValueError:
                pass
        return events[-limit:]

    def list_clients(self, state: Optional[str] = None) -> List[WSClient]:
        clients = list(self._clients.values())
        if state:
            try:
                s = WSClientState(state)
                clients = [c for c in clients if c.state == s]
            except ValueError:
                pass
        return clients

    def get_client(self, client_id: str) -> Optional[WSClient]:
        return self._clients.get(client_id)

    def get_dashboard(self) -> Dict[str, Any]:
        all_clients = list(self._clients.values())
        connected = [c for c in all_clients if c.state != WSClientState.DISCONNECTED]
        return {
            "total_clients": len(all_clients),
            "connected": len(connected),
            "subscribed": sum(1 for c in connected if c.state == WSClientState.SUBSCRIBED),
            "disconnected": sum(1 for c in all_clients if c.state == WSClientState.DISCONNECTED),
            "total_events_pushed": self._total_events_pushed,
            "event_history_size": len(self._event_history),
            "channels": [ch.value for ch in WSChannel],
            "total_messages_sent": sum(c.messages_sent for c in all_clients),
            "initialized_at": self._initialized_at,
        }
