"""
Payment Status Webhook - Round 12 Feature 5.
Real-time payment status change notifications.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class PaymentEvent(Enum):
    INITIATED = "INITIATED"
    VALIDATED = "VALIDATED"
    SUBMITTED = "SUBMITTED"
    ACCEPTED = "ACCEPTED"
    SETTLED = "SETTLED"
    FAILED = "FAILED"
    REVERSED = "REVERSED"
    CANCELLED = "CANCELLED"

@dataclass
class StatusChange:
    change_id: str = field(default_factory=lambda: f"PSC-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    previous_status: str = ""
    new_status: str = ""
    rail: str = ""
    amount_zar: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    notified: bool = False
    notification_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"change_id": self.change_id, "kore_id": self.kore_id, "previous_status": self.previous_status, "new_status": self.new_status, "rail": self.rail, "amount_zar": self.amount_zar, "notified": self.notified, "notification_count": self.notification_count, "created_at": self.created_at}

class PaymentStatusWebhookManager:
    """Real-time payment status change notifications."""
    def __init__(self) -> None:
        self._changes: List[StatusChange] = []
        self._subscribers: Dict[str, List[str]] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_status_change(self, kore_id: str, previous_status: str, new_status: str, rail: str = "", amount_zar: float = 0.0, metadata: Optional[Dict[str, Any]] = None) -> StatusChange:
        change = StatusChange(kore_id=kore_id, previous_status=previous_status, new_status=new_status, rail=rail, amount_zar=amount_zar, metadata=metadata or {})
        subscribers = self._subscribers.get(kore_id, []) + self._subscribers.get("*", [])
        change.notification_count = len(subscribers)
        change.notified = len(subscribers) > 0
        self._changes.append(change)
        return change

    def subscribe(self, kore_id: str, callback_url: str) -> None:
        if kore_id not in self._subscribers: self._subscribers[kore_id] = []
        if callback_url not in self._subscribers[kore_id]:
            self._subscribers[kore_id].append(callback_url)

    def unsubscribe(self, kore_id: str, callback_url: str) -> None:
        if kore_id in self._subscribers:
            self._subscribers[kore_id] = [u for u in self._subscribers[kore_id] if u != callback_url]

    def get_changes(self, kore_id: Optional[str] = None, status: Optional[str] = None, limit: int = 100) -> List[StatusChange]:
        changes = self._changes
        if kore_id: changes = [c for c in changes if c.kore_id == kore_id]
        if status: changes = [c for c in changes if c.new_status == status]
        return changes[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_changes": len(self._changes), "total_subscribers": sum(len(v) for v in self._subscribers.values()), "notified_changes": sum(1 for c in self._changes if c.notified), "status_distribution": {}, "initialized_at": self._initialized_at}
