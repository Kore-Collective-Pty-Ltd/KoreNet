"""
KoreNet Webhook Notification Service

Delivers payment events and alerts to external URLs via HTTP POST.

Features:
- Configurable webhook endpoints per event type
- Retry with exponential backoff on failure
- HMAC-SHA256 signature for payload verification
- Event filtering (payment, alert, fx, compliance, onboarding)
- Delivery history and failure tracking
"""

import hashlib
import hmac
import json
import logging
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger("KoreNet.Webhook")


class WebhookEventType(Enum):
    """Types of events that can trigger webhooks."""
    PAYMENT_CREATED = "payment.created"
    PAYMENT_SETTLED = "payment.settled"
    PAYMENT_FAILED = "payment.failed"
    ALERT_TRIGGERED = "alert.triggered"
    ALERT_RESOLVED = "alert.resolved"
    FX_SETTLEMENT = "fx.settlement"
    COMPLIANCE_RESULT = "compliance.result"
    ONBOARDING_STATUS = "onboarding.status_change"
    REPAIR_COMPLETED = "repair.completed"
    TEST_PING = "test.ping"


class DeliveryStatus(Enum):
    """Webhook delivery status."""
    PENDING = "PENDING"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"


@dataclass
class WebhookEndpoint:
    """Registered webhook endpoint."""
    endpoint_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    url: str = ""
    name: str = ""
    description: str = ""
    secret: str = field(default_factory=lambda: secrets.token_hex(32))
    event_types: Set[str] = field(default_factory=set)
    is_active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    headers: Dict[str, str] = field(default_factory=dict)
    max_retries: int = 3
    timeout_seconds: int = 10

    def to_dict(self) -> Dict[str, Any]:
        return {
            "endpoint_id": self.endpoint_id,
            "url": self.url,
            "name": self.name,
            "description": self.description,
            "event_types": sorted(self.event_types),
            "is_active": self.is_active,
            "created_at": self.created_at,
            "max_retries": self.max_retries,
            "timeout_seconds": self.timeout_seconds,
        }


@dataclass
class WebhookDelivery:
    """Record of a webhook delivery attempt."""
    delivery_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    endpoint_id: str = ""
    endpoint_url: str = ""
    event_type: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    status: DeliveryStatus = DeliveryStatus.PENDING
    http_status: int = 0
    response_body: str = ""
    attempts: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    delivered_at: str = ""
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "delivery_id": self.delivery_id,
            "endpoint_id": self.endpoint_id,
            "endpoint_url": self.endpoint_url,
            "event_type": self.event_type,
            "status": self.status.value,
            "http_status": self.http_status,
            "attempts": self.attempts,
            "created_at": self.created_at,
            "delivered_at": self.delivered_at,
            "error": self.error,
        }


class WebhookNotifier:
    """
    Webhook notification service for KoreNet.

    Delivers structured event payloads to registered HTTP endpoints
    with HMAC-SHA256 signatures and retry logic.
    """

    def __init__(self) -> None:
        self._endpoints: Dict[str, WebhookEndpoint] = {}
        self._deliveries: List[WebhookDelivery] = []
        self._delivery_callback: Optional[Callable] = None
        logger.info("WebhookNotifier initialized")

    def register_endpoint(
        self,
        url: str,
        name: str = "",
        description: str = "",
        event_types: Optional[List[str]] = None,
        headers: Optional[Dict[str, str]] = None,
        max_retries: int = 3,
        timeout_seconds: int = 10,
    ) -> WebhookEndpoint:
        """Register a new webhook endpoint."""
        endpoint = WebhookEndpoint(
            url=url,
            name=name or url,
            description=description,
            event_types=set(event_types) if event_types else {e.value for e in WebhookEventType},
            headers=headers or {},
            max_retries=max_retries,
            timeout_seconds=timeout_seconds,
        )
        self._endpoints[endpoint.endpoint_id] = endpoint
        logger.info("Webhook endpoint registered: %s -> %s", endpoint.name, url)
        return endpoint

    def remove_endpoint(self, endpoint_id: str) -> bool:
        """Remove a webhook endpoint."""
        if endpoint_id in self._endpoints:
            del self._endpoints[endpoint_id]
            return True
        return False

    def update_endpoint(self, endpoint_id: str, is_active: Optional[bool] = None,
                        url: Optional[str] = None, event_types: Optional[List[str]] = None) -> Optional[WebhookEndpoint]:
        """Update an existing webhook endpoint."""
        ep = self._endpoints.get(endpoint_id)
        if not ep:
            return None
        if is_active is not None:
            ep.is_active = is_active
        if url is not None:
            ep.url = url
        if event_types is not None:
            ep.event_types = set(event_types)
        return ep

    def list_endpoints(self) -> List[WebhookEndpoint]:
        """List all registered webhook endpoints."""
        return list(self._endpoints.values())

    def get_endpoint(self, endpoint_id: str) -> Optional[WebhookEndpoint]:
        """Get a webhook endpoint by ID."""
        return self._endpoints.get(endpoint_id)

    def _sign_payload(self, payload: str, secret: str) -> str:
        """Generate HMAC-SHA256 signature for payload verification."""
        return hmac.new(
            secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def dispatch_event_to_endpoint(self, endpoint: WebhookEndpoint, event_type: str,
                                     data: Dict[str, Any]) -> List[WebhookDelivery]:
        """
        Dispatch an event to a single specific endpoint, bypassing event type filtering.

        Used for test pings and targeted delivery.
        """
        now = datetime.now(timezone.utc).isoformat()
        payload = {
            "event_type": event_type,
            "timestamp": now,
            "data": data,
        }
        delivery = WebhookDelivery(
            endpoint_id=endpoint.endpoint_id,
            endpoint_url=endpoint.url,
            event_type=event_type,
            payload=payload,
        )
        self._deliver(endpoint, delivery, payload)
        self._deliveries.append(delivery)
        return [delivery]

    def dispatch_event(self, event_type: str, data: Dict[str, Any]) -> List[WebhookDelivery]:
        """
        Dispatch an event to all matching webhook endpoints.

        Returns list of delivery records (one per endpoint).
        """
        deliveries: List[WebhookDelivery] = []
        now = datetime.now(timezone.utc).isoformat()

        payload = {
            "event_type": event_type,
            "timestamp": now,
            "data": data,
        }

        for endpoint in self._endpoints.values():
            if not endpoint.is_active:
                continue
            if event_type not in endpoint.event_types:
                continue

            delivery = WebhookDelivery(
                endpoint_id=endpoint.endpoint_id,
                endpoint_url=endpoint.url,
                event_type=event_type,
                payload=payload,
            )

            # Attempt delivery
            self._deliver(endpoint, delivery, payload)
            self._deliveries.append(delivery)
            deliveries.append(delivery)

        return deliveries

    def _deliver(self, endpoint: WebhookEndpoint, delivery: WebhookDelivery,
                 payload: Dict[str, Any]) -> None:
        """Attempt to deliver a webhook payload to an endpoint."""
        import urllib.request
        import urllib.error

        payload_json = json.dumps(payload, default=str)
        signature = self._sign_payload(payload_json, endpoint.secret)

        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-Signature": f"sha256={signature}",
            "X-KoreNet-Event": payload.get("event_type", ""),
            "X-KoreNet-Delivery": delivery.delivery_id,
            "User-Agent": "KoreNet-Webhook/7.7.7",
        }
        headers.update(endpoint.headers)

        for attempt in range(1, endpoint.max_retries + 1):
            delivery.attempts = attempt
            try:
                req = urllib.request.Request(
                    endpoint.url,
                    data=payload_json.encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=endpoint.timeout_seconds) as resp:
                    delivery.http_status = resp.status
                    delivery.response_body = resp.read().decode("utf-8", errors="replace")[:1000]
                    delivery.status = DeliveryStatus.DELIVERED
                    delivery.delivered_at = datetime.now(timezone.utc).isoformat()
                    logger.info("Webhook delivered: %s -> %s (attempt %d)",
                                payload.get("event_type"), endpoint.url, attempt)
                    return
            except urllib.error.HTTPError as e:
                delivery.http_status = e.code
                delivery.error = str(e)
                delivery.status = DeliveryStatus.RETRYING
                logger.warning("Webhook HTTP error %d for %s (attempt %d/%d)",
                               e.code, endpoint.url, attempt, endpoint.max_retries)
            except Exception as e:
                delivery.error = str(e)
                delivery.status = DeliveryStatus.RETRYING
                logger.warning("Webhook delivery error for %s (attempt %d/%d): %s",
                               endpoint.url, attempt, endpoint.max_retries, e)

            # Exponential backoff between retries
            if attempt < endpoint.max_retries:
                time.sleep(min(2 ** (attempt - 1), 10))

        # All retries exhausted
        delivery.status = DeliveryStatus.FAILED
        logger.error("Webhook delivery failed after %d attempts: %s -> %s",
                      endpoint.max_retries, payload.get("event_type"), endpoint.url)

    def retry_delivery(self, delivery_id: str) -> Optional[WebhookDelivery]:
        """Retry a failed webhook delivery."""
        delivery = None
        for d in self._deliveries:
            if d.delivery_id == delivery_id:
                delivery = d
                break
        if not delivery or delivery.status != DeliveryStatus.FAILED:
            return None

        endpoint = self._endpoints.get(delivery.endpoint_id)
        if not endpoint:
            return None

        # Reset and re-attempt delivery
        delivery.status = DeliveryStatus.RETRYING
        delivery.error = ""
        self._deliver(endpoint, delivery, delivery.payload)
        return delivery

    def get_deliveries(self, limit: int = 100, endpoint_id: Optional[str] = None,
                       status: Optional[str] = None) -> List[WebhookDelivery]:
        """Get delivery history with optional filtering."""
        deliveries = self._deliveries[:]
        if endpoint_id:
            deliveries = [d for d in deliveries if d.endpoint_id == endpoint_id]
        if status:
            deliveries = [d for d in deliveries if d.status.value == status]
        deliveries.sort(key=lambda d: d.created_at, reverse=True)
        return deliveries[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get webhook service dashboard data."""
        total = len(self._deliveries)
        delivered = sum(1 for d in self._deliveries if d.status == DeliveryStatus.DELIVERED)
        failed = sum(1 for d in self._deliveries if d.status == DeliveryStatus.FAILED)

        return {
            "total_endpoints": len(self._endpoints),
            "active_endpoints": sum(1 for e in self._endpoints.values() if e.is_active),
            "total_deliveries": total,
            "delivered": delivered,
            "failed": failed,
            "success_rate": round(delivered / total, 4) if total > 0 else 1.0,
            "recent_deliveries": [
                d.to_dict() for d in sorted(
                    self._deliveries, key=lambda d: d.created_at, reverse=True
                )[:10]
            ],
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
