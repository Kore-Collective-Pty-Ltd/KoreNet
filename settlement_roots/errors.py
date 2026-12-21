"""Blocking-rule exception + spec-shaped error events.

Every blocked path produces an ErrorEvent carrying every field in
spec.eventBus.requiredEventFields. Events go to the Service Bus outbox and
the mapped Teams channel; emit failures are themselves recorded — nothing is
silently dropped (spec.eventBus.silentFailureAllowed = false).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict

EVENT_TYPE = "SETTLEMENT_ROOT_ERROR"
EVENT_VERSION = "1.0"

# Prohibited keys never allowed in outbound event detail
_PROHIBITED_DETAIL_KEYS = {
    "accountnumber", "account_number", "fullaccountnumber",
    "account", "taxidentifier", "password", "apisecret", "api_secret",
    "privatekey", "private_key", "webhooksecret", "webhook_secret",
    "secret", "documentimage", "identitydocument",
}


class SettlementBlocked(Exception):
    """Raised when a blocking rule fires. Carries the rule + error payload."""

    def __init__(self, rule: str, error_code: str, message: str, *,
                 category: str = "VALIDATION", severity: str = "HIGH",
                 retryable: bool = False,
                 correlation_id: str = "", payment_id: str = "",
                 settlement_root_id: str = ""):
        super().__init__(message)
        self.rule = rule
        self.error_code = error_code
        self.category = category
        self.severity = severity
        self.retryable = retryable
        self.correlation_id = correlation_id
        self.payment_id = payment_id
        self.settlement_root_id = settlement_root_id


@dataclass
class ErrorEvent:
    correlation_id: str
    payment_id: str
    settlement_root_id: str
    category: str
    severity: str
    error_code: str
    message: str
    retryable: bool = False
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = EVENT_TYPE
    event_version: str = EVENT_VERSION
    occurred_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    secure_case_reference: str = field(default_factory=lambda: f"CASE-{uuid.uuid4().hex[:12].upper()}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "eventId": self.event_id,
            "eventType": self.event_type,
            "eventVersion": self.event_version,
            "correlationId": self.correlation_id,
            "settlementRootId": self.settlement_root_id,
            "paymentId": self.payment_id,
            "category": self.category,
            "severity": self.severity,
            "errorCode": self.error_code,
            "message": self.message,
            "retryable": self.retryable,
            "occurredAt": self.occurred_at,
            "secureCaseReference": self.secure_case_reference,
        }


def event_from(exc: SettlementBlocked) -> ErrorEvent:
    return ErrorEvent(
        correlation_id=exc.correlation_id,
        payment_id=exc.payment_id,
        settlement_root_id=exc.settlement_root_id,
        category=exc.category,
        severity=exc.severity,
        error_code=exc.error_code,
        message=str(exc),
        retryable=exc.retryable,
    )


def scrub_detail(detail: Dict[str, Any]) -> Dict[str, Any]:
    """Remove prohibited sensitive keys before a payload leaves the engine."""
    return {k: v for k, v in (detail or {}).items()
            if str(k).lower() not in _PROHIBITED_DETAIL_KEYS}
