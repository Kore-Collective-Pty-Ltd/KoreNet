from __future__ import annotations

from typing import Any, Dict
import re
import uuid

from core.eventbus.bus import EventBus

BIC_RE = re.compile(r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")


class SwiftAdapter:
    def __init__(self, event_bus: EventBus) -> None:
        self._event_bus = event_bus

    def build_mt103(self, payment: Dict[str, Any]) -> Dict[str, Any]:
        debtor_bic = str(payment.get("debtorBic", "")).upper()
        creditor_bic = str(payment.get("creditorBic", "")).upper()

        if not BIC_RE.match(debtor_bic):
            raise ValueError("Invalid debtor BIC")
        if not BIC_RE.match(creditor_bic):
            raise ValueError("Invalid creditor BIC")

        message_ref = payment.get("reference") or f"MT103-{uuid.uuid4().hex[:16].upper()}"
        return {
            "messageType": "MT103",
            "reference": str(message_ref),
            "field20": str(message_ref),
            "field23B": "CRED",
            "field32A": {
                "currency": str(payment.get("currency", "")).upper(),
                "amount": str(payment.get("amount", "0")),
            },
            "field50K": {
                "name": str(payment.get("debtorName", "")),
                "account": str(payment.get("debtorAccount", "")),
                "bic": debtor_bic,
            },
            "field59": {
                "name": str(payment.get("creditorName", "")),
                "account": str(payment.get("creditorAccount", "")),
                "bic": creditor_bic,
            },
            "field70": str(payment.get("remittanceInfo", ""))[:140],
            "field71A": str(payment.get("charges", "SHA")),
        }

    def send(self, mt103: Dict[str, Any], correlation_id: str, shadow_mode: bool = True) -> Dict[str, Any]:
        status = "SHADOW_DISPATCHED" if shadow_mode else "DISPATCHED"
        payload = {
            "rail": "SWIFT",
            "reference": mt103.get("reference"),
            "status": status,
            "messageType": "MT103",
        }

        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": correlation_id,
                "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                "stage": "adapter.swift.send",
                "status": status,
                "timestampUtc": _utc(),
                "payload": payload,
            },
        )
        return payload


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
