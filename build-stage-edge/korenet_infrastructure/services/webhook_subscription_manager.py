"""
Webhook Subscription Manager - Round 12 Feature 3.
Tenant-configurable webhook subscriptions with event filtering.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import json, uuid, hashlib, hmac
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class SubscriptionStatus(Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    DISABLED = "DISABLED"

class EventType(Enum):
    PAYMENT_CREATED = "PAYMENT_CREATED"
    PAYMENT_COMPLETED = "PAYMENT_COMPLETED"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    PAYMENT_REVERSED = "PAYMENT_REVERSED"
    COMPLIANCE_ALERT = "COMPLIANCE_ALERT"
    SETTLEMENT_COMPLETED = "SETTLEMENT_COMPLETED"
    BENEFICIARY_CREATED = "BENEFICIARY_CREATED"
    INVOICE_ISSUED = "INVOICE_ISSUED"

@dataclass
class WebhookSubscription:
    subscription_id: str = field(default_factory=lambda: f"WSB-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    url: str = ""
    secret: str = field(default_factory=lambda: uuid.uuid4().hex)
    events: List[EventType] = field(default_factory=list)
    status: SubscriptionStatus = SubscriptionStatus.ACTIVE
    delivery_count: int = 0
    failure_count: int = 0
    last_delivered_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"subscription_id": self.subscription_id, "tenant_id": self.tenant_id, "url": self.url, "events": [e.value for e in self.events], "status": self.status.value, "delivery_count": self.delivery_count, "failure_count": self.failure_count, "last_delivered_at": self.last_delivered_at, "created_at": self.created_at}

@dataclass
class WebhookDelivery:
    delivery_id: str = field(default_factory=lambda: f"WDL-{uuid.uuid4().hex[:10]}")
    subscription_id: str = ""
    event_type: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    signature: str = ""
    delivered: bool = False
    response_status: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"delivery_id": self.delivery_id, "subscription_id": self.subscription_id, "event_type": self.event_type, "delivered": self.delivered, "response_status": self.response_status, "created_at": self.created_at}

class WebhookSubscriptionManager:
    """Manages webhook subscriptions with event filtering."""
    def __init__(self) -> None:
        self._subscriptions: Dict[str, WebhookSubscription] = {}
        self._deliveries: List[WebhookDelivery] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_subscription(self, tenant_id: str, url: str, events: List[str]) -> WebhookSubscription:
        parsed_events = [EventType(e) for e in events]
        sub = WebhookSubscription(tenant_id=tenant_id, url=url, events=parsed_events)
        self._subscriptions[sub.subscription_id] = sub
        return sub

    def update_subscription(self, subscription_id: str, url: Optional[str] = None, events: Optional[List[str]] = None, status: Optional[str] = None) -> WebhookSubscription:
        if subscription_id not in self._subscriptions: raise ValueError(f"Subscription {subscription_id} not found")
        sub = self._subscriptions[subscription_id]
        if url is not None: sub.url = url
        if events is not None: sub.events = [EventType(e) for e in events]
        if status is not None: sub.status = SubscriptionStatus(status)
        return sub

    def delete_subscription(self, subscription_id: str) -> WebhookSubscription:
        if subscription_id not in self._subscriptions: raise ValueError(f"Subscription {subscription_id} not found")
        return self._subscriptions.pop(subscription_id)

    def dispatch_event(self, event_type: str, payload: Dict[str, Any], tenant_id: Optional[str] = None) -> List[WebhookDelivery]:
        deliveries = []
        for sub in self._subscriptions.values():
            if sub.status != SubscriptionStatus.ACTIVE: continue
            if tenant_id and sub.tenant_id != tenant_id: continue
            try:
                et = EventType(event_type)
            except ValueError:
                continue
            if et not in sub.events: continue
            signature = hmac.new(sub.secret.encode(), json.dumps(payload, sort_keys=True).encode() if hasattr(payload, '__iter__') else b"", hashlib.sha256).hexdigest() if sub.secret else ""
            delivery = WebhookDelivery(subscription_id=sub.subscription_id, event_type=event_type, payload=payload, signature=signature, delivered=True, response_status=200)
            sub.delivery_count += 1
            sub.last_delivered_at = datetime.now(timezone.utc).isoformat()
            self._deliveries.append(delivery)
            deliveries.append(delivery)
        return deliveries

    def get_subscription(self, subscription_id: str) -> Optional[WebhookSubscription]:
        return self._subscriptions.get(subscription_id)

    def list_subscriptions(self, tenant_id: Optional[str] = None) -> List[WebhookSubscription]:
        subs = list(self._subscriptions.values())
        if tenant_id: subs = [s for s in subs if s.tenant_id == tenant_id]
        return sorted(subs, key=lambda s: s.created_at, reverse=True)

    def list_deliveries(self, subscription_id: Optional[str] = None, limit: int = 100) -> List[WebhookDelivery]:
        deliveries = self._deliveries
        if subscription_id: deliveries = [d for d in deliveries if d.subscription_id == subscription_id]
        return deliveries[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_s = list(self._subscriptions.values())
        return {"total_subscriptions": len(all_s), "active": sum(1 for s in all_s if s.status == SubscriptionStatus.ACTIVE), "total_deliveries": len(self._deliveries), "successful_deliveries": sum(1 for d in self._deliveries if d.delivered), "initialized_at": self._initialized_at}
