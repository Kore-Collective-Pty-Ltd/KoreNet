from __future__ import annotations

from typing import Any, Dict, Optional
import json
import urllib.request

from core.eventbus.bus import EventBus


class TeamsNotifier:
    def __init__(self, webhook_url: str, event_bus: Optional[EventBus] = None) -> None:
        if not webhook_url.startswith("https://"):
            raise ValueError(
                "Teams webhook URL must be HTTPS — a plaintext endpoint would "
                "expose card payloads on the wire."
            )
        self._webhook_url = webhook_url
        self._event_bus = event_bus

    def build_adaptive_card(
        self,
        *,
        title: str,
        correlation_id: str,
        severity: str,
        facts: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.5",
                        "body": [
                            {"type": "TextBlock", "size": "Large", "weight": "Bolder", "text": title},
                            {
                                "type": "FactSet",
                                "facts": [
                                    {"title": "Severity", "value": severity},
                                    {"title": "Correlation", "value": correlation_id},
                                ]
                                + [{"title": str(k), "value": str(v)} for k, v in facts.items()],
                            },
                        ],
                    },
                }
            ],
        }

    def send_card(self, card_payload: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        data = json.dumps(card_payload).encode("utf-8")
        req = urllib.request.Request(
            self._webhook_url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            status_code = response.getcode()

        if self._event_bus is not None:
            self._event_bus.publish(
                "korenet-ops-events",
                {
                    "correlationId": correlation_id,
                    "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                    "stage": "teams.notify",
                    "status": "DELIVERED" if 200 <= status_code < 300 else "FAILED",
                    "timestampUtc": _utc(),
                    "payload": {"httpStatus": status_code},
                },
            )

        return {"accepted": 200 <= status_code < 300, "statusCode": status_code}


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
