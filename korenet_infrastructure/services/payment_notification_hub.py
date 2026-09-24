"""
Payment Notification Hub - Round 17 Feature 6.
Centralized notification dispatch (email, SMS, push, webhook).
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class NotificationChannel(Enum):
    EMAIL = "EMAIL"
    SMS = "SMS"
    PUSH = "PUSH"
    WEBHOOK = "WEBHOOK"
    IN_APP = "IN_APP"

class NotificationStatus(Enum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    BOUNCED = "BOUNCED"

@dataclass
class Notification:
    notification_id: str = field(default_factory=lambda: f"NTF-{uuid.uuid4().hex[:10]}")
    channel: NotificationChannel = NotificationChannel.EMAIL
    recipient: str = ""
    subject: str = ""
    body: str = ""
    template_id: str = ""
    status: NotificationStatus = NotificationStatus.QUEUED
    kore_id: str = ""
    tenant_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    sent_at: str = ""
    delivered_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"notification_id": self.notification_id, "channel": self.channel.value, "recipient": self.recipient, "subject": self.subject, "status": self.status.value, "kore_id": self.kore_id, "tenant_id": self.tenant_id, "sent_at": self.sent_at, "created_at": self.created_at}

@dataclass
class NotificationTemplate:
    template_id: str = field(default_factory=lambda: f"NTL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    channel: NotificationChannel = NotificationChannel.EMAIL
    subject_template: str = ""
    body_template: str = ""
    active: bool = True
    def render(self, variables: Dict[str, str]) -> tuple:
        subject = self.subject_template
        body = self.body_template
        for key, value in variables.items():
            subject = subject.replace(f"{{{{{key}}}}}", value)
            body = body.replace(f"{{{{{key}}}}}", value)
        return subject, body

class PaymentNotificationHub:
    """Centralized notification dispatch."""
    def __init__(self) -> None:
        self._notifications: List[Notification] = []
        self._templates: Dict[str, NotificationTemplate] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_template(self, name: str, channel: str = "EMAIL", subject_template: str = "", body_template: str = "") -> NotificationTemplate:
        tpl = NotificationTemplate(name=name, channel=NotificationChannel(channel), subject_template=subject_template, body_template=body_template)
        self._templates[tpl.template_id] = tpl
        return tpl

    def send_notification(self, channel: str, recipient: str, subject: str = "", body: str = "", template_id: str = "", variables: Optional[Dict[str, str]] = None, kore_id: str = "", tenant_id: str = "") -> Notification:
        ch = NotificationChannel(channel)
        if template_id and template_id in self._templates:
            tpl = self._templates[template_id]
            if not tpl.active: raise ValueError(f"Template {template_id} is inactive")
            subject, body = tpl.render(variables or {})
        notif = Notification(channel=ch, recipient=recipient, subject=subject, body=body, template_id=template_id, kore_id=kore_id, tenant_id=tenant_id, status=NotificationStatus.SENT, sent_at=datetime.now(timezone.utc).isoformat())
        self._notifications.append(notif)
        return notif

    def mark_delivered(self, notification_id: str) -> Notification:
        notif = next((n for n in self._notifications if n.notification_id == notification_id), None)
        if not notif: raise ValueError(f"Notification {notification_id} not found")
        notif.status = NotificationStatus.DELIVERED
        notif.delivered_at = datetime.now(timezone.utc).isoformat()
        return notif

    def list_notifications(self, channel: Optional[str] = None, status: Optional[str] = None, tenant_id: Optional[str] = None, limit: int = 100) -> List[Notification]:
        notifs = self._notifications
        if channel:
            try:
                c = NotificationChannel(channel)
                notifs = [n for n in notifs if n.channel == c]
            except ValueError: pass
        if status:
            try:
                s = NotificationStatus(status)
                notifs = [n for n in notifs if n.status == s]
            except ValueError: pass
        if tenant_id: notifs = [n for n in notifs if n.tenant_id == tenant_id]
        return notifs[-limit:]

    def list_templates(self) -> List[NotificationTemplate]:
        return list(self._templates.values())

    def get_dashboard(self) -> Dict[str, Any]:
        all_n = self._notifications
        return {"total_notifications": len(all_n), "sent": sum(1 for n in all_n if n.status == NotificationStatus.SENT), "delivered": sum(1 for n in all_n if n.status == NotificationStatus.DELIVERED), "failed": sum(1 for n in all_n if n.status == NotificationStatus.FAILED), "total_templates": len(self._templates), "channel_breakdown": {}, "initialized_at": self._initialized_at}
