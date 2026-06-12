"""
Notification Templates Engine — Round 9 Feature 6.

Template management for email, SMS, push, and webhook notifications
with variable substitution, localization, and delivery tracking.
"""

from __future__ import annotations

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
    READ = "READ"


class TemplateCategory(Enum):
    PAYMENT = "PAYMENT"
    SECURITY = "SECURITY"
    COMPLIANCE = "COMPLIANCE"
    SYSTEM = "SYSTEM"
    MARKETING = "MARKETING"
    ALERT = "ALERT"


@dataclass
class NotificationTemplate:
    template_id: str
    name: str
    channel: NotificationChannel
    category: TemplateCategory
    subject: str = ""
    body: str = ""
    variables: List[str] = field(default_factory=list)
    locale: str = "en-ZA"
    version: int = 1
    active: bool = True
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "template_id": self.template_id,
            "name": self.name,
            "channel": self.channel.value,
            "category": self.category.value,
            "subject": self.subject,
            "body": self.body,
            "variables": self.variables,
            "locale": self.locale,
            "version": self.version,
            "active": self.active,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class RenderedNotification:
    notification_id: str
    template_id: str
    channel: NotificationChannel
    recipient: str
    subject: str = ""
    body: str = ""
    status: NotificationStatus = NotificationStatus.QUEUED
    sent_at: str = ""
    delivered_at: str = ""
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "notification_id": self.notification_id,
            "template_id": self.template_id,
            "channel": self.channel.value,
            "recipient": self.recipient,
            "subject": self.subject,
            "body": self.body,
            "status": self.status.value,
            "sent_at": self.sent_at,
            "delivered_at": self.delivered_at,
            "created_at": self.created_at,
        }


class NotificationTemplateEngine:
    """Manages notification templates, rendering, and delivery tracking."""

    def __init__(self) -> None:
        self._templates: Dict[str, NotificationTemplate] = {}
        self._notifications: List[RenderedNotification] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_template(
        self,
        name: str,
        channel: str,
        category: str = "SYSTEM",
        subject: str = "",
        body: str = "",
        variables: Optional[List[str]] = None,
        locale: str = "en-ZA",
    ) -> NotificationTemplate:
        tid = f"TPL-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        detected_vars = variables or []
        if not detected_vars and body:
            import re
            detected_vars = re.findall(r'\{\{(\w+)\}\}', body)
        template = NotificationTemplate(
            template_id=tid,
            name=name,
            channel=NotificationChannel(channel),
            category=TemplateCategory(category),
            subject=subject,
            body=body,
            variables=detected_vars,
            locale=locale,
            created_at=now,
            updated_at=now,
        )
        self._templates[tid] = template
        return template

    def update_template(
        self,
        template_id: str,
        subject: Optional[str] = None,
        body: Optional[str] = None,
        active: Optional[bool] = None,
    ) -> NotificationTemplate:
        if template_id not in self._templates:
            raise ValueError(f"Template {template_id} not found")
        template = self._templates[template_id]
        if subject is not None:
            template.subject = subject
        if body is not None:
            template.body = body
            import re
            template.variables = re.findall(r'\{\{(\w+)\}\}', body)
        if active is not None:
            template.active = active
        template.version += 1
        template.updated_at = datetime.now(timezone.utc).isoformat()
        return template

    def render_and_send(
        self,
        template_id: str,
        recipient: str,
        variables: Optional[Dict[str, str]] = None,
    ) -> RenderedNotification:
        if template_id not in self._templates:
            raise ValueError(f"Template {template_id} not found")
        template = self._templates[template_id]
        now = datetime.now(timezone.utc).isoformat()

        rendered_subject = template.subject
        rendered_body = template.body
        if variables:
            for key, value in variables.items():
                rendered_subject = rendered_subject.replace(f"{{{{{key}}}}}", value)
                rendered_body = rendered_body.replace(f"{{{{{key}}}}}", value)

        notification = RenderedNotification(
            notification_id=f"NTF-{uuid.uuid4().hex[:10]}",
            template_id=template_id,
            channel=template.channel,
            recipient=recipient,
            subject=rendered_subject,
            body=rendered_body,
            status=NotificationStatus.SENT,
            sent_at=now,
            created_at=now,
        )
        self._notifications.append(notification)
        return notification

    def mark_delivered(self, notification_id: str) -> RenderedNotification:
        for n in self._notifications:
            if n.notification_id == notification_id:
                n.status = NotificationStatus.DELIVERED
                n.delivered_at = datetime.now(timezone.utc).isoformat()
                return n
        raise ValueError(f"Notification {notification_id} not found")

    def mark_failed(self, notification_id: str) -> RenderedNotification:
        for n in self._notifications:
            if n.notification_id == notification_id:
                n.status = NotificationStatus.FAILED
                return n
        raise ValueError(f"Notification {notification_id} not found")

    def get_template(self, template_id: str) -> NotificationTemplate:
        if template_id not in self._templates:
            raise ValueError(f"Template {template_id} not found")
        return self._templates[template_id]

    def list_templates(
        self,
        channel: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[NotificationTemplate]:
        templates = list(self._templates.values())
        if channel:
            templates = [t for t in templates if t.channel.value == channel]
        if category:
            templates = [t for t in templates if t.category.value == category]
        return templates

    def list_notifications(
        self,
        status: Optional[str] = None,
        recipient: Optional[str] = None,
        limit: int = 100,
    ) -> List[RenderedNotification]:
        notifications = self._notifications
        if status:
            notifications = [n for n in notifications if n.status.value == status]
        if recipient:
            notifications = [n for n in notifications if n.recipient == recipient]
        return notifications[-limit:]

    def delete_template(self, template_id: str) -> NotificationTemplate:
        if template_id not in self._templates:
            raise ValueError(f"Template {template_id} not found")
        return self._templates.pop(template_id)

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "total_templates": len(self._templates),
            "active_templates": sum(1 for t in self._templates.values() if t.active),
            "total_notifications": len(self._notifications),
            "sent": sum(1 for n in self._notifications if n.status == NotificationStatus.SENT),
            "delivered": sum(1 for n in self._notifications if n.status == NotificationStatus.DELIVERED),
            "failed": sum(1 for n in self._notifications if n.status == NotificationStatus.FAILED),
            "channels": list(set(t.channel.value for t in self._templates.values())),
            "categories": list(set(t.category.value for t in self._templates.values())),
            "initialized_at": self._initialized_at,
        }
