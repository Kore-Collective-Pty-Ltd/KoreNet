from __future__ import annotations

from typing import Any, Dict
import uuid

from core.eventbus.bus import EventBus


class WiseAdapter:
    def __init__(self, event_bus: EventBus) -> None:
        self._event_bus = event_bus

    def build_transfer_payload(self, payment: Dict[str, Any]) -> Dict[str, Any]:
        reference = payment.get("reference") or f"WISE-{uuid.uuid4().hex[:16].upper()}"
        return {
            "profile": str(payment.get("wiseProfile", "business")),
            "targetAccount": str(payment.get("creditorAccount", "")),
            "quote": {
                "sourceCurrency": str(payment.get("currency", "")).upper(),
                "targetCurrency": str(payment.get("currency", "")).upper(),
                "sourceAmount": str(payment.get("amount", "0")),
            },
            "reference": str(reference),
            "details": {
                "recipientName": str(payment.get("creditorName", "")),
                "senderName": str(payment.get("debtorName", "")),
                "transferPurpose": str(payment.get("purpose", "business")),
            },
        }

    def send(self, transfer_payload: Dict[str, Any], correlation_id: str, shadow_mode: bool = True) -> Dict[str, Any]:
        status = "SHADOW_DISPATCHED" if shadow_mode else "DISPATCHED"
        payload = {
            "rail": "WISE",
            "reference": transfer_payload.get("reference"),
            "status": status,
            "messageType": "WISE_TRANSFER",
        }

        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": correlation_id,
                "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                "stage": "adapter.wise.send",
                "status": status,
                "timestampUtc": _utc(),
                "payload": payload,
            },
        )
        return payload


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
